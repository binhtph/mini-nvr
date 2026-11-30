#!/usr/bin/env bash
# Optional full project snapshot (configuration/code, never recordings); age installed separately.
set -Eeuo pipefail
umask 077
BASE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ -f "$BASE/.fresh-nvr" ]] || { echo 'Run installed backup-project.sh'; exit 1; }
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
[[ $# == 1 || $# == 3 && $2 == --recipient ]] || { echo 'Usage: backup-project.sh /absolute/path/backup.tar.gz.age [--recipient age1...]'; exit 1; }
command -v age >/dev/null || { echo 'Install age first'; exit 1; }
OUT=$1
[[ $OUT == /* && ! -e $OUT && -d $(dirname "$OUT") ]] || { echo 'Output must be a new file in an existing directory'; exit 1; }
OUT=$(realpath -m "$OUT")
[[ $OUT != "$BASE"/webui/html/* && $OUT != "$BASE"/recordings/* ]] || { echo 'Do not store backups under video or web root'; exit 1; }
TMP=$(mktemp "$(dirname "$OUT")/.mini-nvr-backup-XXXXXX")
trap 'rm -f "$TMP"' EXIT
cd "$BASE"
files=(.env .fresh-nvr .storage-mount docker-compose.yml mediamtx.yml cleanup.py status.sh config backend system webui/docker-compose.yml webui/nginx.conf webui/.htpasswd webui/html/index.html webui/html/nvr.css webui/html/nvr.js README.md)
# Not a transactional snapshot while backend is running; optional stop of backend before running.
if [[ $# == 3 ]]; then
  tar --exclude='__pycache__' -czf - "${files[@]}" | age -r "$3" > "$TMP"
else
  tar --exclude='__pycache__' -czf - "${files[@]}" | age -p > "$TMP"
fi
ln "$TMP" "$OUT"
echo "Encrypted project backup: $OUT"
