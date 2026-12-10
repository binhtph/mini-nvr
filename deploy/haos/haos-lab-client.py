"""Exercise the live Mini NVR API through an actual HAOS Ingress session."""

import json
import re
import sys
import time
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

work = Path(sys.argv[1])
port, version, operation = sys.argv[2:]
origin = f"http://127.0.0.1:{port}"
prefix = (work / f"prefix-{port}").read_text().strip().rstrip("/")
assert re.fullmatch(r"/api/hassio_ingress/[A-Za-z0-9_-]+", prefix)
session = (work / f"session-{port}").read_text().strip()
cookies = {"ingress_session": session}


def request(path, payload=None, extra=None):
    headers = {"Origin": origin, "Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items())}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode()
        headers.update({"Content-Type": "application/json", "X-NVR-Action": "1"})
    headers.update(extra or {})
    with urlopen(Request(origin + prefix + path, body, headers), timeout=20) as response:
        for header in response.headers.get_all("Set-Cookie", []):
            parsed = SimpleCookie(header.split(";", 1)[0])
            for key in parsed:
                cookies[key] = parsed[key].value
        return response.status, response.read()


def api(path, payload=None):
    return json.loads(request(path, payload)[1])


def until(action, wait=90):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        try:
            result = action()
            if result:
                return result
        except (AssertionError, HTTPError, URLError):
            pass
        time.sleep(3)
    raise TimeoutError("check did not become ready")


def check_version():
    html = until(lambda: request("/")[1])
    assert f'id="releaseVersion">{version}<'.encode() in html, "header version"
    assert f'id="footerVersion">{version}<'.encode() in html, "footer version"
    assert request("/nvr.css")[1] and request("/nvr.js")[1], "Ingress assets"
    assert request("/fonts/nvr-sans.woff2")[1][:4] == b"wOF2", "Ingress WOFF2"
    until(lambda: api("/nvr/ready")["storageOK"])
    password = (work / "admin").read_text().strip()
    assert api("/nvr/auth/login", {"adminPassword": password})["ok"], "Admin login"
    assert api("/nvr/auth/status", {})["active"], "Admin session"
    status = api("/nvr/status")
    assert status["update"]["current"] == version, "runtime version"
    assert status["update"]["platform"] == "homeassistant", "runtime platform"

    # The intentionally missing mount makes the worker fail. Keep this test target
    # active so its failed check remains visible until removal even if the worker
    # finishes before the first history request. Paused targets hide these jobs.
    saved = api("/nvr/advanced", {
        "action": "archive-save",
        "name": "",
        "config": {
            "kind": "nas", "label": "Ingress Lab", "mount": "/media/missing-lab-nas",
            "source": "lab.example.invalid:/archive", "backup_enabled": True,
        },
    })
    dest_id = saved["id"]
    assert api("/nvr/advanced", {"action": "archive-check", "name": dest_id})["queued"], "enqueue check"

    def destination_history():
        return api("/nvr/advanced", {
            "action": "history", "kind": "archive", "destination": dest_id, "limit": 50, "offset": 0,
        })

    hist = until(lambda: destination_history()["jobs"], wait=30)
    assert all(job["dest"] == dest_id for job in hist), "history destination filter"
    until(lambda: api("/nvr/advanced", {
        "action": "archive-remove", "name": dest_id, "confirm": "archive-remove",
    })["ok"], wait=30)

    def removable_history():
        jobs = destination_history()["jobs"]
        return jobs and all(job["state"] in {"done", "cancelled", "expired"} for job in jobs)

    until(removable_history, wait=30)
    assert api("/nvr/advanced", {"action": "archive-orphan-preview", "kind": "archive"})["total"] == 0, "orphaned queue"
    cleared = api("/nvr/advanced", {"action": "clear-archive-history", "kind": "archive", "confirm": "CLEAR"})
    assert cleared["hidden"] >= 1, "clear completed history"
    assert destination_history()["total"] == 0, "removed destination history remained visible"
    print(f"PASS actual Supervisor Ingress, Admin, history, destination removal and storage: {version}", flush=True)


try:
    if operation != "smoke":
        raise ValueError("Unknown fixture operation")
    check_version()
except HTTPError as exc:
    raise SystemExit(f"{operation}: HTTP {exc.code}") from None
except (AssertionError, TimeoutError, KeyError, ValueError, URLError) as exc:
    raise SystemExit(f"{operation}: {type(exc).__name__}: {exc.args[0] if isinstance(exc, (AssertionError, TimeoutError)) and exc.args else ''}") from None
