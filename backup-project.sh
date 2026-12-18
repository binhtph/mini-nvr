#!/usr/bin/env bash
# Encrypted configuration/code snapshot; recordings excluded. Backend pause for consistency.
set -Eeuo pipefail
umask 077
BASE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ -f "$BASE/.fresh-nvr" && $EUID == 0 ]] || { echo 'Run installed backup-project.sh as root'; exit 1; }
[[ $# == 1 || $# == 3 && $2 == --recipient ]] || { echo 'Usage: backup-project.sh /absolute/path/backup.tar.gz.age [--recipient age1...]'; exit 1; }
command -v age >/dev/null || { echo 'Install age first'; exit 1; }
OUT=$1; [[ $OUT == /* && ! -e $OUT && -d $(dirname "$OUT") ]] || { echo 'Output must be a new file in an existing directory'; exit 1; }; OUT=$(realpath -m "$OUT")
REC=$(python3 - "$BASE/config/storage.json" <<'PY'
import json,sys
print(json.load(open(sys.argv[1]))['recordings'])
PY
)
[[ $OUT != "$BASE"/webui/* && $OUT != "$REC" && $OUT != "$REC"/* && $OUT != "$BASE"/config/* && $OUT != "$BASE"/backend/* ]] || { echo 'Do not store backup under recording, configuration or web roots'; exit 1; }
exec 9>/run/mini-nvr-maintenance.lock; flock -n 9 || { echo 'Another NVR maintenance operation is running'; exit 1; }
TMP=$(mktemp "$(dirname "$OUT")/.mini-nvr-backup-XXXXXX"); STAGE=$(mktemp -d "$BASE/backups/snapshot-XXXXXX"); ACTIVE=0
cleanup(){ rc=$?; if [[ $ACTIVE == 1 ]]; then systemctl start mini-nvr.service || echo 'WARNING: restart mini-nvr manually' >&2; fi; rm -f "$TMP"; rm -rf -- "$STAGE"; return "$rc"; }
trap cleanup EXIT
if systemctl is-active --quiet mini-nvr.service; then ACTIVE=1; systemctl stop mini-nvr.service; fi
cd "$BASE"
files=(.env .fresh-nvr .storage-mount docker-compose.yml mediamtx.yml cleanup.py status.sh config backend system webui/docker-compose.yml webui/nginx.conf webui/.htpasswd webui/html/index.html webui/html/nvr.css webui/html/nvr.js README.md VERSION backup-project.sh resume-install.sh uninstall.sh)
[[ ! -f docker-compose.override.yml ]] || files+=(docker-compose.override.yml)
[[ ! -d webui/html/fonts ]] || files+=(webui/html/fonts)
for f in "${files[@]}"; do [[ -e "$f" ]] || { echo "Missing runtime file: $f"; exit 1; }; cp -a --parents -- "$f" "$STAGE"; done
if [[ $ACTIVE == 1 ]]; then systemctl start mini-nvr.service; ACTIVE=0; fi
flock -u 9; exec 9>&-
cd "$STAGE"
if [[ $# == 3 ]]; then tar --exclude='__pycache__' -czf - "${files[@]}" | age -r "$3" > "$TMP"; else tar --exclude='__pycache__' -czf - "${files[@]}" | age -p > "$TMP"; fi
ln "$TMP" "$OUT"
echo "Encrypted project backup: $OUT (recordings excluded; backend restarted if active)"
