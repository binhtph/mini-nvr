#!/usr/bin/env bash
set -Eeuo pipefail
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
BASE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P); [[ -f "$BASE/.fresh-nvr" ]] || { echo 'Run installed backend/rollback.sh'; exit 1; }; WEB=$BASE/webui; DEST=$BASE/backend; CONFIG=$BASE/config
[[ ${NVR_INTERNAL_ROLLBACK:-0} == 1 ]] || { exec 9>/run/mini-nvr-maintenance.lock; flock -n 9 || { echo "Another NVR maintenance operation is running"; exit 1; }; }
BACKUP=$(realpath -e "${1:-$BASE/backups/latest}")
[[ "$BACKUP" == "$BASE/backups/"* && -f "$BACKUP/paths" ]] || { echo 'Invalid backup'; exit 1; }
mapfile -t paths < "$BACKUP/paths"
for i in "${!paths[@]}"; do
  f=${paths[$i]}
  case "$f" in
    "$BASE/README.md"|"$BASE/TEST-RESULTS.md"|"$BASE/backup-project.sh"|"$BASE/resume-install.sh"|"$BASE/uninstall.sh"|"$BASE/VERSION"|"$BASE/system"|"$WEB/nginx.conf"|"$WEB/html/index.html"|"$WEB/html/nvr.css"|"$WEB/html/nvr.js"|"$WEB/html/fonts"|"$DEST/server.py"|"$DEST/cleanup.py"|"$DEST/nvr_features"|"$CONFIG"|"$BASE/status.sh"|"$BASE/cleanup.py"|/etc/cron.d/camera-backup|/etc/systemd/system/mini-nvr.service|/etc/tmpfiles.d/mini-nvr.conf) ;;
    *) echo 'Unexpected backup path'; exit 1;;
  esac
done
# Validate the complete manifest before changing services.
systemctl stop mini-nvr.service 2>/dev/null || true
systemctl disable mini-nvr.service 2>/dev/null || true
for i in "${!paths[@]}"; do
  f=${paths[$i]}
  if [[ "$f" == "$CONFIG" || "$f" == "$BASE/system" || "$f" == "$DEST/nvr_features" || "$f" == "$WEB/html/fonts" ]]; then
    # Preserve the post-upgrade configuration, never touch recordings.
    if [[ -d "$f" ]]; then mv "$f" "$(mktemp -d "$BASE/backups/rollback-config-XXXXXX")/$(basename "$f")"; fi
    if [[ -d "$BACKUP/$i" ]]; then cp -a -- "$BACKUP/$i" "$f"; fi
  elif [[ -f "$BACKUP/$i" ]]; then cp -a -- "$BACKUP/$i" "$f"; else rm -f -- "$f"; fi
done
systemctl daemon-reload
if [[ -f "$BACKUP/mediamtx.after" ]]; then
  mapfile -t storage < <(python3 - "$CONFIG/storage.json" <<'PY'
import json,sys
from pathlib import Path
cfg=json.loads(Path(sys.argv[1]).read_text())
print(cfg["recordings"])
print(cfg["mount"])
PY
  )
  unset RECORDINGS_DIR RECORDINGS_LIMIT_GIB
  python3 "$DEST/mediamtx-upgrade.py" rollback "$BASE" "$BACKUP" "${storage[0]}" "${storage[1]}"
fi
if [[ -f "$BACKUP/was-enabled" ]]; then systemctl enable mini-nvr.service; fi
if [[ -f "$BACKUP/was-active" ]]; then systemctl start mini-nvr.service; fi
cd "$WEB"
docker compose -p camera-webui run --rm --no-deps webui nginx -t
docker compose -p camera-webui up -d --force-recreate webui
echo 'Previous UI/backend restored. Recording files untouched. Live API changes and deleted recordings are not reversed.'
