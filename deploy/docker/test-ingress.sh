#!/usr/bin/env bash
# The client uses Supervisor's documented address on a disposable isolated network.
set -euo pipefail
work=$(mktemp -d)
name="nvr-ingress-test-$$"
net="$name-net"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; docker network rm "$net" >/dev/null 2>&1 || true; sudo rm -rf -- "$work"' EXIT
mkdir -p "$work/data/config" "$work/media/mini-nvr/cam01"
python3 - "$work/data" <<'PY'
import json, secrets, sys
from pathlib import Path
root=Path(sys.argv[1])
(root/'options.json').write_text(json.dumps({'admin_password':secrets.token_urlsafe(24)}))
(root/'config/cameras.json').write_text(json.dumps({'cam01':{'label':'Fixture','sd':'rtsp://127.0.0.1:8554/fixture','mode':'OFF'}}))
PY
folder="$work/media/mini-nvr/cam01"
for minute in 00 01; do
  path="$folder/2026-01-01_00-${minute}-00-000000_+0000.mp4"
  ffmpeg -v error -f lavfi -i testsrc2=size=160x96:rate=10 -t 4 -c:v libx264 -threads 1 -g 10 "$path"
  touch -d '2026-01-01 00:02 UTC' "$path"
done
docker network create --internal --subnet 172.30.32.0/24 "$net"
docker run -d --name "$name" --network "$net" --ip 172.30.32.3 -v "$work/data:/data" -v "$work/media:/media" mini-nvr:homeassistant
for attempt in {1..40}; do
  if docker exec "$name" curl -fsS http://127.0.0.1:8091/nvr/ready >/dev/null 2>&1; then break; fi
  sleep 2
done
docker exec "$name" curl -fsS http://127.0.0.1:8091/nvr/ready
test "$(docker exec "$name" curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8099/)" = 403
docker exec "$name" curl --fail-with-body -sS -X POST -H 'Content-Type: application/json' \
  -d '{"source":"publisher","sourceOnDemand":false}' http://127.0.0.1:9997/v3/config/paths/add/fixture
docker exec -d "$name" ffmpeg -v error -re -f lavfi -i testsrc2=size=160x96:rate=10 -c:v libx264 -threads 1 -g 10 -t 90 -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/fixture
docker run --rm --network "$net" --ip 172.30.32.2 \
  -v "$PWD/deploy/docker/ingress_fixture.py:/fixture.py:ro" \
  -v "$work/data/options.json:/run/fixture-options.json:ro" \
  --entrypoint python3 mini-nvr:docker /fixture.py
