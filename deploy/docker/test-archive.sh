#!/usr/bin/env bash
# Disposable hosted Ubuntu VM only. Requires NFS server, client, FFmpeg and Docker.
set -euo pipefail
: "${RUNNER_TEMP:?isolated runner required}"
work=$(mktemp -d "$RUNNER_TEMP/nvr-archive-XXXXXX")
name=nvr-archive-$RANDOM-$$
mkdir "$work/nas" "$work/mount" "$work/tls"
chmod 755 "$work"
cleanup() {
  sudo umount "$work/mount" || true
  sudo exportfs -u "127.0.0.1:$work/nas" || true
  docker rm -f "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT
sudo systemctl start nfs-kernel-server
sudo exportfs -o rw,sync,no_subtree_check,no_root_squash "127.0.0.1:$work/nas"
sudo mount -t nfs -o vers=3,soft,timeo=10,retrans=1 "127.0.0.1:$work/nas" "$work/mount"
export MINIO_ROOT_USER MINIO_ROOT_PASSWORD
MINIO_ROOT_USER=$(openssl rand -hex 12)
MINIO_ROOT_PASSWORD=$(openssl rand -hex 32)
openssl req -x509 -newkey rsa:2048 -nodes -subj /CN=localhost -addext subjectAltName=DNS:localhost \
  -days 1 -keyout "$work/tls/private.key" -out "$work/tls/public.crt" 2>/dev/null
docker run -d --name "$name" -p 127.0.0.1::9000 -e MINIO_ROOT_USER -e MINIO_ROOT_PASSWORD \
  -v "$work/tls:/tls:ro" quay.io/minio/minio:RELEASE.2025-09-07T16-13-09Z server /data --certs-dir /tls >/dev/null
port=$(docker port "$name" 9000/tcp)
export NVR_S3_URL=https://localhost:${port##*:}
export AWS_CA_BUNDLE="$work/tls/public.crt"
for attempt in {1..40}; do curl -fsS --cacert "$AWS_CA_BUNDLE" "$NVR_S3_URL/minio/health/live" >/dev/null 2>&1 && break; sleep 1; done
ffmpeg -loglevel error -f lavfi -i testsrc2=size=160x96:rate=10 -t 2 -threads 1 -c:v libx264 "$work/clip.mp4"
PYTHONPATH=nvr_features python3 deploy/docker/test-archive.py "$work/clip.mp4" "$work/mount" "$work/nas"
