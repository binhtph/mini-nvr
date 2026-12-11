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
    assert f'id="releaseVersion">{version}<'.encode() in html
    assert f'id="footerVersion">{version}<'.encode() in html
    assert request("/nvr.css")[1] and request("/nvr.js")[1]
    assert request("/fonts/nvr-sans.woff2")[1][:4] == b"wOF2"
    until(lambda: api("/nvr/ready")["storageOK"])
    services = api("/nvr/system/services")
    assert services["backendVersion"] == version
    assert re.fullmatch(r"v?[0-9]+(?:\.[0-9]+)+[0-9A-Za-z.+-]*", services["mediamtxVersion"] or "")
    password = (work / "admin").read_text().strip()
    assert api("/nvr/auth/login", {"adminPassword": password})["ok"]
    assert api("/nvr/auth/status", {})["active"]
    status = api("/nvr/status")
    assert status["update"]["current"] == version and status["update"]["platform"] == "homeassistant"
    saved = api("/nvr/advanced", {
        "action": "archive-save",
        "name": "",
        "config": {"kind": "nas", "label": "Ingress Lab", "mount": "/media/missing-lab-nas", "source": "lab.example.invalid:/archive", "backup_enabled": False},
    })
    dest_id = saved["id"]
    assert api("/nvr/advanced", {"action": "archive-check", "name": dest_id})["queued"]
    for _ in range(4):
        hist = api("/nvr/advanced", {"action": "history", "kind": "archive", "limit": 50, "offset": 0})
        assert hist["total"] >= 1
    assert api("/nvr/advanced", {"action": "archive-remove", "name": dest_id, "confirm": "archive-remove"})["ok"]
    assert api("/nvr/advanced", {"action": "archive-orphan-preview", "kind": "archive"})["total"] == 0
    cleared = api("/nvr/advanced", {"action": "clear-archive-history", "kind": "archive", "confirm": "CLEAR"})
    assert cleared["hidden"] >= 1
    print(f"PASS actual Supervisor Ingress, Admin, history, destination removal and storage: {version}", flush=True)


try:
    if operation != "smoke":
        raise ValueError("Unknown fixture operation")
    check_version()
except HTTPError as exc:
    raise SystemExit(f"{operation}: HTTP {exc.code}") from None
except (AssertionError, TimeoutError, KeyError, ValueError, URLError) as exc:
    raise SystemExit(f"{operation}: {type(exc).__name__}: {exc.args[0] if isinstance(exc, TimeoutError) else ''}") from None
