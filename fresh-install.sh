#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ $EUID == 0 ]] || { echo 'Run as root: sudo bash fresh-install.sh'; exit 1; }
for cmd in docker python3 curl flock findmnt mountpoint systemctl openssl htpasswd ss realpath; do command -v "$cmd" >/dev/null || { echo "Missing $cmd; see README"; exit 1; }; done
source "$SRC/project-path.sh"
select_project fresh "$@"
exec 9>/run/mini-nvr-maintenance.lock; flock -n 9 || { echo "Another NVR maintenance operation is running"; exit 1; }
WEB=$BASE/webui
CONFIG=$BASE/config
DEST=$BASE/backend
# A fresh install must not take ownership of an unrelated non-empty directory.
if [[ -e "$BASE" ]]; then
  [[ -d "$BASE" && ! -L "$BASE" ]] || { echo 'Project must be a directory'; exit 1; }
  [[ -z "$(find "$BASE" -mindepth 1 -maxdepth 1 ! -name recordings -print -quit)" ]] || { echo 'Project directory is not empty. For a partial fresh installation use install.sh --project-dir; otherwise choose a new directory.'; exit 1; }
  [[ ! -e "$BASE/recordings" || -d "$BASE/recordings" && ! -L "$BASE/recordings" ]] || { echo 'Invalid recordings directory'; exit 1; }
fi
docker info >/dev/null; docker compose version >/dev/null
/usr/bin/python3 -c 'from cryptography.hazmat.primitives.ciphers.aead import AESGCM' || { echo "Install python3-cryptography first"; exit 1; }
[[ ! -e "$BASE/.env" && ! -e "$BASE/mediamtx.yml" && ! -e "$BASE/docker-compose.yml" && ! -e "$WEB/docker-compose.yml" && ! -e "$CONFIG/mini-nvr.json" && ! -e "$CONFIG/cameras.json" && ! -e "$CONFIG/settings.json" ]] || { echo 'Existing config detected. Use install.sh for upgrade, or archive old config manually before fresh install.'; exit 1; }
fresh_host_available() {
  local port listeners
  if docker container inspect mediamtx >/dev/null 2>&1 || docker container inspect camera-webui >/dev/null 2>&1 || [[ -e /var/lib/mini-nvr || -e /etc/mini-nvr.json || -e /etc/cron.d/camera-backup || -e /etc/systemd/system/mini-nvr.service ]]; then
    echo 'Existing Mini NVR or same-name containers detected. Fresh install will not replace them. Use install.sh/resume-install.sh or uninstall the verified old instance first.' >&2
    return 1
  fi
  for port in 8554 8888 9996 9997 8088 8091; do
    listeners=$(tcp_listeners "$port") || return 1
    [[ -z "$listeners" ]] || { echo "Port $port in use. Resolve before retrying."; return 1; }
  done
}
fresh_host_available
echo 'Fresh install: creates MediaMTX, Nginx, safety cron, and Mini NVR backend.'
echo 'Does NOT remove any recordings or replace an existing instance. Use upgrade/resume instead.'
read -rp 'Type FRESH to continue: ' confirm; [[ $confirm == FRESH ]] || exit 1

read -rp "Recording directory [$BASE/recordings]: " REC; REC=${REC:-$BASE/recordings}
[[ "$REC" =~ ^/[a-zA-Z0-9_./-]+$ && "$REC" != / && "$REC" == "$(realpath -m "$REC")" ]] || { echo 'Invalid storage path'; exit 1; }
if [[ -e "$REC" ]]; then
  [[ -d "$REC" ]] || { echo 'Invalid recordings directory'; exit 1; }
  [[ -z "$(find "$REC" -mindepth 1 -maxdepth 1 -print -quit)" ]] || { echo 'Recording directory is not empty. Choose an empty directory to avoid orphaned video or deletion by quota.'; exit 1; }
fi
parent=$REC; while [[ ! -d "$parent" ]]; do parent=$(dirname "$parent"); done
MOUNT=$(findmnt -n -o TARGET -T "$parent")
if [[ "$REC" != "$BASE/recordings" ]]; then
  [[ "$REC" != "$BASE" && "$REC" != "$BASE/"* && "$BASE" != "$REC/"* ]] || { echo 'External video storage must not overlap the project'; exit 1; }
  [[ "$MOUNT" != / ]] && mountpoint -q "$MOUNT" || { echo 'External storage must already be mounted; refusing fallback to root'; exit 1; }
