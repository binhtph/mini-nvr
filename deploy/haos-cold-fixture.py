"""Seed and validate disposable App state using its local backend."""

import json
import subprocess
import sys
import os
import time
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8091"
cookie = ""
def api(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    headers = {"Origin":base, "Cookie":cookie, "X-NVR-Action":"1", "Content-Type":"application/json"}
    with urlopen(Request(base+path, body, headers), timeout=20) as response:
        return json.load(response), response.headers

assert api("/nvr/ready")[0]["storageOK"]
mode = sys.argv[1]
date = "2026-01-02"
query = urlencode(dict(path="cam01", start=f"{date}T00:00:00Z", end=f"{date}T00:01:00Z"))
if mode == "seed":
    passwd = json.loads(Path("/data/options.json").read_text())["admin_password"]
    _, headers = api("/nvr/auth/login", {"adminPassword":passwd})
    cookie = "nvr_admin=" + SimpleCookie(headers["Set-Cookie"])["nvr_admin"].value
    added, _ = api("/nvr/cameras/add", {
        "label":"Cold restore fixture", "channel":"1", "mode":"OFF", "confirm":"ADD",
        "sd":"rtsp://camera.example.invalid:554/sd",
        "hd":"rtsp://camera.example.invalid:554/hd",
    })
    assert added["name"] == "cam01"
    api("/nvr/events/config", {
        "confirm":"SAVE EVENT", "provider":"manual", "name":"Cold restore provider",
        "enabled":True, "mapping":{"cam01":"manual"}, "post":15,
    })
    path = Path("/media/mini-nvr/cam01") / f"{date}_00-00-10-000000_+0000.mp4"
    path.parent.mkdir(exist_ok=True, parents=True)
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=160x96:rate=10",
                    "-t","4","-c:v","libx264","-threads","1",str(path)], check=True)
    old = datetime(2026, 1, 2, 0, 0, 14, tzinfo=timezone.utc).timestamp()
    os.utime(path, (old, old))
    time.sleep(5)
    rows, _ = api("/nvr/timeline?" + query)
    assert len(rows) == 1 and rows[0]["playable"]
elif mode in {"restored", "reattached"}:
    status, _ = api("/nvr/status")
    camera = next(c for c in status["cameras"] if c["name"] == "cam01")
    assert camera["label"] == "Cold restore fixture" and camera["hasHD"] and camera["managed"] == "OFF"
    provider = next(p for p in status["events"]["sources"] if p["name"] == "Cold restore provider")
    assert provider["mapping"]["cam01"] == "manual" and provider["enabled"] and provider["connected"]
    time.sleep(5)
    rows, _ = api("/nvr/timeline?" + query)
    if mode == "restored":
        assert not rows and not Path("/media/mini-nvr/cam01").exists()
    else:
        assert len(rows) == 1 and rows[0]["playable"]
        req = Request(base + "/nvr/file/" + rows[0]["id"], headers={"Range":"bytes=0-63"})
        with urlopen(req, timeout=20) as response:
            assert response.status == 206 and b"ftyp" in response.read()
else:
    raise SystemExit("Unknown fixture operation")
print(f"PASS fixture {mode}: camera and event mapping, timeline and separate media")
