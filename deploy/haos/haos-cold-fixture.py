"""Seed and validate disposable App state using its local backend."""

import json
import subprocess
import sys
import os
import secrets
import time
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8091"
cookie = ""
def api(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    headers = {"Origin":base, "Cookie":cookie, "X-NVR-Action":"1", "Content-Type":"application/json"}
    with urlopen(Request(base+path, body, headers), timeout=20) as response:
        return json.load(response), response.headers


def login():
    passwd = sys.stdin.readline().strip()
    assert passwd, "The disposable VM owner's Admin credential is required"
    _, headers = api("/nvr/auth/login", {"adminPassword": passwd})
    return "nvr_admin=" + SimpleCookie(headers["Set-Cookie"])["nvr_admin"].value


def wait_for(predicate, label, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = predicate()
        if result:
            return result
        time.sleep(3)
    raise TimeoutError(label)


def playback(row):
    req = Request(base + "/nvr/file/" + row["id"], headers={"Range": "bytes=0-63"})
    with urlopen(req, timeout=20) as response:
        assert response.status == 206 and b"ftyp" in response.read()


def record_new():
    def streams():
        status, _ = api("/nvr/status")
        assert status["storageOK"]
        camera = next(c for c in status["cameras"] if c["name"] == "cam01")
        assert camera["managed"] == "SD_EVENT_HD"
        return camera["streams"]

    def idle_hd():
        sd, hd = streams()
        return sd["online"] and sd["record"] and hd["record"] is False

    def active_hd():
        sd, hd = streams()
        assert sd["online"] and sd["record"], "SD stopped during the event"
        return hd["online"] and hd["record"]

    def ready_clip(path):
        start = datetime.fromtimestamp(started, timezone.utc).isoformat()
        end = datetime.now(timezone.utc).isoformat()
        rows, _ = api("/nvr/timeline?" + urlencode({"path": path, "start": start, "end": end}))
        return next((row for row in rows if row["playable"]), None)

    def ready_pair():
        assert active_hd(), "HD stopped before completing its first segment"
        sd_clip = ready_clip("cam01")
        hd_clip = ready_clip("cam01hd")
        return (sd_clip, hd_clip) if sd_clip and hd_clip else None

    api("/nvr/gallery/config", {"enabled":True,"days":1,"mib":5})
    started = time.time() - 1
    wait_for(idle_hd, "waiting for continuous SD", 60)
    assert api("/nvr/events/manual", {"camera": "cam01", "action": "start", "seconds": 180})[0]["ok"]
    wait_for(active_hd, "waiting for event HD", 60)
    sd, hd = wait_for(ready_pair, "waiting for complete SD and HD segments", 110)
    playback(sd)
    playback(hd)
    for row, dimensions in ((sd, "160x96"), (hd, "320x192")):
        clip=base+"/nvr/file/"+row["id"]
        size=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
            "-show_entries","stream=width,height","-of","csv=s=x:p=0",clip],text=True,timeout=20).strip()
        assert size==dimensions
        frames=subprocess.check_output(["ffmpeg","-v","error","-i",clip,"-an","-frames:v","2",
            "-f","framemd5","-"],timeout=20)
        assert len({line.rsplit(b",",1)[-1] for line in frames.splitlines() if line.startswith(b"0,")})==2
    query = urlencode(dict(camera="cam01",provider="manual",
        start=datetime.fromtimestamp(started,timezone.utc).isoformat(),end=datetime.now(timezone.utc).isoformat()))
    gallery = api("/nvr/gallery?"+query)[0]["events"]
    row=next(e for e in gallery if e["image"] and e["quality"]=="HD")
    with urlopen(base+"/nvr/gallery/"+row["image"],timeout=10) as image:
        jpeg = image.read()
    pixels = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", "pipe:0",
        "-vf", "scale=32:18", "-frames:v", "1", "-threads", "1", "-pix_fmt", "rgb24",
        "-f", "rawvideo", "pipe:1"], input=jpeg, capture_output=True, check=True, timeout=15).stdout
    assert len(pixels) == 32 * 18 * 3
    rgb = list(zip(pixels[::3], pixels[1::3], pixels[2::3]))
    assert sum(max(pixel) - min(pixel) > 30 for pixel in rgb) > len(rgb) // 4, "Synthetic color pattern decoded as gray"
    playback({"id":row["clip"]})
    print("PASS decoded manual event JPEG with synthetic color pattern and playable HD gallery entry")
    assert api("/nvr/events/manual", {"camera": "cam01", "action": "stop"})[0]["ok"]
    wait_for(idle_hd, "waiting for HD to stop while SD records", 65)
    print("PASS fresh recordings after restore: REC SD before, during and after event; new EVENT HD clip and SD clip play with MP4 Range 206")


