"""Build and verify the Standalone distribution from a reviewed Git commit."""

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile


RUNTIME_ROOTS = {
    "artifacts", "backend", "backups", "build", "config", "dist",
    "recordings", "runtime", "system", "webui",
}
RUNTIME_FILES = {"docker-compose.yml", "mediamtx.yml"}
PRIVATE_NAMES = {
    ".coverage", ".ds_store", ".fresh-nvr", ".git", ".htpasswd",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".storage-mount",
    ".venv", "__pycache__", "archive-credentials.json", "thumbs.db",
}
PRIVATE_SUFFIXES = (
    ".7z", ".age", ".bak", ".key", ".log", ".m4s", ".mkv", ".mp4",
    ".nvrbackup", ".old", ".pem", ".pyc", ".swp", ".tar", ".tar.gz",
    ".tgz", ".tmp", ".ts", ".zip",
)
SECRET_PATTERN = re.compile(
    rb"(?m)^[ ]*-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----[ ]*\r?$"
    rb"|\b(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,})\b"
)
RTSP_AUTH = re.compile(rb"""rtsps?://([^/\s"'<>]+)@([^:/\s"'<>]+)""", re.I)


def git(*args):
    return subprocess.check_output(["git", *args])


def excluded(path):
    parts = PurePosixPath(path.lower()).parts
    if not parts or parts[0] in RUNTIME_ROOTS or path.lower() in RUNTIME_FILES or set(parts) & PRIVATE_NAMES:
        return True
    name = parts[-1]
    return name.endswith(PRIVATE_SUFFIXES) or (
        (name == ".env" or name.startswith(".env."))
        and name not in {".env.example", ".env.sample"}
    )


def has_possible_credentials(data):
    if SECRET_PATTERN.search(data):
        return True
    return any(
        login != b"{user}:{pw}" and host.lower() not in {b"host", b"localhost"}
        and not host.lower().endswith(b".example.invalid")
        for login, host in RTSP_AUTH.findall(data)
    )


def source_files(commit):
    files = set()
    for entry in git("ls-tree", "-rz", commit).split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, _, _ = metadata.split()
        path = name.decode("utf-8")
        if mode not in {b"100644", b"100755"} or excluded(path):
            raise ValueError(f"Release tree contains an excluded path: {path}")
        files.add(f"mini-nvr/{path}")
    return files


def verify_zip(path, files, version):
    with zipfile.ZipFile(path) as archive:
        entries = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
        if len(entries) != len(files) or set(entries) != files or archive.testzip():
            raise ValueError("ZIP does not match the Git tree")
        for member in entries:
            if has_possible_credentials(archive.read(member)):
                raise ValueError(f"Review possible credentials in {member}")
        index = archive.read("mini-nvr/web/index.html")
        markers = re.findall(rb'id="(?:releaseVersion|footerVersion)">([^<]+)<', index)
        if markers != [version.encode(), version.encode()]:
            raise ValueError("Header and Footer must match VERSION")
        for line in archive.read("mini-nvr/UI-SHA256SUMS").decode().splitlines():
            expected, filename = line.split()
            actual = hashlib.sha256(archive.read(f"mini-nvr/{filename}")).hexdigest()
            if actual != expected:
                raise ValueError(f"UI checksum mismatch: {filename}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    commit = git("rev-parse", "--verify", "--end-of-options", f"{args.commit}^{{commit}}").decode().strip()
    version = git("show", f"{commit}:VERSION").decode().strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}(?:-(?:beta|rc)\.[0-9]+)?", version):
        raise ValueError("Unsupported release version")
    files = source_files(commit)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    name = f"mini-nvr-{version}.zip"
    output = args.output_dir / name
    checksum = args.output_dir / "SHA256SUMS"
    if output.exists() or checksum.exists():
        raise FileExistsError("Choose a new output directory")
    with tempfile.TemporaryDirectory(dir=args.output_dir) as temp:
        package = Path(temp) / name
        git("archive", "--format=zip", "--prefix=mini-nvr/", "-o", str(package), commit)
        verify_zip(package, files, version)
        digest = hashlib.sha256(package.read_bytes()).hexdigest()
        package.replace(output)
    checksum.write_text(f"{digest}  {name}\n", encoding="utf-8", newline="\n")
    print(f"{commit} | {len(files)} tracked files | {digest}  {name}")


if __name__ == "__main__":
    main()
