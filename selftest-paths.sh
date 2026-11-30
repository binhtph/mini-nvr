#!/usr/bin/env bash
set -Eeuo pipefail
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
source "$SRC/project-path.sh"
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
select_project fresh --project-dir "$D/mini-nvr"
[[ "$BASE" == "$D/mini-nvr" ]]
select_project fresh --project-dir /opt/mini-nvr
[[ "$BASE" == /opt/mini-nvr ]]
for invalid in / /etc /etc/mini-nvr relative "$D/with space" "$D/../other" "$SRC" "$SRC/installed"; do
  if select_project fresh --project-dir "$invalid" 2>/dev/null; then echo "Unexpected valid path: $invalid"; exit 1; fi
done
mkdir "$D/real"; ln -s "$D/real" "$D/link"
if select_project fresh --project-dir "$D/link" 2>/dev/null; then echo 'Unexpected valid symlink'; exit 1; fi
printf '\n' | (select_project fresh; [[ $BASE == /opt/mini-nvr ]])
# Real ss TCP filter, including listener detection using an ephemeral port.
python3 - "$SRC" <<'PY'
import socket,subprocess,sys
with socket.socket() as s:
    s.bind(('127.0.0.1',0));s.listen();port=s.getsockname()[1]
    out=subprocess.check_output(['bash','-c','source "$1/project-path.sh"; tcp_listeners "$2"','test',sys.argv[1],str(port)],text=True)
    assert str(port) in out, out
PY
ss(){ return 42; }; if tcp_listeners 8554 2>/dev/null; then echo 'Unexpected successful port probe'; exit 1; fi
unset -f ss
printf 'PASS explicit/default path, rejection of unsafe paths, actual TCP listener, failed probe\n'
