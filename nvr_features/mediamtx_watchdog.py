"""Standalone Control API recovery after the storage guard's successful cron pass."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import urlopen


def docker_state():
    try:
        return subprocess.check_output(
            ["systemctl", "show", "-p", "ActiveState", "--value", "docker.service"],
            text=True, timeout=3, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def recording_pid():
    """Cron can start before dockerd has restored its containers."""
    failures = 0
    for _ in range(13):
        state = docker_state()
        if state == "deactivating":
            return None
        if state != "activating":
            try:
                return int(subprocess.check_output(
                    ["docker", "inspect", "-f", "{{.State.Pid}}", "mediamtx"],
                    stderr=subprocess.DEVNULL, timeout=8))
            except (OSError, ValueError, subprocess.SubprocessError):
                failures += 1
                if failures >= 3 and docker_state() not in ("activating", "deactivating"):
                    raise
        time.sleep(2)
    return None


def healthy():
    try:
        with urlopen("http://127.0.0.1:9997/v3/paths/list?itemsPerPage=1", timeout=3) as response:
            payload = json.load(response)
            return isinstance(payload, dict) and "items" in payload
    except HTTPError as exc:
        if 400 <= exc.code < 500:
            raise  # Configuration/authentication errors must not trigger a restart.
        return False
    except (OSError, ValueError):
        return False


def blocked(pid):
    for file in Path(f"/proc/{pid}/task").glob("*/stat"):
        try:
            if file.read_text().rsplit(")", 1)[1].split()[0] == "D":
                return True
        except FileNotFoundError:
            continue
    return False


def inspect_service():
    data = subprocess.check_output(["docker", "inspect", "mediamtx"], timeout=8)
    return json.loads(data)[0]


def probe(root, base, state, valid):
    if healthy():
        state.unlink(missing_ok=True)
        return
    service = inspect_service()
    pid = service["State"]["Pid"]
    mounts = {item["Destination"]: item["Source"] for item in service["Mounts"]}
    if (service["State"]["Status"] != "running" or pid <= 0
            or mounts.get("/mediamtx.yml") != str(base / "mediamtx.yml")
            or mounts.get("/recordings") != str(root)):
        state.unlink(missing_ok=True)
        print("MediaMTX API offline. Check container state and listeners before starting.")
        return
    now = time.monotonic()
    started = service["State"]["StartedAt"]
    last = json.loads(state.read_text()) if state.exists() else {}
    failures = 1
    if last.get("started") == started and 0 <= now - last["checked"] < 150:
        failures += last["failures"]
    state.write_text(json.dumps({"started": started, "checked": now, "failures": failures}))
    print(f"MediaMTX API offline ({failures} consecutive checks).", flush=True)
    if failures < 3:
        return
    cooldown = state.with_suffix(".restart")
    if cooldown.exists() and time.time() - cooldown.stat().st_mtime < 1800:
        print("MediaMTX recovery cooldown active. Check service logs.")
        return
    if blocked(pid):
        print("MediaMTX task blocked in kernel. Inspect threads and listeners.")
        return
    if healthy():
        state.unlink(missing_ok=True)
        return
    current = inspect_service()
    if (current["Id"] != service["Id"] or current["State"]["Status"] != "running"
            or current["State"]["StartedAt"] != started or not valid()
            or not root.samefile(f"/proc/{pid}/root/recordings")
            or os.statvfs(root).f_flag & os.ST_RDONLY):
        return
    cooldown.touch()
    print("Restarting unresponsive MediaMTX after storage checks.", flush=True)
    subprocess.run(["docker", "restart", "--time", "10", current["Id"]], check=True,
                   timeout=30, stdout=subprocess.DEVNULL)
    for _ in range(5):
        time.sleep(1)
        if healthy():
            state.unlink(missing_ok=True)
            print("MediaMTX API recovered.")
            return
    print("MediaMTX API still offline. Inspect Docker and kernel logs.")


def check(root, base, valid):
    try:
        with open("/run/mini-nvr-maintenance.lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            probe(root, base, Path("/run/mini-nvr-mtx.json"), valid)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"MediaMTX API check failed ({type(exc).__name__}).")
