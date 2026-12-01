#!/bin/bash
set -o pipefail
BASE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ ! -f "$BASE/VERSION" ]] || printf 'Mini NVR %s\n' "$(cat "$BASE/VERSION")"
printf '\n===== CONTAINERS =====\n'; docker ps -a --filter name=mediamtx --filter name=camera-webui
printf '\n===== BACKEND =====\n'; systemctl is-active mini-nvr cron
printf '\n===== CAMERAS / STORAGE =====\n'
curl -fsS --max-time 10 http://127.0.0.1:8091/nvr/status | python3 -c '
import json,sys
s=json.load(sys.stdin); print("Host:",s["host"],"CPU:",s["cpu"],"RAM MiB:",round(s["ram"]["used"]/2**20,1)); print("Storage MiB:",round(s["totalBytes"]/2**20,1),"quota GiB:",s["settings"]["totalGiB"],"mount OK:",s["storageOK"])
for c in s["cameras"]:
 print(c["name"],c["label"],c["mode"]," | ".join(x["state"]+" / "+str(x["record"]) for x in c["streams"]))
print("Forecast:",s.get("forecast",{})); print("Events:",s.get("events",{}))'
printf '\n===== RECENT WARNINGS =====\n'; docker logs --since 5m mediamtx 2>&1 | grep -E ' WAR | ERR ' | sed -E 's#(rtsps?://)[^@[:space:]]+@#\1***@#g' | tail -20 || true