fi
storage_check=(/usr/bin/python3 "$SRC/deploy/standalone/fresh-storage.py" "$parent" "$MOUNT")
DEFAULT_HARD=$("${storage_check[@]}")
DEFAULT_RET=30m
if [[ "$MOUNT" != / ]]; then DEFAULT_RET=48h; fi
read -rp "Safety hard cap GiB [$DEFAULT_HARD]: " HARD; HARD=${HARD:-$DEFAULT_HARD}
read -rp "Maximum recording age (e.g. 30m, 24h, 48h) [$DEFAULT_RET]: " RET; RET=${RET:-$DEFAULT_RET}
[[ "$RET" =~ ^[1-9][0-9]{0,8}[mhs]$ ]] || { echo 'Invalid duration (use m/h/s)'; exit 1; }
"${storage_check[@]}" "$HARD"

# Install missing MQTT support for fresh instances. FFmpeg and WebSocket stay opt-in.
packages=()
/usr/bin/python3 -c 'import paho.mqtt.client' 2>/dev/null || packages+=(python3-paho-mqtt)
if [[ ${NVR_INSTALL_DEPS:-0} == 1 ]]; then
  if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then packages+=(ffmpeg); fi
  if [[ ${NVR_INSTALL_EVENT_DEPS:-0} == 1 ]]; then
    /usr/bin/python3 -c 'import websocket' 2>/dev/null || packages+=(python3-websocket)
  fi
