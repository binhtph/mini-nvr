#!/usr/bin/env bash
# Container regression. Supervisor backups and restore are exercised separately.
set -euo pipefail
name="nvr-ro-media-${RANDOM}-$$"
data="$name-data"
media="$name-media"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; docker volume rm "$data" "$media" >/dev/null 2>&1 || true' EXIT
docker volume create "$data" >/dev/null
docker volume create "$media" >/dev/null
docker run --rm -v "$data:/data" --entrypoint python3 mini-nvr:homeassistant -c 'import json,secrets; from pathlib import Path; Path("/data/options.json").write_text(json.dumps({"admin_password":secrets.token_urlsafe(24)}))'
docker run -d --name "$name" -v "$data:/data" -v "$media:/media:ro" mini-nvr:homeassistant >/dev/null
for attempt in {1..30}; do
  if docker exec "$name" curl -fsS http://127.0.0.1:8091/nvr/live-health >/dev/null 2>&1; then break; fi
  sleep 1
done
docker exec -i "$name" python3 - <<'PY'
import json
from pathlib import Path
from urllib.request import Request, urlopen

def get(path):
    return urlopen("http://127.0.0.1:8091/nvr/" + path, timeout=10)

def post(path, data, cookie=""):
    request = Request("http://127.0.0.1:8091/nvr/" + path, json.dumps(data).encode(),
                      {"Content-Type":"application/json","X-NVR-Action":"1","Cookie":cookie})
    return urlopen(request, timeout=30)

assert json.load(get("live-health"))["alive"]
assert not json.load(get("health"))["storageOK"]
config = json.loads(Path("/data/config/mini-nvr.json").read_text())
assert config["recordings"] == "/media/mini-nvr"
assert not list(Path("/data").rglob("*.mp4"))
assert not Path(config["recordings"]).exists()
options = json.loads(Path("/data/options.json").read_text())
with post("auth/login", {"adminPassword":options["admin_password"]}) as session:
    admin = session.headers["Set-Cookie"].split(";", 1)[0]
with post("system/diagnostics", {}, admin) as result:
    report = json.load(result)["text"]
assert "Storage Guard: UNSAFE" in report
assert "Recording storage blocked: /media/mini-nvr" in report
print("PASS read-only /media, Diagnostics reports blocked storage, no /data recording fallback")
PY
