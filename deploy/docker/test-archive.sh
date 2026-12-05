#!/usr/bin/env bash
# Disposable hosted Ubuntu AMD64 VM with NFS server/client and FFmpeg.
set -euo pipefail
: "${RUNNER_TEMP:?isolated runner required}"
work=$(mktemp -d "$RUNNER_TEMP/nvr-archive-XXXXXX")
minio_pid=
mkdir "$work/nas" "$work/mount" "$work/tls"
chmod 755 "$work"
cleanup() {
  sudo umount "$work/mount" || true
  sudo exportfs -u "127.0.0.1:$work/nas" || true
  if [[ -n "$minio_pid" ]]; then kill "$minio_pid" 2>/dev/null || true; fi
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
version=RELEASE.2025-09-07T16-13-09Z
curl --fail --silent --show-error --location --retry 3 --max-time 180 \
  "https://github.com/minio/minio/releases/download/$version/minio.linux-amd64.$version" -o "$work/minio"
echo "7c5bd8512c6e966455b1d198209358b2d191c77a83ab377c4073281065fb855f  $work/minio" | sha256sum -c
chmod 700 "$work/minio"
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
export NVR_S3_URL=https://localhost:$port
MINIO_BROWSER=off "$work/minio" server "$work/objects" --address "127.0.0.1:$port" \
  --certs-dir "$work/tls" >"$work/minio.log" 2>&1 &
minio_pid=$!
export AWS_CA_BUNDLE="$work/tls/public.crt"
for attempt in {1..40}; do curl -fsS --cacert "$AWS_CA_BUNDLE" "$NVR_S3_URL/minio/health/live" >/dev/null 2>&1 && break; sleep 1; done
ffmpeg -loglevel error -f lavfi -i testsrc2=size=160x96:rate=10 -t 2 -threads 1 -c:v libx264 "$work/clip.mp4"
PYTHONPATH=nvr_features python3 deploy/docker/test-archive.py "$work/clip.mp4" "$work/mount" "$work/nas"

original=$(sha256sum "$work/clip.mp4")
sudo mount -o remount,ro "$work/mount"
export NVR_TEST_NAS="$work/mount" NVR_TEST_SOURCE="127.0.0.1:$work/nas"
reject_nas() {
  PYTHONPATH=nvr_features python3 - <<'PY'
import os
from archive import NAS
try:
    NAS({'mount':os.environ['NVR_TEST_NAS'],'source':os.environ['NVR_TEST_SOURCE']}).test()
except OSError:
    pass
else:
    raise AssertionError('Unsafe NAS accepted')
PY
}
reject_nas
sudo umount "$work/mount"
reject_nas
test -z "$(ls -A "$work/mount")"
kill "$minio_pid"
wait "$minio_pid" || true
minio_pid=
PYTHONPATH=nvr_features python3 - <<'PY'
import os
from archive import S3
from botocore.exceptions import EndpointConnectionError
target = S3(dict(bucket='nvr-fixture',region='us-east-1',endpoint=os.environ['NVR_S3_URL'],
                 accessKey=os.environ['MINIO_ROOT_USER'],secretKey=os.environ['MINIO_ROOT_PASSWORD']))
try:
    target.test()
except EndpointConnectionError:
    pass
else:
    raise AssertionError('Offline S3 accepted')
PY
test "$(sha256sum "$work/clip.mp4")" = "$original"
ffmpeg -loglevel error -f lavfi -i testsrc2=size=160x96:rate=10 -t 1 -threads 1 -c:v libx264 "$work/next.mp4"
ffmpeg -loglevel error -i "$work/next.mp4" -frames:v 1 -f null -
echo 'PASS read-only NAS, missing mount and offline S3 preserve the local fixture clip'
