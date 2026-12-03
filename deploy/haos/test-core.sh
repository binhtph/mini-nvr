#!/usr/bin/env bash
# Run on a disposable Linux host with Docker, Mosquitto, FFmpeg and python3-websocket.
set -euo pipefail
umask 077
work=$(mktemp -d)
name=nvr-core-fixture-$$
image=${NVR_TEST_IMAGE:-mini-nvr:docker}
core_image=${NVR_CORE_IMAGE:-ghcr.io/home-assistant/home-assistant:2026.12.0}
broker_pid=
cleanup() {
  docker rm -f "$name-ha" "$name-nvr" "$name-cam" "$name-onvif" "$name-sd" "$name-hd" >/dev/null 2>&1 || true
  if [[ -n "$broker_pid" ]]; then kill "$broker_pid" 2>/dev/null || true; fi
  docker network rm "$name" >/dev/null 2>&1 || true
  # All fixture credentials and synthetic clips live in this private mktemp directory.
  sudo rm -rf -- "$work"
}
trap cleanup EXIT
mkdir "$work/config" "$work/media" "$work/core"
for role in admin viewer camera; do openssl rand -hex 24 >"$work/${role}_password"; done
docker network create "$name" >/dev/null
gateway=$(docker network inspect "$name" --format '{{(index .IPAM.Config 0).Gateway}}')
openssl req -x509 -newkey rsa:2048 -nodes -subj /CN=nvr-lab-broker -addext "subjectAltName=IP:$gateway" \
  -days 1 -keyout "$work/tls.key" -out "$work/tls.crt" 2>/dev/null
cat >"$work/broker.conf" <<EOF
user $(id -un)
allow_anonymous true
listener 1884 $gateway
listener 8884 $gateway
certfile $work/tls.crt
keyfile $work/tls.key
EOF
mosquitto -c "$work/broker.conf" >"$work/broker.log" 2>&1 &
broker_pid=$!
export NVR_CORE_CONTAINER="$name-ha"
export NVR_FIXTURE_CONTAINER="$name-nvr"
printf 'default_config:\nhttp:\n  server_port: 8123\n' >"$work/core/configuration.yaml"
docker run -d --name "$name-ha" --network "$name" -p 127.0.0.1::8123 \
  -v "$work/core:/config" "$core_image" >/dev/null
docker run -d --name "$name-cam" --network "$name" --network-alias testcam bluenviron/mediamtx:1.21.4 >/dev/null
camera=$(docker inspect "$name-cam" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
docker run -d --name "$name-onvif" --network "container:$name-cam" -e FIXTURE_CAMERA_IP="$camera" \
  -v "$PWD/deploy/haos/onvif_camera.py:/fixture.py:ro" -v "$work/camera_password:/run/fixture-pass:ro" \
  --entrypoint python3 "$image" /fixture.py >/dev/null
for quality in sd hd; do
  size=160x96
  if [[ "$quality" == hd ]]; then size=320x192; fi
  docker run -d --name "$name-$quality" --network "$name" --entrypoint ffmpeg "$image" \
    -nostdin -v error -re -f lavfi -i "testsrc2=size=$size:rate=10" -t 1200 \
    -c:v libx264 -threads 1 -g 10 -bf 0 -f rtsp -rtsp_transport tcp "rtsp://testcam:8554/$quality" >/dev/null
done
docker run -d --name "$name-nvr" --network "$name" --network-alias nvr -p 127.0.0.1::8088 \
  -v "$work/config:/data" -v "$work/media:/recordings" \
  -v "$work/admin_password:/run/secrets/admin_password:ro" -v "$work/viewer_password:/run/secrets/viewer_password:ro" \
  -v "$work/tls.crt:/usr/local/share/ca-certificates/fixture.crt:ro" "$image" >/dev/null
docker exec "$name-nvr" update-ca-certificates >/dev/null
core=$(docker port "$name-ha" 8123/tcp)
nvr=$(docker port "$name-nvr" 8088/tcp)
python3 deploy/haos/test-core.py "$work" "http://$core" "http://$nvr" "$gateway" "$camera"