fi
if (( ${#packages[@]} )); then
  apt-get update
  apt-get install -y --no-install-recommends "${packages[@]}"
fi
/usr/bin/python3 -c 'import paho.mqtt.client' 2>/dev/null || { echo 'MQTT support unavailable: install python3-paho-mqtt and retry.' >&2; exit 1; }
for cmd in ffmpeg ffprobe; do command -v "$cmd" >/dev/null || { echo "Missing $cmd; see README"; exit 1; }; done

[[ "$(findmnt -n -o TARGET -T "$parent")" == "$MOUNT" ]] || { echo 'Recording storage mount changed; retry after verifying it.'; exit 1; }
"${storage_check[@]}" "$HARD"
fresh_host_available
mkdir -p "$REC"
[[ "$(findmnt -n -o TARGET -T "$REC")" == "$MOUNT" ]] || { echo 'Recording storage mount changed; retry after verifying it.'; exit 1; }
[[ -z "$(find "$REC" -mindepth 1 -maxdepth 1 -print -quit)" ]] || { echo 'Recording directory is not empty. Choose an empty directory to avoid orphaned video or deletion by quota.'; exit 1; }
# All service files are root-managed. Do not run from a user-writable repository on untrusted multi-user machines.
mkdir -p "$BASE"
chown root:root "$BASE"; chmod 700 "$BASE"
bash "$SRC/deploy/standalone/install-archive-deps.sh" "$BASE"
mkdir -p "$WEB/html"
chmod 755 "$WEB/html"
install -d -o root -g root -m 700 "$CONFIG" "$DEST" "$BASE/backups"
printf 'RECORDINGS_DIR=%s\nRECORDINGS_LIMIT_GIB=%s\n' "$REC" "$HARD" > "$BASE/.env"
printf '%s\n' "$MOUNT" > "$BASE/.storage-mount"
touch "$BASE/.fresh-nvr"
cat > "$BASE/docker-compose.yml" <<'EOF'
services:
  mediamtx:
    image: bluenviron/mediamtx:1.21.4
    container_name: mediamtx
    restart: unless-stopped
    network_mode: host
    volumes:
      - ./mediamtx.yml:/mediamtx.yml:ro
      - /etc/localtime:/etc/localtime:ro
      - type: bind
        source: ${RECORDINGS_DIR}
        target: /recordings
        bind:
          create_host_path: false
    logging:
      driver: json-file
      options:
        max-size: "5m"
        max-file: "2"
EOF
cat > "$BASE/mediamtx.yml" <<EOF
logLevel: info
logDestinations: [stdout]
readTimeout: 15s
writeTimeout: 15s
api: yes
apiAddress: 127.0.0.1:9997
playback: yes
playbackAddress: 127.0.0.1:9996
rtsp: yes
rtspAddress: 127.0.0.1:8554
rtspTransports: [tcp]
rtmp: no
hls: yes
hlsAddress: 127.0.0.1:8888
hlsAlwaysRemux: no
hlsVariant: fmp4
hlsSegmentCount: 7
hlsSegmentDuration: 2s
hlsMuxerCloseAfter: 20s
webrtc: no
srt: no
moq: no
pathDefaults:
  sourceOnDemand: yes
  sourceOnDemandStartTimeout: 20s
  sourceOnDemandCloseAfter: 10s
  rtspTransport: tcp
  record: no
  recordPath: /recordings/%path/%Y-%m-%d_%H-%M-%S-%f_%z
  recordFormat: fmp4
  recordPartDuration: 1s
  recordSegmentDuration: 1m
  recordDeleteAfter: 0s
paths: {}
EOF
PYTHONPATH="$SRC" python3 - "$BASE" "$RET" <<'PY'
import json,sys
from pathlib import Path
from nvr_features.local_archive import age_seconds,native_config_stamp
base=Path(sys.argv[1])
settings=native_config_stamp((base/'mediamtx.yml').read_bytes(),age_seconds(sys.argv[2]))
(base/'config/local-recording-age.json').write_text(json.dumps(settings)+'\n')
PY
cat > "$WEB/docker-compose.yml" <<'EOF'
services:
  webui:
    image: nginx:alpine
    container_name: camera-webui
    restart: unless-stopped
    network_mode: host
    volumes:
      - ./html:/usr/share/nginx/html:ro
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./.htpasswd:/etc/nginx/.htpasswd:ro
    logging:
      driver: json-file
      options:
        max-size: "5m"
        max-file: "2"
EOF
install -m 644 "$SRC/nginx.conf" "$WEB/nginx.conf"
# Temporary page before the backend installation; still behind Basic Auth.
printf '<!doctype html><title>Mini NVR</title><p>Installation in progress</p>\n' > "$WEB/html/index.html"; chmod 644 "$WEB/html/index.html"
echo 'Set Web UI login password for viewer:'
htpasswd -c -m "$WEB/.htpasswd" viewer
chmod 644 "$WEB/.htpasswd"
# Optional preset: credentials never echoed or placed on shell command line.
read -rp 'Configure Hikvision 8-camera preset (channels 1-7,9)? [y/N]: ' preset
if [[ ${preset,,} == y ]]; then python3 "$SRC/preset.py" "$CONFIG/cameras.json"; else printf '{}\n' > "$CONFIG/cameras.json"; fi
# Guard lives in root-managed project directory.
install -d -m 700 "$DEST/nvr_features"
install -m 600 "$SRC"/nvr_features/*.py "$DEST/nvr_features/"
install -m 700 "$SRC/cleanup.py" "$DEST/cleanup.py"
install -m 700 "$SRC/cleanup.py" "$BASE/cleanup.py"
install -m 755 "$SRC/status.sh" "$BASE/status.sh"
# Guard reads only this root-controlled settings file, not executable user data.
python3 - "$REC" "$MOUNT" "$HARD" "$CONFIG" <<'PY'
import json,sys,os
p=sys.argv[4]+'/storage.json'; fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
with os.fdopen(fd,'w') as f: json.dump(dict(recordings=sys.argv[1],mount=sys.argv[2],hardGiB=float(sys.argv[3])),f)
PY
cat > /etc/cron.d/camera-backup <<EOF
* * * * * root /usr/bin/flock -n /run/camera-backup.lock /usr/bin/python3 $DEST/cleanup.py --config $CONFIG/storage.json 2>&1 | /usr/bin/logger -t camera-backup
EOF
chmod 644 /etc/cron.d/camera-backup
systemctl enable --now cron
unset RECORDINGS_DIR RECORDINGS_LIMIT_GIB
cd "$BASE"; docker compose config --quiet; docker compose pull; docker run --rm --network none -v "$BASE/mediamtx.yml:/mediamtx.yml:ro" bluenviron/mediamtx:1.21.4 --validate-conf=/mediamtx.yml
docker compose up -d
cd "$WEB"; docker compose -p camera-webui config --quiet; docker compose -p camera-webui pull; docker compose -p camera-webui run --rm --no-deps webui nginx -t; docker compose -p camera-webui up -d
for i in {1..15}; do curl -fsS --max-time 2 http://127.0.0.1:9997/v3/config/paths/list >/dev/null && break; sleep 1; done
flock -u 9; exec 9>&-
bash "$SRC/install.sh" --project-dir "$BASE"
printf '\nOptional WebRTC setup (stage an override before applying it):\n'
printf '  ip -br -4 addr show up\n  python3 %q --project-dir %q --lan-ip <LAN-or-VPN-IPv4>\n' "$SRC/standalone-webrtc.py" "$BASE"
printf '  Repeat --lan-ip for additional LAN/VPN interfaces. See docs/SMART-LIVE.md in the installer bundle.\n'
