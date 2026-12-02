#!/usr/bin/env bash
# v2.8 UI-only deploy and rollback. No backend, recording, docker or service restart.
set -Eeuo pipefail
umask 077
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ $EUID == 0 ]] || { echo 'Run as root' >&2; exit 1; }
usage(){ echo 'Usage: bash upgrade-ui.sh --project-dir /home/binh/mini-nvr [--rollback /absolute/path/to/ui-backup]'; }
rollback=''; args=()
while (( $# )); do
 case "$1" in
  --project-dir) [[ $# -ge 2 ]] || { usage; exit 1; }; args=("$1" "$2"); shift 2;;
  --rollback) [[ $# -ge 2 ]] || { usage; exit 1; }; rollback=$2; shift 2;;
  --help|-h) usage; exit 0;;
  *) usage; exit 1;;
 esac
done
[[ ${#args[@]} == 2 ]] || { usage; exit 1; }
source "$SRC/project-path.sh"
select_project upgrade "${args[@]}"
WEB="$BASE/webui/html"
for cmd in docker sha256sum stat flock curl python3; do command -v "$cmd" >/dev/null || { echo "Missing $cmd"; exit 1; }; done
exec 9>/run/mini-nvr-maintenance.lock; flock -n 9 || { echo 'Another maintenance operation is running'; exit 1; }
[[ -d "$WEB" && -f "$BASE/.fresh-nvr" && "$(realpath -e "$WEB")" == "$WEB" && -f "$BASE/VERSION" ]] || { echo 'Not a supported Mini NVR project'; exit 1; }
expected='40b5e7202d234353c8043b712b919722f623a1bce4758fc2c87dc58df19d833f'
actual=$(sha256sum "$BASE/backend/server.py" | cut -d' ' -f1)
[[ "$actual" == "$expected" ]] || { echo 'Backend differs from v2.7.3.1 baseline; refusing UI-only deploy.'; exit 1; }
version=$(cat "$BASE/VERSION")
[[ "$version" == 2.7.3.1 || "$version" == 2.8 ]] || { echo "Unsupported runtime version: $version"; exit 1; }
# Directory bind must be live; individual file binds would not observe atomic renames.
mounts=$(docker inspect camera-webui --format '{{range .Mounts}}{{println .Source "=>" .Destination}}{{end}}')
grep -Fxq "$WEB => /usr/share/nginx/html" <<< "$mounts" || { echo 'Web root mount differs from expected directory bind'; exit 1; }
pid=$(docker inspect -f '{{.State.Pid}}' camera-webui)
[[ "$pid" =~ ^[1-9][0-9]*$ && "$(stat -Lc '%d:%i' "$WEB")" == "$(stat -Lc '%d:%i' "/proc/$pid/root/usr/share/nginx/html")" ]] || { echo 'Web root mount stale or container not running'; exit 1; }
check(){
 curl -fsS --max-time 5 http://127.0.0.1:8091/nvr/health | python3 -c 'import json,sys; x=json.load(sys.stdin);assert x.get("ok") is True and x.get("storageOK") is True' || return 1
 [[ "$(curl -sS --max-time 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8088/)" == 401 ]]
}
check || { echo 'Health/basic auth pre-check failed'; exit 1; }
files=(index.html nvr.css nvr.js)
for f in "${files[@]}"; do [[ -f "$WEB/$f" && ! -L "$WEB/$f" ]] || { echo "Missing/unsafe runtime file $f"; exit 1; }; done
[[ ! -L "$BASE/VERSION" ]] || exit 1
install -d -m 700 "$BASE/backups/ui"
[[ "$(realpath -e "$BASE/backups/ui")" == "$BASE/backups/ui" ]] || { echo 'Unsafe backup directory'; exit 1; }
backup=$(mktemp -d "$BASE/backups/ui/$(date +%Y%m%d-%H%M%S)-XXXXXX")
for f in "${files[@]}"; do cp -a -- "$WEB/$f" "$backup/$f"; done
cp -a -- "$BASE/VERSION" "$backup/VERSION"
(cd "$backup"; sha256sum index.html nvr.css nvr.js VERSION > SHA256SUMS)
if [[ -n "$rollback" ]]; then
 [[ "$rollback" == "$BASE/backups/ui/"* && "$(realpath -e "$rollback")" == "$rollback" && -f "$rollback/SHA256SUMS" ]] || { echo 'Invalid UI backup path'; exit 1; }
 (cd "$rollback"; sha256sum -c SHA256SUMS)
 source_dir=$rollback; next=$(cat "$rollback/VERSION")
 [[ "$next" == 2.7.3.1 || "$next" == 2.8 ]] || exit 1
else
 source_dir="$SRC/web"; next=2.8
 (cd "$SRC"; sha256sum -c UI-SHA256SUMS)
fi
# Hidden temporary file (Nginx denies arbitrary paths), then atomic rename into existing directory bind.
write_file(){ local from=$1 to=$2 temp; temp=$(mktemp "$(dirname "$to")/.ui-deploy-XXXXXX"); install -m 644 "$from" "$temp"; mv -fT -- "$temp" "$to"; }
restore(){ local rc=$?; trap - ERR; set +e; echo "Deployment failed; restoring $backup" >&2; for f in nvr.css nvr.js index.html; do write_file "$backup/$f" "$WEB/$f" || echo "Manual restore required: $f" >&2; done; write_file "$backup/VERSION" "$BASE/VERSION"; exit "$rc"; }
trap restore ERR
for f in nvr.css nvr.js index.html; do write_file "$source_dir/$f" "$WEB/$f"; done
printf '%s\n' "$next" > "$backup/.next-version"
write_file "$backup/.next-version" "$BASE/VERSION"
# Confirm running Nginx sees the same files; no container restart.
for f in "${files[@]}"; do [[ "$(sha256sum "$WEB/$f" | cut -d' ' -f1)" == "$(sha256sum "/proc/$pid/root/usr/share/nginx/html/$f" | cut -d' ' -f1)" ]]; done
check
[[ "$(sha256sum "$BASE/backend/server.py" | cut -d' ' -f1)" == "$expected" ]]
trap - ERR
printf 'UI version: %s (engine 2.7.3.1 unchanged)\nBackup: %s\n' "$next" "$backup"
printf 'Rollback: bash %q --project-dir %q --rollback %q\n' "$SRC/upgrade-ui.sh" "$BASE" "$backup"
echo 'No service restarted. Reload browser (Ctrl+F5). Existing status.sh was not changed.'
