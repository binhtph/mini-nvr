#!/usr/bin/env bash
# The client uses Supervisor's documented address on a disposable isolated network.
set -euo pipefail
work=$(mktemp -d)
name="nvr-ingress-test-$$"
net="$name-net"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; docker network rm "$net" >/dev/null 2>&1 || true; sudo rm -rf -- "$work"' EXIT
mkdir -p "$work/data/config" "$work/media/mini-nvr/cam01"
python3 - "$work/data" <<'PY'
import json, secrets, sys, time
from pathlib import Path
root=Path(sys.argv[1])
(root/'options.json').write_text(json.dumps({'admin_password':secrets.token_urlsafe(24)}))
stamp=time.time()-300
(root/'config/web-service-job.json').write_text(json.dumps(
    dict(id=secrets.token_hex(12),target='mediamtx',state='unknown',created=stamp,updated=stamp)))
(root/'config/cameras.json').write_text(json.dumps({'cam01':{'label':'Fixture','sd':'rtsp://127.0.0.1:8554/fixture','mode':'OFF'}}))
PY
folder="$work/media/mini-nvr/cam01"
for minute in 00 01; do
  path="$folder/2026-01-01_00-${minute}-00-000000_+0000.mp4"
  ffmpeg -v error -f lavfi -i testsrc2=size=160x96:rate=10 -t 4 -c:v libx264 -threads 1 -g 10 "$path"
  touch -d '2026-01-01 00:02 UTC' "$path"
done
docker network create --internal --subnet 172.30.32.0/24 "$net"
docker run -d --name "$name" --network "$net" --ip 172.30.32.3 -v "$work/data:/data" -v "$work/media:/media" "${NVR_HA_TEST_IMAGE:-mini-nvr:homeassistant}"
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
  --entrypoint python3 "${NVR_INGRESS_CLIENT_IMAGE:-mini-nvr:docker}" /fixture.py

docker exec "$name" supervisorctl -c /opt/mini-nvr/supervisord.conf stop mediamtx
docker exec -i --workdir /opt/mini-nvr "$name" python3 - <<'PY'
import json
import secrets
import time
from pathlib import Path

from server import (SERVICE_JOB_COOLDOWN, acknowledge_app_maintenance, app_service_pid,
                    atomic_json, queue_service_restart, service_job, service_job_path)

cfg=json.loads(Path('/data/config/mini-nvr.json').read_text())
assert app_service_pid('mediamtx') == 0
stamp=time.time()-300
old_id=secrets.token_hex(12)
atomic_json(service_job_path(cfg), dict(id=old_id,target='mediamtx',state='unknown',created=stamp,updated=stamp))
closed=acknowledge_app_maintenance(cfg, {'id':old_id,'confirm':'ACKNOWLEDGE MAINTENANCE'})
assert closed['state']=='acknowledged' and app_service_pid('mediamtx')==0
time.sleep(SERVICE_JOB_COOLDOWN)
job=queue_service_restart(cfg, {'target':'mediamtx','confirm':'RESTART MEDIAMTX'})
deadline=time.monotonic()+100
while time.monotonic()<deadline:
    current=service_job(cfg)
    assert current['id']==job['id'] and current['state'] in ('queued','running','succeeded'), current
    if current['state']=='succeeded':
        assert app_service_pid('mediamtx')>0
        print('PASS App fixture: close unknown job while MediaMTX is stopped, then start and verify MediaMTX')
        break
    time.sleep(1)
else:
    raise AssertionError('Stopped MediaMTX failed to start')
PY
