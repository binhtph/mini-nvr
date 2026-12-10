#!/usr/bin/env python3
"""Manage private, same-host Standalone snapshots."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path


SNAPSHOT_ID = re.compile(r"(?:(?:manual|before-restore)-)?\d{8}-\d{6}-[A-Za-z0-9_]{6,}")
VERSION = re.compile(r"\d+(?:\.\d+){1,3}(?:-(?:beta|rc)\.\d+)?")
HOST_FILES = (
    Path("/etc/cron.d/camera-backup"),
    Path("/etc/systemd/system/mini-nvr.service"),
    Path("/etc/tmpfiles.d/mini-nvr.conf"),
)
DIRECTORIES = ("config", "system", "backend/nvr_features", "webui/html/fonts")
REQUIRED = (
    "VERSION", "config", "backend/server.py", "backend/cleanup.py", "cleanup.py",
    "webui/nginx.conf", "webui/html/index.html", "webui/html/nvr.css", "webui/html/nvr.js",
)
# Same scope as install.sh and the existing rollback.sh allowlist.
RUNTIME_FILES = (
    "README.md", "TEST-RESULTS.md", "backup-project.sh", "resume-install.sh", "uninstall.sh",
    "VERSION", "system", "webui/nginx.conf", "webui/html/index.html", "webui/html/nvr.css",
    "webui/html/nvr.js", "webui/html/fonts", "backend/server.py", "backend/cleanup.py", "backend/nvr_features", "config", "status.sh", "cleanup.py",
)


class BackupError(Exception):
    pass


def mountpoints():
    return [Path(re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), line.split()[4]))
            for line in Path("/proc/self/mountinfo").read_text().splitlines()]


def safe_tree(path):
    mode = path.lstat().st_mode
    if stat.S_ISDIR(mode):
        for child in path.iterdir():
            safe_tree(child)
    elif not stat.S_ISREG(mode):
        raise BackupError("Snapshot paths must contain only regular files and directories.")


def fingerprint(folder):
    digest = hashlib.sha256()
    for entry in sorted(folder.rglob("*")):
        if entry == folder / "sha256":
            continue
        digest.update(os.fsencode(entry.relative_to(folder)) + b"\0")
        if entry.is_file():
            file_hash = hashlib.sha256()
            with entry.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    file_hash.update(block)
            digest.update(b"f" + file_hash.digest())
        else:
            digest.update(b"d")
    return digest.hexdigest()


class Snapshots:
    def __init__(self, runtime):
        self.base = runtime
        self.root = runtime / "backups"
        self.allowed = tuple(runtime / name for name in RUNTIME_FILES) + HOST_FILES
        self.required = {runtime / name for name in REQUIRED} | set(HOST_FILES[:2])
        self.directories = {runtime / name for name in DIRECTORIES}
        for folder in (self.base, self.root):
            mode = folder.lstat()
            if not stat.S_ISDIR(mode.st_mode) or mode.st_uid != 0 or mode.st_mode & 0o022:
                raise BackupError("The runtime and backups must be root-owned directories protected from writes.")
        self.protect_mounts((self.root, *self.directories))

    @staticmethod
    def protect_mounts(roots):
        if any(root == mount or root in mount.parents for mount in mountpoints() for root in roots):
            raise BackupError("A snapshot or configuration path contains a mount point.")

    def catalog(self):
        return [entry for entry in sorted(self.root.iterdir(), reverse=True)
                if SNAPSHOT_ID.fullmatch(entry.name) and entry.is_dir() and not entry.is_symlink()]

    def metadata(self, entry):
        manifest = entry / "paths"
        if manifest.is_symlink() or not manifest.is_file():
            raise BackupError("Snapshot manifest is missing.")
        paths = [Path(line) for line in manifest.read_text().splitlines()]
        if len(paths) != len(set(paths)) or set(paths) - set(self.allowed) or self.required - set(paths):
            raise BackupError("Snapshot manifest does not match this runtime.")
        payloads = {path: entry / str(index) for index, path in enumerate(paths)}
        version_file = payloads[self.base / "VERSION"]
        if version_file.is_symlink() or not version_file.is_file():
            raise BackupError("Snapshot VERSION is missing.")
        version = version_file.read_text().strip()
        if not VERSION.fullmatch(version):
            raise BackupError("Snapshot VERSION is invalid.")
        return version, payloads

    def verify(self, entry):
        self.protect_mounts((entry,))
        safe_tree(entry)
        version, payloads = self.metadata(entry)
        for path, payload in payloads.items():
            if path in self.required or payload.exists():
                expected_type = payload.is_dir if path in self.directories else payload.is_file
                if not expected_type():
                    raise BackupError("Snapshot payload is incomplete or has an unexpected type.")
        if any(str(self.base) + "/" not in payloads[path].read_text() for path in HOST_FILES[:2]):
            raise BackupError("Snapshot service or cron does not belong to this runtime.")
        checksum = entry / "sha256"
        if entry.name.startswith(("manual-", "before-restore-")) or checksum.exists():
            if not checksum.is_file() or checksum.read_text().strip() != fingerprint(entry):
                raise BackupError("Snapshot checksum verification failed.")
        return version, payloads

    def select(self, selector):
        entries = self.catalog()
        for entry in entries:
            if entry.name == selector:
                return entry
        version = selector.removeprefix("v")
        matches = []
        if VERSION.fullmatch(version):
            for entry in entries:
                try:
                    found, _ = self.metadata(entry)
                except (BackupError, OSError, ValueError):
                    continue
                if found == version:
                    matches.append(entry)
        if len(matches) > 1:
            raise BackupError("Several snapshots match. Select an ID: " + ", ".join(p.name for p in matches))
        if not matches:
            raise BackupError("Snapshot not found. Use list to find an ID or version.")
        return matches[0]

    def check_runtime(self):
        for path in self.allowed:
            if path.resolve() != path:
                raise BackupError("The runtime contains a redirected snapshot path.")
        for path in HOST_FILES[:2]:
            if str(self.base) + "/" not in path.read_text():
                raise BackupError("The Mini NVR service or cron belongs to another runtime.")
        storage = self.storage(self.base / "config")
        recordings = Path(storage[0]).resolve(strict=True)
        protected = (*self.directories, self.root)
        if any(recordings == path or path in recordings.parents or recordings in path.parents for path in protected):
            raise BackupError("Recording storage overlaps snapshot or configuration paths.")

    @staticmethod
    def storage(config):
        guard = json.loads((config / "storage.json").read_text())
        backend = json.loads((config / "mini-nvr.json").read_text())
        keys = ("recordings", "mount", "hardGiB")
        values = tuple(guard[key] for key in keys)
        if values != tuple(backend[key] for key in keys):
            raise BackupError("Backend and Storage Guard configuration disagree.")
        return values

    def create(self, kind):
        active = systemctl_has("is-active")
        enabled = systemctl_has("is-enabled")
        with tempfile.TemporaryDirectory(prefix=".snapshot-", dir=self.root) as scratch:
            stage = Path(scratch)
            dest = self.root / (kind + "-" + time.strftime("%Y%m%d-%H%M%S") + "-" + stage.name.split("-")[-1])
            try:
                if active:
                    systemctl("stop")
                    (stage / "was-active").touch()
                if enabled:
                    (stage / "was-enabled").touch()
                (stage / "paths").write_text("".join(f"{path}\n" for path in self.allowed))
                for index, path in enumerate(self.allowed):
                    if path.exists() or path.is_symlink():
                        safe_tree(path)
                        subprocess.run(["cp", "-a", "--", path, stage / str(index)], check=True)
                self.verify(stage)
                (stage / "sha256").write_text(fingerprint(stage) + "\n")
            finally:
                if active:
                    systemctl("start")
            stage.rename(dest)
        return dest

    def restore(self, entry, lock_fd):
        self.check_runtime()
        version, payloads = self.verify(entry)
        if self.storage(payloads[self.base / "config"]) != self.storage(self.base / "config"):
            raise BackupError("Snapshot storage differs from the installed runtime. Use the storage migration workflow.")
        confirm(f"Restore {entry.name} (version {version})", "RESTORE")
        guard = self.create("before-restore")
        print(f"Recovery snapshot: {guard.name}", flush=True)
        try:
            self.apply(entry, version, lock_fd)
        except (BackupError, OSError, subprocess.SubprocessError, KeyboardInterrupt):
            print("Restore failed. Recovering the prior runtime.", file=sys.stderr)
            try:
                self.apply(guard, self.metadata(guard)[0], lock_fd)
            except (BackupError, OSError, subprocess.SubprocessError, KeyboardInterrupt):
                raise BackupError(f"Recovery failed. Retain and inspect snapshot {guard.name}.") from None
            raise BackupError("Restore failed. The prior runtime was recovered.") from None
        print(f"Restored version {version} from {entry.name}.")

    def apply(self, entry, version, lock_fd):
        env = dict(os.environ, NVR_INTERNAL_ROLLBACK="1")
        subprocess.run(["bash", self.base / "backend/rollback.sh", entry], check=True,
                       env=env, pass_fds=(lock_fd,))
        if (self.base / "VERSION").read_text().strip() != version:
            raise BackupError("Restored VERSION does not match the snapshot.")
        if (entry / "was-active").exists():
            for _ in range(15):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8091/nvr/health", timeout=2) as response:
                        if json.load(response).get("storageOK") is True:
                            return
                except (OSError, ValueError):
                    pass
                time.sleep(1)
            raise BackupError("Backend or Storage Guard failed after restore.")


def systemctl(action):
    subprocess.run(["systemctl", action, "mini-nvr.service"], check=True)


def systemctl_has(action):
    return subprocess.run(["systemctl", action, "--quiet", "mini-nvr.service"]).returncode == 0


def confirm(prompt, word):
    if input(f"{prompt}. Type {word} to continue: ") != word:
        raise BackupError("Cancelled.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", type=Path, default=Path(__file__).resolve().parent)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("list", "create"):
        commands.add_parser(name)
    for name in ("delete", "restore", "rollback"):
        commands.add_parser(name).add_argument("selector", metavar="ID_OR_VERSION")
    args = parser.parse_args()
    base = args.project_dir
    if os.geteuid() or not base.is_absolute() or base.resolve() != base or not (base / ".fresh-nvr").is_file():
        raise BackupError("Run as root with a canonical Standalone runtime (--project-dir).")
    os.umask(0o077)
    with open("/run/mini-nvr-maintenance.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise BackupError("Another NVR maintenance operation is running.") from None
        backups = Snapshots(base)
        if args.action == "list":
            print("ID\tVERSION\tTYPE")
            for entry in backups.catalog():
                try:
                    version, _ = backups.metadata(entry)
                except (BackupError, OSError, ValueError):
                    version = "INVALID"
                kind = "manual" if entry.name.startswith("manual-") else "recovery" if entry.name.startswith("before-restore-") else "installer"
                print(f"{entry.name}\t{version}\t{kind}")
        elif args.action == "create":
            backups.check_runtime()
            entry = backups.create("manual")
            print(f"Created snapshot {entry.name} (version {backups.metadata(entry)[0]}).")
        else:
            entry = backups.select(args.selector)
            if args.action == "delete":
                backups.check_runtime()
                backups.metadata(entry)
                confirm(f"Delete snapshot {entry.name}", "DELETE")
                backups.protect_mounts((entry,))
                latest = backups.root / "latest"
                points_to_entry = latest.is_symlink() and latest.resolve() == entry
                shutil.rmtree(entry)
                if points_to_entry:
                    latest.unlink()
                print(f"Deleted snapshot {entry.name}.")
            else:
                backups.restore(entry, lock.fileno())


if __name__ == "__main__":
    try:
        main()
    except BackupError as error:
        sys.exit(str(error))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, EOFError, KeyboardInterrupt):
        sys.exit("Backup operation could not complete. Check runtime files and service status.")
