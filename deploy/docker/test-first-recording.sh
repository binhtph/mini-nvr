#!/usr/bin/env bash
# Browser Quick Start with synthetic RTSP and a disposable recording store.
set -euo pipefail
work=$(mktemp -d)
name=nvr-first-recording-${RANDOM}-$$
network="$name-net"
trap 'docker rm -f "$name" "$name-camera" "$name-sd" "$name-hd" >/dev/null 2>&1 || true; docker network rm "$network" >/dev/null 2>&1 || true; docker volume rm "$name-data" >/dev/null 2>&1 || true; sudo rm -rf -- "$work"' EXIT
mkdir "$work/media" "$work/secrets"
for role in viewer admin; do openssl rand -hex 24 > "$work/secrets/${role}_password"; done
docker network create "$network" >/dev/null
docker run -d --name "$name-camera" --network "$network" --network-alias testcam \
  -e MTX_API=yes bluenviron/mediamtx:1.21.4 >/dev/null
docker run -d --name "$name" --network "$network" -p 127.0.0.1::8088 \
  -v "$name-data:/data" -v "$work/media:/recordings" \
  -v "$work/secrets:/run/secrets:ro" mini-nvr:docker >/dev/null
for attempt in {1..45}; do
  if docker exec "$name" curl -fsS http://127.0.0.1:8091/nvr/ready >/dev/null 2>&1; then break; fi
  sleep 2
done
docker exec "$name" curl -fsS http://127.0.0.1:8091/nvr/ready >/dev/null
for profile in sd hd; do
  size=160x96
  if [[ "$profile" == hd ]]; then size=320x192; fi
  docker run -d --name "$name-$profile" --network "$network" --entrypoint ffmpeg mini-nvr:docker \
    -nostdin -v error -re -f lavfi -i "testsrc2=size=$size:rate=10" \
    -t 300 -c:v libx264 -threads 1 -g 10 -bf 0 -f rtsp -rtsp_transport tcp \
    "rtsp://testcam:8554/test-$profile" >/dev/null
done
if ! docker run --rm --network "container:$name-camera" --entrypoint python3 mini-nvr:docker -c '
import json, time
from urllib.request import urlopen
for _ in range(20):
    try:
        with urlopen("http://127.0.0.1:9997/v3/paths/list", timeout=2) as response:
            paths = {path["name"] for path in json.load(response)["items"] if path["ready"]}
            if {"test-sd", "test-hd"} <= paths:
                break
    except OSError:
        pass
    time.sleep(1)
else:
    raise SystemExit("Synthetic RTSP publishers did not become ready")
'; then
  docker logs --tail 6 "$name-sd"
  docker logs --tail 6 "$name-hd"
  exit 1
fi
address=$(docker port "$name" 8088/tcp)
"${NVR_TEST_PYTHON:-python3}" deploy/docker/test-first-recording.py "http://$address" "$work/secrets"
