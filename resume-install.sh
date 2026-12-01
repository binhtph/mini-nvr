#!/usr/bin/env bash
# Recover an installation with complete generated files but missing/stopped containers.
set -Eeuo pipefail
umask 077
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
# Run from source checkout, not runtime: installer needs release files.
[[ -f "$SRC/install.sh" && -f "$SRC/project-path.sh" ]] || { echo 'Run resume-install.sh from the extracted release directory'; exit 1; }
source "$SRC/project-path.sh"; select_project upgrade "$@"
exec 9>/run/mini-nvr-maintenance.lock; flock -n 9 || exit 1
for f in .fresh-nvr .env .storage-mount docker-compose.yml mediamtx.yml config/storage.json config/cameras.json cleanup.py webui/docker-compose.yml webui/nginx.conf webui/.htpasswd webui/html/index.html; do
  [[ -f "$BASE/$f" ]] || { echo "Partial install too early: missing $f. Preserve files and recover manually; do not fresh overwrite."; exit 1; }
done
REC=$(python3 - "$BASE/.env" <<'PY'
import sys
from pathlib import Path
for line in Path(sys.argv[1]).read_text().splitlines():
 if line.startswith('RECORDINGS_DIR='): print(line.split('=',1)[1].strip('"\''));break
PY
)
[[ -d "$REC" && "$REC" == "$(realpath -e "$REC")" && "$(findmnt -n -o TARGET -T "$REC")" == "$(cat "$BASE/.storage-mount")" ]] || { echo 'Storage unavailable'; exit 1; }
for spec in "mediamtx|$BASE/mediamtx.yml => /mediamtx.yml" "camera-webui|$BASE/webui/.htpasswd => /etc/nginx/.htpasswd"; do
  c=${spec%%|*}; expected=${spec#*|}
  if docker inspect "$c" >/dev/null 2>&1; then
    docker inspect "$c" --format '{{range .Mounts}}{{println .Source "=>" .Destination}}{{end}}' | grep -Fxq "$expected" || { echo "Container $c belongs to a different project"; exit 1; }
  fi
done
if [[ -f /etc/cron.d/camera-backup ]]; then grep -Fq "$BASE/" /etc/cron.d/camera-backup || { echo 'Foreign cron; abort'; exit 1; }; fi
if [[ -f /etc/systemd/system/mini-nvr.service ]]; then grep -Fq "$BASE/" /etc/systemd/system/mini-nvr.service || { echo 'Foreign service; abort'; exit 1; }; fi
read -rp 'Type RESUME to start/recreate only missing or stopped NVR components: ' ack; [[ $ack == RESUME ]] || exit 1
[[ -f /etc/cron.d/camera-backup ]] || { printf '* * * * * root /usr/bin/flock -n /run/camera-backup.lock /usr/bin/python3 %s/cleanup.py --config %s/config/storage.json 2>&1 | /usr/bin/logger -t camera-backup\n' "$BASE" "$BASE" > /etc/cron.d/camera-backup; chmod 644 /etc/cron.d/camera-backup; }
systemctl enable --now cron
unset RECORDINGS_DIR RECORDINGS_LIMIT_GIB
cd "$BASE"; docker compose config --quiet; docker compose up -d --no-recreate
cd "$BASE/webui"; docker compose -p camera-webui config --quiet; docker compose -p camera-webui up -d --no-recreate
for i in {1..20}; do curl -fsS --max-time 2 http://127.0.0.1:9997/v3/config/paths/list >/dev/null && break; sleep 1; done
flock -u 9; exec 9>&-
bash "$SRC/install.sh" --project-dir "$BASE"
