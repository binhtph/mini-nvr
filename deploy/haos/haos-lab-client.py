"""Exercise the live Mini NVR API through an actual HAOS Ingress session."""

import json
import re
import sys
import time
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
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
    until(lambda: api("/nvr/ready")["storageOK"])
    password = (work / "admin").read_text().strip()
    assert api("/nvr/auth/login", {"adminPassword": password})["ok"]
    assert api("/nvr/auth/status", {})["active"]
    print(f"PASS actual Supervisor Ingress, Admin and storage: {version}", flush=True)


def status():
    result = api("/nvr/status")
    camera = next(c for c in result["cameras"] if c["name"] == "cam01")
    provider = next(p for p in result["events"]["sources"] if p["name"] == "HAOS restore fixture")
    return result, camera, provider


def state_ready():
    result, camera, provider = status()
    assert camera["label"] == "HAOS lab camera"
    assert camera["hasHD"] and camera["managed"] == "SD_EVENT_HD"
    assert result["storageOK"]
    return provider["connected"] and provider["mapping"]["cam01"] == "manual"


def setup():
    camera = api("/nvr/cameras/add", {
        "label": "HAOS lab camera", "channel": "1", "mode": "OFF", "confirm": "ADD",
        "sd": "rtsp://10.0.2.2:18554/sd", "hd": "rtsp://10.0.2.2:18554/hd",
    })
    assert camera["name"] == "cam01"
    api("/nvr/events/config", {
        "confirm": "SAVE EVENT", "provider": "manual", "name": "HAOS restore fixture",
        "enabled": True, "mapping": {"cam01": "manual"}, "post": 15,
    })
    api("/nvr/mode", {"camera": "cam01", "mode": "SD_EVENT_HD", "acceptHD": True, "confirm": "APPLY"})
    until(state_ready)
    print("PASS camera SD/HD, SD_EVENT_HD, manual provider and mapping", flush=True)


def timestamp(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def timeline(path, start, end):
    return api("/nvr/timeline?" + urlencode({"path": path, "start": timestamp(start), "end": timestamp(end)}))


def playback(row):
    code, payload = request("/nvr/file/" + row["id"], extra={"Range": "bytes=0-63"})
    assert code == 206 and b"ftyp" in payload


def record():
    start = time.time() - 30
    api("/nvr/events/manual", {"camera": "cam01", "action": "start", "seconds": 100})
    until(lambda: api("/nvr/camera-health")["online"].get("cam01") and api("/nvr/camera-health")["online"].get("cam01hd"))
    def first_ready(path):
        return next((row for row in timeline(path, start, time.time() + 1) if row["playable"]), None)
    hd = until(lambda: first_ready("cam01hd"), 140)
    sd = until(lambda: first_ready("cam01"), 90)
    playback(sd)
    playback(hd)
    api("/nvr/events/manual", {"camera": "cam01", "action": "stop", "seconds": 1})
    print("PASS through HAOS Ingress: camera live SD/HD, continuous SD and EVENT HD clips, MP4 Range", flush=True)


try:
    check_version()
    if operation == "setup":
        setup()
    elif operation == "record":
        until(state_ready)
        record()
    elif operation == "restored":
        until(state_ready)
        previous_end = float((work/"source-stop-time").read_text())
        assert not timeline("cam01", previous_end - 1800, previous_end)
        assert not timeline("cam01hd", previous_end - 1800, previous_end)
        print("PASS restored mapping and provider; old recordings absent on new media", flush=True)
        record()
    elif operation == "smoke":
        pass
    elif operation == "check":
        until(state_ready)
    else:
        raise ValueError("Unknown lab operation")
except HTTPError as exc:
    raise SystemExit(f"{operation}: HTTP {exc.code}") from None
except (AssertionError, TimeoutError, KeyError, ValueError, URLError) as exc:
    raise SystemExit(f"{operation}: {type(exc).__name__}: {exc.args[0] if isinstance(exc, TimeoutError) else ''}") from None
