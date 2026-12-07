#!/usr/bin/env bash
# Compose migration with isolated config and media, an offline backup and a pinned previous image.
set -euo pipefail
umask 077
work=$(mktemp -d)
project=nvr-migrate-$$
baseline=ghcr.io/binhtph/mini-nvr@sha256:3cc57cf37d6fdcf5341dd9c1aeae0300ddee8853bdc79ac7d835321803f1e390
baseline_version=2.9.10.1
export RECORDINGS_DIR="$work/media" ADMIN_PASSWORD_FILE="$work/admin" VIEWER_PASSWORD_FILE="$work/viewer"
mkdir "$work/config" "$RECORDINGS_DIR"
openssl rand -hex 24 > "$work/admin"
openssl rand -hex 24 > "$work/viewer"
cat > "$work/test.yml" <<EOF
services:
  nvr:
    image: \${FIXTURE_IMAGE:?}
    ports: !reset []
    volumes:
      - "$work/config:/data"
EOF
compose=(docker compose -p "$project" -f deploy/docker/compose.yaml -f "$work/test.yml")
export FIXTURE_IMAGE="$baseline"
cleanup() {
  "${compose[@]}" down >/dev/null 2>&1 || true
  sudo rm -rf -- "$work"
}
trap cleanup EXIT
docker pull "$baseline" >/dev/null
start() {
  export FIXTURE_IMAGE="$1"
  "${compose[@]}" up --no-build --force-recreate -d >/dev/null
  for i in {1..45}; do
    if "${compose[@]}" exec -T nvr curl -fsS http://127.0.0.1:8091/nvr/ready >/dev/null 2>&1; then break; fi
    sleep 1
  done
  "${compose[@]}" exec -T nvr curl -fsS http://127.0.0.1:8091/nvr/ready >/dev/null
  [[ "$("${compose[@]}" exec -T nvr cat VERSION)" == "$2" ]]
}
fingerprint() {
  "${compose[@]}" exec -T nvr python3 -c 'import hashlib,json; from pathlib import Path
p=Path("/data/config")
files=[(p/name).read_bytes() for name in ("cameras.json","settings.json","event-source-fixture.json")]
files += [json.loads((p/"mini-nvr.json").read_text())["adminHash"].encode(), Path("/recordings/fixture.mp4").read_bytes()]
print(hashlib.sha256(b"".join(files)).hexdigest())'
}
start "$baseline" "$baseline_version"
"${compose[@]}" exec -T nvr ffmpeg -v error -f lavfi -i testsrc2=size=160x96:rate=10 -t 2 -threads 1 -c:v libx264 /recordings/fixture.mp4
"${compose[@]}" exec -T nvr python3 -c 'from pathlib import Path; Path("/data/config/event-source-fixture.json").write_text("{}")'
original=$(fingerprint)
"${compose[@]}" stop >/dev/null
sudo tar -C "$work/config" -cf "$work/config.tar" .
start mini-nvr:docker "$(cat VERSION)"
[[ "$(fingerprint)" == "$original" ]]
"${compose[@]}" exec -T nvr ffmpeg -v error -i /recordings/fixture.mp4 -frames:v 1 -f null -
"${compose[@]}" stop >/dev/null
sudo mv "$work/config" "$work/post-upgrade"
mkdir "$work/config"
sudo tar -C "$work/config" -xf "$work/config.tar"
start "$baseline" "$baseline_version"
[[ "$(fingerprint)" == "$original" ]]
echo 'PASS Compose upgrade, preserved configuration and clip, rollback with the previous image digest and offline state'