def seed_clip(media):
    date = "2026-01-02"
    path = media / "cam01" / f"{date}_00-00-10-000000_+0000.mp4"
    if path.is_file():
        return
    path.parent.mkdir(exist_ok=True, parents=True)
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=160x96:rate=10",
                    "-t","4","-c:v","libx264","-threads","1",str(path)], check=True)
    old = datetime(2026, 1, 2, 0, 0, 14, tzinfo=timezone.utc).timestamp()
    os.utime(path, (old, old))


def ready():
    try:
        return api("/nvr/ready")[0]["storageOK"]
    except (URLError, TimeoutError):
        return False


def mediamtx_stopped():
    for path in Path("/proc").glob("[0-9]*/comm"):
        try:
            if path.read_text().strip() == "mediamtx":
                return False
        except FileNotFoundError:
            continue
    return True


mode = sys.argv[1]
config = json.loads(Path("/data/config/mini-nvr.json").read_text())
media = Path(config["recordings"])
if mode == "readonly":
    assert media == Path("/media/mini-nvr")
    assert os.statvfs(media).f_flag & os.ST_RDONLY
    assert api("/nvr/live-health")[0]["alive"]
    assert not api("/nvr/storage-health")[0]["storageOK"]
    cookie = login()
    report, _ = api("/nvr/system/diagnostics", {})
    assert "Storage Guard: UNSAFE" in report["text"] and "read-only" in report["text"]
    assert json.loads(Path("/data/config/mini-nvr.json").read_text())["recordings"] == str(media)
    assert not any(Path("/data").rglob("*.mp4"))
    print("PASS read-only HAOS media: Diagnostics report storage failure; no fallback video under /data")
    raise SystemExit(0)

if mode == "dedicated-blocked":
    assert media == Path("/media/camera/mini-nvr")
    wait_for(lambda: not api("/nvr/storage-health")[0]["storageOK"], "waiting for unsafe mount", 30)
    assert api("/nvr/live-health")[0]["alive"]
    cookie = login()
    report, _ = api("/nvr/system/diagnostics", {})
    assert "Storage Guard: UNSAFE" in report["text"]
    assert f"Recording storage blocked: {media}" in report["text"]
    try:
        api("/nvr/delete/commit", {"confirm":"DELETE","token":Path("/tmp/nvr-delete-token").read_text()})
    except HTTPError as error:
        assert error.code == 503 and "Storage" in json.load(error)["error"]
    else:
        raise AssertionError("Storage Guard did not block the prepared deletion")
    wait_for(mediamtx_stopped, "MediaMTX still running after mount loss", 30)
    assert not any(Path("/data").rglob("*.mp4"))
    assert not any(media.rglob("*.mp4"))
    print("PASS dedicated Media loss: Diagnostics alive, MediaMTX stopped, deletion rejected and no fallback")
    raise SystemExit(0)

wait_for(ready, "waiting for the MediaMTX control API and Storage Guard", 45)
date = "2026-01-02"
query = urlencode(dict(path="cam01", start=f"{date}T00:00:00Z", end=f"{date}T00:01:00Z"))
if mode == "seed":
    cookie = login()
    added, _ = api("/nvr/cameras/add", {
        "label":"Cold restore fixture", "channel":"1", "mode":"OFF", "confirm":"ADD",
        "sd":"rtsp://10.0.2.2:18554/sd",
        "hd":"rtsp://10.0.2.2:18554/hd",
    })
    assert added["name"] == "cam01"
    api("/nvr/events/config", {
        "confirm":"SAVE EVENT", "provider":"manual", "name":"Cold restore provider",
        "enabled":True, "mapping":{"cam01":"manual"}, "post":15,
    })
    assert api("/nvr/mode", {"camera": "cam01", "mode": "SD_EVENT_HD", "acceptHD": True, "confirm": "APPLY"})[0]["ok"]
    seed_clip(media)
    time.sleep(5)
    rows, _ = api("/nvr/timeline?" + query)
    assert len(rows) == 1 and rows[0]["playable"]
