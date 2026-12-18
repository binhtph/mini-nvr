#!/usr/bin/env bash
# Standalone configuration-only migration for an installed dynamic Mini NVR v2.3+.
# Does not format devices, modify program source, or remove old videos.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
[[ $# == 3 || $# == 4 ]] || { echo 'Usage: bash move-nvr-storage.sh PROJECT NEW_RECORDINGS HARD_GIB [RETENTION, e.g. 48h]'; exit 1; }
BASE=$1; REC=$2; HARD=$3; RET=${4:-}
for cmd in docker python3 systemctl rsync findmnt mountpoint flock realpath curl; do command -v "$cmd" >/dev/null; done
for p in "$BASE" "$REC"; do [[ $p =~ ^/[a-zA-Z0-9_./-]+$ && $p != / && $p == "$(realpath -e "$p")" && -d $p ]] || { echo "Invalid directory: $p"; exit 1; }; done
[[ -f "$BASE/.fresh-nvr" && -f "$BASE/docker-compose.yml" ]] || { echo 'Expected installed dynamic-registry project'; exit 1; }
[[ "$REC" != "$BASE" && "$REC" != "$BASE/"* && "$BASE" != "$REC/"* ]] || { echo 'External storage must not overlap project'; exit 1; }
MOUNT=$(findmnt -n -o TARGET -T "$REC")
[[ "$MOUNT" != / && "$MOUNT" =~ ^/[a-zA-Z0-9_./-]+$ ]] && mountpoint -q "$MOUNT" || { echo 'External storage not mounted'; exit 1; }
[[ -z "$(find "$REC" -mindepth 1 -maxdepth 1 -print -quit)" ]] || { echo 'Target must be empty; no overwrite or merge'; exit 1; }
CONFIG=$BASE/config; UNIT=/etc/systemd/system/mini-nvr.service
for f in .env .storage-mount mediamtx.yml config/mini-nvr.json config/storage.json config/settings.json system/mini-nvr.service; do [[ -f "$BASE/$f" && ! -L "$BASE/$f" ]] || { echo "Missing or unsafe $f"; exit 1; }; done
[[ -f "$UNIT" && ! -L "$UNIT" ]] || { echo 'Expected regular Mini NVR unit'; exit 1; }
OLD=$(python3 - "$BASE" "$REC" "$HARD" "$RET" "$MOUNT" <<'PY'
import sys,json,os,re,math,shutil
from pathlib import Path
b,r,q,ret,m=sys.argv[1:]; b=Path(b); q=float(q); G=1024**3
assert math.isfinite(q) and .05<=q<=100000,'Invalid quota'
assert not ret or re.fullmatch(r'[1-9][0-9]*[hms]',ret),'Invalid retention'
assert os.stat(r).st_dev==os.stat(m).st_dev and os.stat(r).st_dev!=os.stat('/').st_dev,'Target must be on a separate mounted filesystem'
assert shutil.disk_usage('/').free>=3*G and shutil.disk_usage(r).free>=q*G+2*G,'Insufficient root or target free space'
values={}
for line in (b/'.env').read_text().splitlines():
    if '=' in line and not line.lstrip().startswith('#'):
        k,v=line.split('=',1); values[k.strip()]=v.strip().strip('\"\'')
old=values['RECORDINGS_DIR']; assert re.fullmatch(r'/[a-zA-Z0-9_./-]+',old) and Path(old).resolve()==Path(old) and Path(old).is_dir(),'Invalid old storage'
assert old!=r and not Path(old) in Path(r).parents and not Path(r) in Path(old).parents,'Storage overlap'
for f in ('mini-nvr.json','storage.json'):
    d=json.loads((b/'config'/f).read_text()); assert d['recordings']==old,'Current config mismatch'; mount=Path(d['mount']); assert mount.is_mount() and Path(old).stat().st_dev==mount.stat().st_dev,'Old storage not mounted'
unit=Path('/etc/systemd/system/mini-nvr.service').read_text()
interpreters = [Path('/usr/bin/python3'), *b.glob('archive-python-*/bin/python3')]
assert any(f'ExecStart={exe} {b}/backend/server.py --config {b}/config/mini-nvr.json' in unit.splitlines()
           for exe in interpreters if exe.is_file()), 'Wrong backend unit'
assert f'RequiresMountsFor={old}' in unit.splitlines(), 'Unexpected mount'
assert any(line.startswith(f'ReadWritePaths={old} {b}/config ') and '/run/camera-backup.lock' in line.split()
           for line in unit.splitlines()), 'Unexpected systemd storage directives'
print(old)
PY
)
actual=$(docker inspect mediamtx --format '{{range .Mounts}}{{println .Source "=>" .Destination}}{{end}}')
grep -Fxq "$OLD => /recordings" <<< "$actual" && grep -Fxq "$BASE/mediamtx.yml => /mediamtx.yml" <<< "$actual" || { echo 'MediaMTX bind mount mismatch'; exit 1; }
grep -Fq "$BASE/backend/cleanup.py --config $BASE/config/storage.json" /etc/cron.d/camera-backup || { echo 'Wrong storage guard cron'; exit 1; }
[[ "$(systemctl is-active mini-nvr)" == active ]] || { echo 'Backend must be healthy before moving storage'; exit 1; }
curl -fsS --max-time 5 http://127.0.0.1:8091/nvr/health | grep -q '"storageOK": true'
unset RECORDINGS_DIR RECORDINGS_LIMIT_GIB
cd "$BASE"
echo "Move $OLD -> $REC ; cap/quota $HARD GiB ; retention ${RET:-unchanged}"
echo 'Recording will pause. Existing videos will be copied, not deleted. Backups contain secrets.'
read -rp 'Type MOVE STORAGE to confirm: ' yes; [[ $yes == 'MOVE STORAGE' ]] || exit 1
exec 8>/run/mini-nvr-maintenance.lock
flock -n 8 || { echo "Another NVR maintenance operation is running"; exit 1; }
exec 9>/run/camera-backup.lock
flock -w 30 9 || { echo 'Cleanup busy'; exit 1; }
BACKUP=$(mktemp -d "$BASE/backups/storage-move-XXXXXX"); chmod 700 "$BACKUP"
files=(.env .storage-mount mediamtx.yml config/mini-nvr.json config/storage.json config/settings.json system/mini-nvr.service)
[[ ! -f "$CONFIG/local-recording-age.json" ]] || files+=(config/local-recording-age.json)
for f in "${files[@]}"; do mkdir -p "$BACKUP/$(dirname "$f")"; cp -a -- "$BASE/$f" "$BACKUP/$f"; done
cp -a "$UNIT" "$BACKUP/installed.service"
rollback(){
    rc=$?; trap - ERR; set +e
    echo "Migration failed (rc=$rc); restoring old config from $BACKUP" >&2
    systemctl stop mini-nvr; docker compose stop mediamtx
    for f in "${files[@]}"; do cp -a -- "$BACKUP/$f" "$BASE/$f"; done
    cp -a "$BACKUP/installed.service" "$UNIT"
    systemctl daemon-reload
    docker compose up -d --force-recreate mediamtx && systemctl start mini-nvr || echo 'Rollback incomplete: inspect service and Docker before proceeding' >&2
    echo 'Old recording directory kept; target copy also kept. Do not delete either until verified.' >&2
    exit "$rc"
}
trap rollback ERR
systemctl stop mini-nvr
docker compose stop mediamtx
# Recheck after stopping the writer; keep cron locked.
mountpoint -q "$MOUNT"
python3 - "$OLD" "$HARD" <<'PY'
import sys,subprocess
used=int(subprocess.check_output(['du','-s','-B1',sys.argv[1]],text=True).split()[0]); assert used<=float(sys.argv[2])*1024**3,'Old recordings exceed new quota'
PY
rsync -a --numeric-ids --info=progress2 -- "$OLD/" "$REC/"
mountpoint -q "$MOUNT"
python3 - "$BASE" "$OLD" "$REC" "$MOUNT" "$HARD" "$RET" "$UNIT" <<'PY'
import sys,json,re,os,tempfile,stat,shutil
from pathlib import Path
b,old,r,m,q,ret,unit=sys.argv[1:]; b=Path(b); q=float(q); unit=Path(unit)
assert Path(m).is_mount() and Path(r).stat().st_dev==Path(m).stat().st_dev and Path(r).stat().st_dev!=Path('/').stat().st_dev
assert shutil.disk_usage(r).free>=2*1024**3 and shutil.disk_usage('/').free>=3*1024**3

def save(p,text):
    mode=stat.S_IMODE(p.stat().st_mode)
    with tempfile.NamedTemporaryFile('w',dir=p.parent,delete=False) as f:
        f.write(text); f.flush(); os.fsync(f.fileno()); tmp=f.name
    os.chmod(tmp,mode); os.replace(tmp,p)
p=b/'.env'; s=p.read_text()
for k,v in [('RECORDINGS_DIR',r),('RECORDINGS_LIMIT_GIB',str(q))]:
    s,n=re.subn(r'^\s*'+k+r'\s*=.*$',k+'='+v,s,flags=re.M); assert n==1,k
save(p,s); save(b/'.storage-mount',m+'\n')
for f in ('mini-nvr.json','storage.json','settings.json'):
    p=b/'config'/f; d=json.loads(p.read_text())
    if f=='settings.json':
        d['totalGiB']=q
        # Keep per-camera quota, clamp only if lowering below total.
        d['cameraGiB']={k:min(float(v),q) for k,v in d.get('cameraGiB',{}).items()}
    else: d.update(recordings=r,mount=m,hardGiB=q)
    save(p,json.dumps(d,indent=2)+'\n')
if ret:
    age=b/'config/local-recording-age.json'
    if age.is_file():
        d=json.loads(age.read_text()); d['maxAgeSeconds']=int(ret[:-1])*{'h':3600,'m':60,'s':1}[ret[-1]]
        save(age,json.dumps(d,indent=2)+'\n')
    else:
        p=b/'mediamtx.yml'; s,n=re.subn(r'^(\s*recordDeleteAfter:\s*)\S+\s*$',lambda x:x.group(1)+ret,p.read_text(),flags=re.M); assert n==1,'Expected one retention setting'; save(p,s+'\n' if not s.endswith('\n') else s)
s=unit.read_text(); s=s.replace('RequiresMountsFor='+old+'\n','RequiresMountsFor='+r+'\n').replace('ReadWritePaths='+old+' ','ReadWritePaths='+r+' ')
assert 'RequiresMountsFor='+r+'\n' in s and 'ReadWritePaths='+r+' ' in s
save(unit,s); save(b/'system/mini-nvr.service',s)
PY
systemctl daemon-reload
docker compose config --quiet
docker compose up -d --force-recreate mediamtx
actual=$(docker inspect mediamtx --format '{{range .Mounts}}{{println .Source "=>" .Destination}}{{end}}')
grep -Fxq "$REC => /recordings" <<< "$actual"
for i in {1..30}; do if curl -fsS --max-time 2 http://127.0.0.1:9997/v3/config/paths/list >/dev/null 2>&1; then break; fi; sleep 1; done
curl -fsS --max-time 5 http://127.0.0.1:9997/v3/config/paths/list >/dev/null
systemctl start mini-nvr
for i in {1..30}; do if curl -fsS --max-time 2 http://127.0.0.1:8091/nvr/health 2>/dev/null | grep -q '"storageOK": true'; then break; fi; sleep 1; done
curl -fsS --max-time 5 http://127.0.0.1:8091/nvr/health | grep -q '"storageOK": true'
trap - ERR
flock -u 9
echo "Storage moved. Config backup: $BACKUP. Old recordings preserved: $OLD. Verify cameras and new recordings before removing old files."
