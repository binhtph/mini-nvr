#!/usr/bin/env bash
# Browser Quick Start with synthetic RTSP and a disposable recording store.
set -euo pipefail
work=$(mktemp -d)
name=nvr-first-recording-${RANDOM}-$$
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; docker volume rm "$name-data" >/dev/null 2>&1 || true; sudo rm -rf -- "$work"' EXIT
mkdir "$work/media" "$work/secrets"
for role in viewer admin; do openssl rand -hex 24 > "$work/secrets/${role}_password"; done
docker run -d --name "$name" -p 127.0.0.1::8088 \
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
  docker exec "$name" curl -fsS -X POST -H 'Content-Type: application/json' \
    -d '{"source":"publisher","sourceOnDemand":false}' \
    "http://127.0.0.1:9997/v3/config/paths/add/test-$profile" >/dev/null
  docker exec -d "$name" ffmpeg -v error -re -f lavfi -i "testsrc2=size=$size:rate=10" \
    -t 300 -c:v libx264 -threads 1 -g 10 -bf 0 -f rtsp -rtsp_transport tcp \
    "rtsp://127.0.0.1:8554/test-$profile"
done
address=$(docker port "$name" 8088/tcp)
"${NVR_TEST_PYTHON:-python3}" deploy/docker/test-first-recording.py "http://$address" "$work/secrets"