elif mode in {"restored", "reattached"}:
    status, _ = api("/nvr/status")
    camera = next(c for c in status["cameras"] if c["name"] == "cam01")
    assert camera["label"] == "Cold restore fixture" and camera["hasHD"] and camera["managed"] == "SD_EVENT_HD"
    provider = next(p for p in status["events"]["sources"] if p["name"] == "Cold restore provider")
    assert provider["mapping"]["cam01"] == "manual" and provider["enabled"] and provider["connected"]
    time.sleep(5)
    rows, _ = api("/nvr/timeline?" + query)
    if mode == "restored":
        assert not rows and not (media / "cam01").exists()
    else:
        assert len(rows) == 1 and rows[0]["playable"]
        playback(rows[0])
elif mode == "record":
    cookie = login()
    assert api("/nvr/advanced", {"action": "history", "kind": "archive", "limit": 50, "offset": 0})[0]["limit"] == 50
    record_new()
elif mode == "dedicated-record":
    assert media == Path("/media/camera/mini-nvr")
    assert config["haDedicatedMedia"]
    cookie = login()
    record_new()
    assert all(any((media / name).glob("*.mp4")) for name in ("cam01", "cam01hd"))
elif mode == "maintenance":
    cookie = login()
    subprocess.run(["supervisorctl","-c","/opt/mini-nvr/supervisord.conf","stop","mediamtx"],
                   check=True, capture_output=True, timeout=30)
    assert mediamtx_stopped()
    stamp = time.time() - 300
    old_job = dict(id=secrets.token_hex(12),target="mediamtx",state="unknown",created=stamp,updated=stamp)
    job_file = Path(config["state"]) / "web-service-job.json"
    job_file.write_text(json.dumps(old_job))
    job_file.chmod(0o600)
    before, _ = api("/nvr/system/services")
    assert before["canAcknowledge"] and before["state"]=="unknown"
    result, _ = api("/nvr/system/maintenance/acknowledge",
                    {"id":old_job["id"],"confirm":"ACKNOWLEDGE MAINTENANCE"})
    assert result["state"]=="acknowledged" and mediamtx_stopped()
    wait_for(lambda: api("/nvr/system/services")[0]["cooldownSeconds"]==0,
             "waiting for cooldown after closing the old job", 30)
    restart, _ = api("/nvr/system/restart", {"target":"mediamtx","confirm":"RESTART MEDIAMTX"})
    def media_recovered():
        job, _ = api("/nvr/system/services")
        assert job["id"]==restart["id"] and job["state"] in ("queued","running","succeeded"), job
        return job["state"]=="succeeded"
    wait_for(media_recovered, "waiting for MediaMTX restart", 105)
    assert not mediamtx_stopped() and ready()
    print("PASS HAOS Supervisor lab: close an unknown job, start stopped MediaMTX and verify readiness")
elif mode == "dedicated-play":
    assert media == Path("/media/camera/mini-nvr")
    for name in ("cam01", "cam01hd"):
        now = time.time()
        period = {key:datetime.fromtimestamp(value,timezone.utc).isoformat()
                  for key,value in (("start",now-3600),("end",now))}
        rows, _ = api("/nvr/timeline?" + urlencode(dict(path=name, **period)))
        playback(next(row for row in rows if row["playable"]))
elif mode == "dedicated-delete-plan":
    assert media == Path("/media/camera/mini-nvr")
    seed_clip(media)
    play = wait_for(lambda: api("/nvr/timeline?" + query)[0],
                    "waiting for newly seeded media to appear after the timeline cache expires", 15)
    playback(play[0])
    plan, _ = api("/nvr/delete/preview", {"method":"oldest","camera":"cam01","quality":"sd","gib":0.001})
    assert plan["count"] > 0
    Path("/tmp/nvr-delete-token").write_text(plan["token"])
else:
    raise SystemExit("Unknown fixture operation")
print(f"PASS fixture {mode}: camera and event mapping, timeline and separate media")
