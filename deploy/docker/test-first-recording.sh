#!/usr/bin/env bash
# Browser Quick Start with synthetic RTSP and a disposable recording store.
set -euo pipefail
work=$(mktemp -d)
name=nvr-first-recording-${RANDOM}-$$
network="$name-net"
mkdir "$work/media" "$work/secrets"
for role in viewer admin; do openssl rand -hex 24 > "$work/secrets/${role}_password"; done
export RECORDINGS_DIR="$work/media" ADMIN_PASSWORD_FILE="$work/secrets/admin_password"
export VIEWER_PASSWORD_FILE="$work/secrets/viewer_password" TZ=Etc/UTC
unset NVR_BIND_IP NVR_WEBRTC_HOSTS
cat > "$work/compose.test.yaml" <<EOF
services:
  nvr:
    image: mini-nvr:docker
    ports: !override
      - "127.0.0.1::8088"
      - "127.0.0.1:8189:8189/udp"
    networks: [fixture]
networks:
  fixture:
    external: true
    name: $network
EOF
compose=(docker compose -p "$name" -f deploy/docker/compose.yaml -f "$work/compose.test.yaml")
docker compose -f deploy/docker/compose.yaml config --format json | python3 -c '
import json, sys
service = json.load(sys.stdin)["services"]["nvr"]
assert service["environment"]["MINI_NVR_WEBRTC_HOSTS"] == "127.0.0.1"
assert any(p["target"] == 8189 and p["protocol"] == "udp" and p["host_ip"] == "127.0.0.1"
           and str(p["published"]) == "8189" for p in service["ports"])
'
cleanup() {
  "${compose[@]}" down >/dev/null 2>&1 || true
  docker rm -f "$name-camera" "$name-sd" "$name-hd" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
  docker volume rm "${name}_config" >/dev/null 2>&1 || true
  sudo rm -rf -- "$work"
}
trap cleanup EXIT
docker network create "$network" >/dev/null
docker run -d --name "$name-camera" --network "$network" --network-alias testcam \
  -e MTX_API=yes bluenviron/mediamtx:1.21.4 >/dev/null
"${compose[@]}" config --quiet
"${compose[@]}" up -d --no-build
nvr=$("${compose[@]}" ps -q nvr)
for attempt in {1..45}; do
  if docker exec "$nvr" curl -fsS http://127.0.0.1:8091/nvr/ready >/dev/null 2>&1; then break; fi
  sleep 2
done
docker exec "$nvr" curl -fsS http://127.0.0.1:8091/nvr/ready >/dev/null
for profile in sd hd; do
  size=160x96
  audio_input=()
  audio_codec=()
  if [[ "$profile" == hd ]]; then
    size=320x192
    audio_input=(-re -f lavfi -i sine=frequency=440:sample_rate=8000)
    audio_codec=(-c:a pcm_mulaw)
  fi
  docker run -d --name "$name-$profile" --network "$network" --entrypoint ffmpeg mini-nvr:docker \
    -nostdin -v error -re -f lavfi -i "testsrc2=size=$size:rate=10" \
    "${audio_input[@]}" -t 600 -c:v libx264 -threads 1 -g 10 -bf 0 "${audio_codec[@]}" -f rtsp -rtsp_transport tcp \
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
address=$(docker port "$nvr" 8088/tcp)
export NVR_TEST_CONTAINER="$nvr"
export NVR_TEST_HD_PUBLISHER="$name-hd"
export NVR_TEST_ICE_IP
NVR_TEST_ICE_IP=$(docker inspect "$nvr" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
"${NVR_TEST_PYTHON:-python3}" deploy/docker/test-first-recording.py "http://$address" "$work/secrets"
