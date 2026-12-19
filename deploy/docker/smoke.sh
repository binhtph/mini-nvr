#!/usr/bin/env bash
set -euo pipefail
work=$(mktemp -d)
name=mini-nvr-test-${RANDOM}-$$
volume="$name-data"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; docker volume rm "$volume" >/dev/null 2>&1 || true; rm -rf -- "$work"' EXIT
mkdir "$work/rec" "$work/secrets"
for role in viewer admin; do openssl rand -hex 2 > "$work/secrets/${role}_password"; done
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
assert services["mediamtxVersion"] == mtx["version"] == "v1.22.1-nvr.1"
print("PASS Docker service versions from running Backend and MediaMTX")
'
check_viewer() {
  docker exec "$name" python3 -c '
import base64
import json
import sys
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

root = "http://127.0.0.1:8088/"
secrets = Path("/run/secrets")
viewer = sys.argv[1].encode() if len(sys.argv) > 1 else (secrets / "viewer_password").read_bytes().rstrip(b"\r\n")
admin = (secrets / "admin_password").read_text().rstrip("\r\n")
try:
    urlopen(root, timeout=5)
except HTTPError as error:
    assert error.code == 401
else:
    raise AssertionError("Viewer Basic Auth is missing")
auth = "Basic " + base64.b64encode(b"viewer:" + viewer).decode()
with urlopen(Request(root, headers={"Authorization": auth}), timeout=5) as response:
    assert response.status == 200
request = Request(root + "nvr/auth/login", json.dumps({"adminPassword": admin}).encode(),
                  {"Authorization": auth, "Content-Type": "application/json", "X-NVR-Action": "1"})
with urlopen(request, timeout=5) as response:
    assert json.load(response)["ok"]
    cookie = SimpleCookie(response.headers["Set-Cookie"])
if len(sys.argv) > 2:
    change = {"newPassword":sys.argv[2]}
    headers = {"Authorization":auth,"Content-Type":"application/json","X-NVR-Action":"1"}
    route = root + "nvr/config/viewer-password"
    try:
        urlopen(Request(route, json.dumps(change).encode(), headers), timeout=5)
    except HTTPError as error:
        assert error.code == 403
    else:
        raise AssertionError("Viewer changed password without an Admin session")
    headers["Cookie"] = "; ".join(f"{name}={item.value}" for name, item in cookie.items())
    with urlopen(Request(route, json.dumps(change).encode(), headers), timeout=5) as response:
        assert json.load(response)["ok"]
    try:
        urlopen(Request(root,headers={"Authorization":auth}), timeout=5)
    except HTTPError as error:
        assert error.code == 401
    else:
        raise AssertionError("Previous Viewer password is still accepted")
' "$@"
}
check_viewer
docker exec -i --workdir /opt/mini-nvr "$name" python3 - <<'PY'
import json, time, secrets
from pathlib import Path
from server import (acknowledge_app_maintenance, app_service_pid,
                    atomic_json, service_job_path, recover_maintenance_after_boot)
cfg=json.loads(Path('/data/config/mini-nvr.json').read_text())
pid=app_service_pid('mediamtx')
assert pid>0
stamp=time.time()
job=dict(id=secrets.token_hex(12),target='mediamtx',state='unknown',created=stamp,updated=stamp)
atomic_json(service_job_path(cfg),job)
closed=acknowledge_app_maintenance(cfg,dict(id=job['id'],confirm='ACKNOWLEDGE MAINTENANCE'))
assert closed['state']=='acknowledged' and app_service_pid('mediamtx')==pid
boot=next(int(line.split()[1]) for line in Path('/proc/stat').read_text().splitlines()
          if line.startswith('btime '))
job.update(created=boot-120,updated=boot-60)
atomic_json(service_job_path(cfg),job)
recover_maintenance_after_boot(cfg)
assert json.loads(service_job_path(cfg).read_text())['state']=='acknowledged'
assert app_service_pid('mediamtx')==pid
print('PASS Docker closes unverified maintenance without restarting MediaMTX')
PY
fingerprint() {
  docker exec "$name" python3 -c 'import hashlib,json; from pathlib import Path; p=Path("/data/config"); print(hashlib.sha256(json.loads((p/"mini-nvr.json").read_text())["adminHash"].encode()+(p/"cameras.json").read_bytes()+(p/"settings.json").read_bytes()).hexdigest())'
}
before=$(fingerprint)
docker stop --time 25 "$name"
docker rm "$name"
: > "$work/secrets/viewer_password"
start
test "$before" = "$(fingerprint)"
check_viewer '' ui-fixture
check_viewer ui-fixture
docker stop --time 25 "$name"
docker rm "$name"
start
test "$before" = "$(fingerprint)"
check_viewer ui-fixture
echo "PASS Docker short Admin, short and empty Viewer, authenticated change and persistence across recreate"
