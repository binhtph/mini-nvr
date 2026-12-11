#!/usr/bin/env bash
set -euo pipefail
work=$(mktemp -d)
name=mini-nvr-test-${RANDOM}-$$
volume="$name-data"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; docker volume rm "$volume" >/dev/null 2>&1 || true; rm -rf -- "$work"' EXIT
mkdir "$work/rec" "$work/secrets"
for role in viewer admin; do openssl rand -hex 24 > "$work/secrets/${role}_password"; done
start() {
  docker run -d --name "$name" -v "$volume:/data" -v "$work/rec:/recordings" -v "$work/secrets:/run/secrets:ro" mini-nvr:docker
  for attempt in {1..45}; do
    if docker exec "$name" curl -fsS http://127.0.0.1:8091/nvr/ready >/dev/null 2>&1; then return; fi
    sleep 2
  done
  return 1
}
start
docker exec "$name" curl -fsS http://127.0.0.1:8091/nvr/live-health
docker exec "$name" python3 -c '
import json
from pathlib import Path
from urllib.request import urlopen

with urlopen("http://127.0.0.1:8091/nvr/system/services", timeout=5) as response:
    services = json.load(response)
with urlopen("http://127.0.0.1:9997/v3/info", timeout=5) as response:
    mtx = json.load(response)
assert services["backendVersion"] == Path("/opt/mini-nvr/VERSION").read_text().strip()
assert services["mediamtxVersion"] == mtx["version"]
print("PASS Docker service versions from running Backend and MediaMTX")
'
test "$(docker exec "$name" curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8088/)" = 401
fingerprint() {
  docker exec "$name" python3 -c 'import hashlib,json; from pathlib import Path; p=Path("/data/config"); print(hashlib.sha256(json.loads((p/"mini-nvr.json").read_text())["adminHash"].encode()+(p/"cameras.json").read_bytes()+(p/"settings.json").read_bytes()).hexdigest())'
}
before=$(fingerprint)
docker stop --time 25 "$name"
docker rm "$name"
start
test "$before" = "$(fingerprint)"
