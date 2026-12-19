"""Switch the managed Standalone image under the installer maintenance lock."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

TARGET = "1.22.1-nvr.1"
UPSTREAM = "bluenviron/mediamtx:"
MANAGED = "ghcr.io/binhtph/mini-nvr:mediamtx-"
IMAGE = MANAGED + TARGET
IMAGE_LINE = re.compile(r"""(?m)^([ \t]+image:[ \t]*['"]?)((?:bluenviron/mediamtx:|ghcr\.io/binhtph/mini-nvr:mediamtx-)[^\s'"]+)(['"]?[ \t]*(?:#.*)?)$""")


def version_of(image):
    for prefix, suffix in ((UPSTREAM, ""), (MANAGED, r"-nvr\.\d+")):
        version = image.removeprefix(prefix)
        if version != image and re.fullmatch(r"\d+\.\d+\.\d+" + suffix, version):
            return version
    raise SystemExit("Custom MediaMTX image. Review the pinned version manually.")


def version_key(version):
    base, _, patch = version.partition("-nvr.")
    return (*map(int, base.split(".")), int(patch or 0))


def prepare_image():
    # A versioned image can be preloaded on an offline host or an isolated CI VM.
    if subprocess.run(["docker", "image", "inspect", IMAGE], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL, timeout=15).returncode:
        subprocess.run(["docker", "pull", IMAGE], check=True, timeout=300)
    actual = subprocess.check_output(["docker", "run", "--pull", "never", "--rm",
                                      "--network", "none", IMAGE, "--version"],
                                     text=True, timeout=30).strip()
    if actual != "v" + TARGET:
        raise SystemExit("Unexpected MediaMTX image version. Check the local tag.")


def compose(base, *args, timeout=60):
    return subprocess.run(["docker", "compose", *args], cwd=base, timeout=timeout,
                          check=True, stdout=subprocess.PIPE, text=True).stdout


def running():
    data = subprocess.check_output(["docker", "inspect", "mediamtx"], timeout=10)
    return json.loads(data)[0]


def check_storage(root, mount, pid=None):
    if (not root.is_dir() or root.resolve() != root or not mount.is_mount()
            or not root.is_relative_to(mount) or root.stat().st_dev != mount.stat().st_dev
            or os.statvfs(root).f_flag & os.ST_RDONLY or shutil.disk_usage(root).free < 2 * 1024**3
            or shutil.disk_usage("/").free < 3 * 1024**3):
        raise SystemExit("Unsafe recording storage. Check mount, permissions and free space.")
    if pid is not None and (pid <= 0 or not root.samefile(f"/proc/{pid}/root/recordings")):
        raise SystemExit("The MediaMTX bind does not match the recording directory.")


def wait_ready(root, mount, version):
    for _ in range(15):
        try:
            with urlopen("http://127.0.0.1:9997/v3/info", timeout=2) as response:
                actual = json.load(response)["version"]
            with urlopen("http://127.0.0.1:9997/v3/paths/list?itemsPerPage=1", timeout=2) as response:
                if actual == "v" + version and "items" in json.load(response):
                    check_storage(root, mount, running()["State"]["Pid"])
                    return
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(1)
    raise SystemExit("MediaMTX did not return the expected version and path list.")


def replace_file(path, contents):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(contents)
        temp.flush()
        os.fsync(temp.fileno())
    os.replace(temp.name, path)


def change_image(original, current):
    version_of(current)
    matches = list(IMAGE_LINE.finditer(original))
    if len(matches) != 1 or matches[0][2] != current:
        raise SystemExit("Expected one managed MediaMTX image in docker-compose.yml.")
    start, end = matches[0].span(2)
    return original[:start] + IMAGE + original[end:]


def model(base, root):
    cfg = json.loads(compose(base, "config", "--format", "json"))
    service = cfg["services"]["mediamtx"]
    binds = {v["target"]: v["source"] for v in service["volumes"] if v["type"] == "bind"}
    if (service["container_name"] != "mediamtx" or service["network_mode"] != "host"
            or binds.get("/recordings") != str(root)
            or binds.get("/mediamtx.yml") != str(base / "mediamtx.yml")):
        raise SystemExit("Unexpected MediaMTX Compose service or mounts.")
    return cfg


def upgrade(base, snapshot, root, mount):
    cfg = model(base, root)
    service = cfg["services"]["mediamtx"]
    old = service["image"]
    previous = running()
    labels = previous["Config"]["Labels"]
    if (old != previous["Config"]["Image"] or labels["com.docker.compose.project"] != cfg["name"]
            or labels["com.docker.compose.service"] != "mediamtx"):
        raise SystemExit("Running MediaMTX differs from this Compose project. Reconcile it before upgrading.")
    check_storage(root, mount, previous["State"]["Pid"])
    version = version_of(old)
    if version_key(version) >= version_key(TARGET):
        wait_ready(root, mount, version)
        print("MediaMTX", version, "already installed. Keeping current sessions.")
        return
    path = base / "docker-compose.yml"
    if path.is_symlink() or not path.is_file():
        raise SystemExit("Expected the managed Standalone Compose file.")
    original = path.read_bytes()
    candidate = change_image(original.decode(), old).encode()
    prepare_image()
    # Keep the old image available even when the registry is unreachable during rollback.
    old_id = subprocess.check_output(["docker", "image", "inspect", "-f", "{{.Id}}", old], text=True).strip()
    if old_id != previous["Image"]:
        raise SystemExit("Previous image tag changed, cannot guarantee rollback.")
    with tempfile.TemporaryDirectory(dir=base) as stage:
        overlay = Path(stage) / "candidate.yaml"
        overlay.write_text(json.dumps({"services": {"mediamtx": {"image": IMAGE}}}))
        # Use all active Compose files, including the existing WebRTC override.
        files = labels["com.docker.compose.project.config_files"].split(",")
        flags = [arg for name in files for arg in ("-f", name)] + ["-f", str(overlay)]
        service["image"] = IMAGE
        if json.loads(compose(base, *flags, "config", "--format", "json")) != cfg:
            raise SystemExit("Active Compose files differ from installer configuration.")
        compose(base, *flags, "run", "--rm", "--no-deps", "-T", "mediamtx",
                "--validate-conf=/mediamtx.yml")
    check_storage(root, mount, previous["State"]["Pid"])
    if path.read_bytes() != original:
        raise SystemExit("Compose changed while preparing upgrade.")
    (snapshot / "mediamtx.before").write_bytes(original)
    replace_file(snapshot / "mediamtx.after", candidate)
    replace_file(path, candidate)
    if model(base, root) != cfg:
        raise SystemExit("Unexpected effective Compose change.")
    compose(base, "up", "-d", "--no-deps", "--pull", "never", "--force-recreate", "mediamtx")
    wait_ready(root, mount, TARGET)
    print("MediaMTX upgraded to", TARGET)


def rollback(base, snapshot, root, mount):
    path = base / "docker-compose.yml"
    before = (snapshot / "mediamtx.before").read_bytes()
    after = (snapshot / "mediamtx.after").read_bytes()
    if path.is_symlink() or path.read_bytes() not in (before, after):
        raise SystemExit("Compose edited since upgrade. Review the snapshot before rollback.")
    check_storage(root, mount)
    if path.read_bytes() == after:
        replace_file(path, before)
    image = model(base, root)["services"]["mediamtx"]["image"]
    compose(base, "up", "-d", "--no-deps", "--pull", "never", "--force-recreate", "mediamtx")
    wait_ready(root, mount, version_of(image))


if __name__ == "__main__":
    action = sys.argv[1]
    try:
        if action == "prepare":
            prepare_image()
            sys.exit(0)
        base, snapshot, root, mount = sys.argv[2:]
        {"upgrade": upgrade, "rollback": rollback}[action](
            Path(base), Path(snapshot), Path(root), Path(mount))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
        sys.exit(f"MediaMTX {action} failed ({type(error).__name__}). Check Docker and the project configuration.")
