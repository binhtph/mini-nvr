#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ $EUID == 0 ]] || { echo 'Run as root: sudo bash install.sh'; exit 1; }
# Opt-in install only missing packages; do not upgrade working FFmpeg.
if [[ ${NVR_INSTALL_DEPS:-0} == 1 ]]; then
  packages=()
  if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then packages+=(ffmpeg); fi
  if [[ ${NVR_INSTALL_EVENT_DEPS:-0} == 1 ]]; then
    /usr/bin/python3 -c 'import websocket' 2>/dev/null || packages+=(python3-websocket)
    /usr/bin/python3 -c 'import paho.mqtt.client' 2>/dev/null || packages+=(python3-paho-mqtt)
  fi
  if [[ ${NVR_INSTALL_S3_DEPS:-0} == 1 ]]; then
    /usr/bin/python3 -c 'import boto3' 2>/dev/null || packages+=(python3-boto3)
  fi
  if (( ${#packages[@]} )); then apt-get update; apt-get install -y --no-install-recommends "${packages[@]}"; fi
fi
for cmd in python3 ffmpeg ffprobe curl docker systemctl systemd-run systemd-tmpfiles findmnt flock realpath ss mountpoint; do
  command -v "$cmd" >/dev/null || { echo "Missing $cmd"; exit 1; }
done
source "$SRC/project-path.sh"
select_project upgrade "$@"
exec 9>/run/mini-nvr-maintenance.lock; flock -n 9 || { echo "Another NVR maintenance operation is running"; exit 1; }
WEB="$BASE/webui"
DEST=$BASE/backend
CONFIG=$BASE/config
BACKUPS=$BASE/backups
[[ -f "$BASE/.fresh-nvr" ]] || { echo 'This upgrade requires an existing dynamic-registry project (.fresh-nvr). Legacy YAML installation: back up first; use fresh-install on a separate host or migrate explicitly.'; exit 1; }
python3 -c 'from cryptography.hazmat.primitives.ciphers.aead import AESGCM' || { echo 'Install python3-cryptography first'; exit 1; }
for f in "$BASE/.env" "$BASE/mediamtx.yml" "$WEB/docker-compose.yml" "$WEB/nginx.conf" "$WEB/html/index.html" "$WEB/.htpasswd" /etc/cron.d/camera-backup "$BASE/cleanup.py"; do
  [[ -f "$f" ]] || { echo "Missing prerequisite: $f"; exit 1; }
done
# Confirm existing Nginx service uses the known bind mount and authentication.
cd "$WEB"
docker compose -p camera-webui config --quiet
web_mounts=$(docker inspect camera-webui --format '{{range .Mounts}}{{println .Source "=>" .Destination}}{{end}}')
grep -Fxq "$WEB/.htpasswd => /etc/nginx/.htpasswd" <<< "$web_mounts" || { echo 'Nginx mount does not belong to selected project'; exit 1; }
mtx_mounts=$(docker inspect mediamtx --format '{{range .Mounts}}{{println .Source "=>" .Destination}}{{end}}')
grep -Fxq "$BASE/mediamtx.yml => /mediamtx.yml" <<< "$mtx_mounts" || { echo 'MediaMTX mount does not belong to selected project'; exit 1; }
# Read only storage values; never source or print the RTSP credentials.
mapfile -t STORAGE < <(python3 - "$BASE/.env" <<'PY'
import sys,math
from pathlib import Path
p={}
for line in Path(sys.argv[1]).read_text().splitlines():
    if '=' in line and not line.lstrip().startswith('#'):
        k,v=line.split('=',1)
        if k.strip() in ('RECORDINGS_DIR','RECORDINGS_LIMIT_GIB'): p[k.strip()]=v.strip().strip('"\'')
r=p['RECORDINGS_DIR']; q=float(p['RECORDINGS_LIMIT_GIB'])
assert r.startswith('/') and '\n' not in r and math.isfinite(q) and q>=.05
print(r);print(q)
PY
)
[[ ${#STORAGE[@]} == 2 ]] || { echo 'Invalid storage configuration'; exit 1; }
REC=${STORAGE[0]}; HARD=${STORAGE[1]}
[[ -d "$REC" && "$(realpath -e "$REC")" == "$REC" ]] || { echo 'Recording directory missing or contains symlink'; exit 1; }
# systemd path directives below support standard Linux paths without whitespace/escaping.
[[ "$REC" =~ ^/[a-zA-Z0-9_./-]+$ ]] || { echo 'Unsupported characters in storage path'; exit 1; }
MOUNT=$(findmnt -n -o TARGET -T "$REC")
[[ ! -f "$BASE/.storage-mount" || "$(cat "$BASE/.storage-mount")" == "$MOUNT" ]] || { echo "Storage mount differs from recorded mount"; exit 1; }
grep -Fxq "$REC => /recordings" <<< "$mtx_mounts" || { echo "Recording bind does not match .env"; exit 1; }
PID=$(docker inspect -f '{{.State.Pid}}' mediamtx)
[[ "$PID" =~ ^[1-9][0-9]*$ && "$(stat -Lc '%d:%i' "$REC")" == "$(stat -Lc '%d:%i' "/proc/$PID/root/recordings")" ]] || { echo "MediaMTX recording bind is stale/missing; stop and recreate with storage mounted"; exit 1; }
[[ "$MOUNT" =~ ^/[a-zA-Z0-9_./-]*$ ]] || { echo 'Unsupported mount path'; exit 1; }
if [[ "$REC" != "$BASE/recordings" && "$MOUNT" == / ]]; then echo 'External storage is not mounted; refusing install'; exit 1; fi
if [[ "$REC" == /mnt/camera/* ]]; then mountpoint -q /mnt/camera || { echo '/mnt/camera is not mounted'; exit 1; }; fi
curl -fsS --max-time 5 http://127.0.0.1:9997/v3/config/paths/list >/dev/null || { echo 'MediaMTX Control API unavailable'; exit 1; }
listeners=$(tcp_listeners 8888) || exit 1
[[ -n "$listeners" ]] || { echo 'MediaMTX HLS server unavailable'; exit 1; }
systemctl is-active --quiet cron || { echo 'Existing storage-guard cron is inactive'; exit 1; }
grep -Fq "$BASE/" /etc/cron.d/camera-backup || { echo "Storage guard belongs to another project"; exit 1; }
if [[ -f /etc/systemd/system/mini-nvr.service ]]; then grep -Fq "$BASE/" /etc/systemd/system/mini-nvr.service || { echo "Backend unit belongs to another project"; exit 1; }; fi
if ! systemctl is-active --quiet mini-nvr.service; then
  listeners=$(tcp_listeners 8091) || exit 1
  [[ -z "$listeners" ]] || { echo 'Port 8091 is already in use'; exit 1; }
fi
# The project holds root-executed code and credentials. All ancestors must be trusted.
# All project ancestors must belong to trusted administrators.
chown root:root "$BASE"; chmod 700 "$BASE"
if [[ ${NVR_INSTALL_ARCHIVE_DEPS:-0} == 1 ]]; then
  bash "$SRC/deploy/standalone/install-archive-deps.sh" "$BASE"
fi
backend_python=/usr/bin/python3
if [[ -e "$BASE/archive-python" || -L "$BASE/archive-python" ]]; then
  [[ ! -L "$BASE/archive-python" && "$(stat -c '%u:%a' -- "$BASE/archive-python")" == 0:700 &&
     -x "$BASE/archive-python/bin/python3" ]] || { echo 'Invalid archive-python environment' >&2; exit 1; }
  backend_python=$BASE/archive-python/bin/python3
fi
install -d -o root -g root -m 700 "$BACKUPS" "$CONFIG" "$DEST" "$BASE/system"

BACKUP=$(mktemp -d "$BACKUPS/$(date +%Y%m%d-%H%M%S)-XXXXXX")
# Keep all backups outside the web root. A manifest distinguishes absent files.
paths=("$BASE/README.md" "$BASE/TEST-RESULTS.md" "$BASE/backup-project.sh" "$BASE/resume-install.sh" "$BASE/uninstall.sh" "$BASE/VERSION" "$BASE/system" "$WEB/nginx.conf" "$WEB/html/index.html" "$WEB/html/nvr.css" "$WEB/html/nvr.js" "$DEST/server.py" "$DEST/cleanup.py" "$DEST/nvr_features" "$CONFIG" "$BASE/status.sh" "$BASE/cleanup.py" /etc/cron.d/camera-backup /etc/systemd/system/mini-nvr.service /etc/tmpfiles.d/mini-nvr.conf)
systemctl is-enabled --quiet mini-nvr.service && touch "$BACKUP/was-enabled" || true
systemctl is-active --quiet mini-nvr.service && touch "$BACKUP/was-active" || true
trap 'rc=$?; if [[ -f "$BACKUP/was-active" ]]; then systemctl start mini-nvr.service || true; fi; exit "$rc"' ERR
if [[ -f "$BACKUP/was-active" ]]; then systemctl stop mini-nvr.service; fi
for i in "${!paths[@]}"; do
  printf '%s\n' "${paths[$i]}" >> "$BACKUP/paths"
  [[ ! -e "${paths[$i]}" ]] || cp -a -- "${paths[$i]}" "$BACKUP/$i"
done
install -d -m 700 "$DEST"
install -m 700 "$SRC/rollback.sh" "$DEST/rollback.sh"
rollback_error() {
  rc=$?; trap - ERR; echo "Install failed; restoring backup: $BACKUP" >&2
  NVR_INTERNAL_ROLLBACK=1 bash "$DEST/rollback.sh" "$BACKUP" || echo 'Automatic rollback incomplete; run rollback manually.' >&2
  exit "$rc"
}
trap rollback_error ERR
systemctl stop mini-nvr.service 2>/dev/null || true
# Copy old state only when the new canonical file is absent. Old files stay as rollback copies.
for name in cameras.json settings.json; do
  if [[ ! -e "$CONFIG/$name" && -f "/var/lib/mini-nvr/$name" ]]; then install -m 600 "/var/lib/mini-nvr/$name" "$CONFIG/$name"; fi
done
if [[ ! -e "$CONFIG/mini-nvr.json" && -f /etc/mini-nvr.json ]]; then install -m 600 /etc/mini-nvr.json "$CONFIG/mini-nvr.json"; fi
# An empty fresh install must not accidentally import old data (fresh installer archives old state).
install -m 700 "$SRC/cleanup.py" "$DEST/cleanup.py"
install -m 700 "$SRC/cleanup.py" "$BASE/cleanup.py"
install -m 755 "$SRC/status.sh" "$BASE/status.sh"
install -d -m 700 "$DEST/nvr_features"
install -m 600 "$SRC"/nvr_features/*.py "$DEST/nvr_features/"
install -m 700 "$SRC/server.py" "$DEST/server.py"
chmod 600 "$BASE/.env"
find "$CONFIG" -maxdepth 1 -type f -name "*.json" -exec chmod 600 {} +
python3 -m py_compile "$DEST/server.py"
python3 - "$REC" "$MOUNT" "$HARD" "$CONFIG" <<'PY'
import json,sys,os,getpass,hashlib,secrets
from pathlib import Path
config=Path(sys.argv[4]); target=config/'mini-nvr.json'
p={'recordings':sys.argv[1],'mount':sys.argv[2],'hardGiB':float(sys.argv[3]),'state':str(config),'cache':'/run/mini-nvr/cache','lock':'/run/camera-backup.lock','port':8091,'fresh':(config.parent/'.fresh-nvr').is_file()}
old={}
try:
    with target.open() as f: old=json.load(f)
except FileNotFoundError: pass
if old.get('adminHash'):
    p['adminHash']=old['adminHash']
else:
    print('Create a separate Mini NVR admin password (minimum 10 characters).',flush=True)
    while True:
        password=getpass.getpass('Admin password: ')
        if not 10<=len(password)<=256:
            print('Password must be 10–256 characters. Try again.',flush=True); continue
        if password!=getpass.getpass('Confirm password: '):
            print('Passwords do not match. Try again.',flush=True); continue
        break
    salt=secrets.token_bytes(16)
    p['adminHash']=salt.hex()+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),salt,300000).hex()
from tempfile import NamedTemporaryFile
for dest,value in ((target,p),(config/'storage.json',{'recordings':p['recordings'],'mount':p['mount'],'hardGiB':p['hardGiB']})):
    with NamedTemporaryFile(mode='w',dir=config,delete=False) as f:
        json.dump(value,f,indent=2); f.flush(); os.fsync(f.fileno()); name=f.name
    os.replace(name,dest); os.chmod(dest,0o600)
PY
cat > /etc/tmpfiles.d/mini-nvr.conf <<'EOF'
f /run/camera-backup.lock 0600 root root -
f /run/mini-nvr-maintenance.lock 0600 root root -
EOF
chmod 644 /etc/tmpfiles.d/mini-nvr.conf
systemd-tmpfiles --create /etc/tmpfiles.d/mini-nvr.conf
cat > /etc/systemd/system/mini-nvr.service <<EOF
[Unit]
Description=Mini NVR backend (loopback only)
After=network.target docker.service systemd-tmpfiles-setup.service
RequiresMountsFor=$REC

[Service]
Type=simple
ExecStart=$backend_python $DEST/server.py --config $CONFIG/mini-nvr.json
Restart=on-failure
RestartSec=3
User=root
Group=root
UMask=0077
RuntimeDirectory=mini-nvr
RuntimeDirectoryMode=0700
ProtectSystem=strict
ReadWritePaths=$REC $CONFIG /run/camera-backup.lock
NoNewPrivileges=true
PrivateTmp=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
CapabilityBoundingSet=CAP_DAC_OVERRIDE CAP_FOWNER
Nice=10
CPUQuota=150%
MemoryMax=384M
TasksMax=96
LimitNOFILE=512

[Install]
WantedBy=multi-user.target
EOF
chmod 644 /etc/systemd/system/mini-nvr.service
# Keep the independent guard under the existing shared lock.
cat > /etc/cron.d/camera-backup <<EOF
* * * * * root /usr/bin/flock -n /run/camera-backup.lock /usr/bin/python3 $DEST/cleanup.py --config $CONFIG/storage.json 2>&1 | /usr/bin/logger -t camera-backup
EOF
chmod 644 /etc/cron.d/camera-backup
install -m 644 /etc/cron.d/camera-backup "$BASE/system/camera-backup.cron"
install -m 644 /etc/systemd/system/mini-nvr.service "$BASE/system/mini-nvr.service"
install -m 644 /etc/tmpfiles.d/mini-nvr.conf "$BASE/system/mini-nvr.tmpfiles.conf"
systemctl daemon-reload
systemctl enable mini-nvr.service
systemctl restart mini-nvr.service
for i in {1..10}; do
  if curl -fsS --max-time 2 http://127.0.0.1:8091/nvr/health | grep -q '"storageOK": true'; then break; fi
  sleep 1
done
curl -fsS --max-time 5 http://127.0.0.1:8091/nvr/health | grep -q '"storageOK": true'
# Copy the new UI, retain existing compose and .htpasswd. File bind mounts need recreate.
install -m 644 "$SRC/web/index.html" "$WEB/html/index.html"
release="$(cat "$SRC/VERSION")"
[[ "$release" =~ ^[0-9]+(\.[0-9]+){1,3}(-(beta|rc)\.[0-9]+)?$ ]] || { echo 'Invalid VERSION'; false; }
sed -i -E "s/(id=\"(releaseVersion|footerVersion)\">)[^<]*/\\1${release}/" "$WEB/html/index.html"
grep -Fq "id=\"releaseVersion\">${release}</span>" "$WEB/html/index.html"
grep -Fq "id=\"footerVersion\">${release}</span>" "$WEB/html/index.html"
install -m 644 "$SRC/web/nvr.css" "$WEB/html/nvr.css"
install -m 644 "$SRC/web/nvr.js" "$WEB/html/nvr.js"
install -m 644 "$SRC/nginx.conf" "$WEB/nginx.conf"
docker compose -p camera-webui run --rm --no-deps webui nginx -t
docker compose -p camera-webui up -d --force-recreate webui
for i in {1..10}; do
  code=$(curl -s --max-time 2 -o /dev/null -w '%{http_code}' http://127.0.0.1:8088/ || true)
  [[ "$code" == 401 ]] && break
  sleep 1
done
[[ "$code" == 401 ]] || { echo "Expected WebUI Basic Auth 401, got $code"; false; }
install -m 644 "$SRC/README.md" "$BASE/README.md"
install -m 644 "$SRC/TEST-RESULTS.md" "$BASE/TEST-RESULTS.md"
install -m 700 "$SRC/backup-project.sh" "$BASE/backup-project.sh"
install -m 700 "$SRC/nvr-backup.py" "$BASE/nvr-backup.py"
install -m 700 "$SRC/resume-install.sh" "$BASE/resume-install.sh"
install -m 700 "$SRC/uninstall.sh" "$BASE/uninstall.sh"
install -m 644 "$SRC/VERSION" "$BASE/VERSION"
ln -sfn "$BACKUP" "$BACKUPS/latest"
trap - ERR
printf '\nMini NVR installed. Web: http://HOST-IP:8088\nProject: %s\nBackup: %s\nBackend log: journalctl -u mini-nvr -n 50\nRollback: bash %s/backend/rollback.sh\nMediaMTX was not restarted; storage guard cron now uses project config.\n' "$BASE" "$BACKUP" "$BASE"
