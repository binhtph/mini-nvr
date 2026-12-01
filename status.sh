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
 e=s.get("events",{}).get("cameras",{}).get(c["name"],{}); h=e.get("health",{}); active=[]; waiting=[]; unknown=[]
 for k,x in zip(("SD","HD"),c["streams"]):
  if x.get("state")=="UNAVAILABLE": continue
  if x.get("record") is None: unknown.append(k)
  elif x["record"]:
   (active if x.get("online") and x.get("recent") and s["storageOK"] else waiting).append(k)
 rec=" ".join((["REC "+"+".join(active)] if active else [])+(["WAIT "+"+".join(waiting)] if waiting else [])+(["UNKNOWN "+"+".join(unknown)] if unknown else [])) or "REC OFF"
 event=(h.get("state","UNKNOWN")+ (" FALLBACK SD" if e.get("fallback",True) else "")+" "+e.get("phase","IDLE")) if c.get("managed") in ("EVENT_SD","EVENT_HD","SD_EVENT_HD") else "OFF"
 print(c["name"],c["label"],"Mode:",c.get("managed") or "YAML",rec,"Event:",event," | ".join(x["state"]+" / "+str(x["record"]) for x in c["streams"]))
print("Forecast:",s.get("forecast",{})); print("Events:",s.get("events",{}))'
printf '\n===== RECENT WARNINGS =====\n'; docker logs --since 5m mediamtx 2>&1 | grep -E ' WAR | ERR ' | sed -E 's#(rtsps?://)[^@[:space:]]+@#\1***@#g' | tail -20 || true
