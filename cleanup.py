#!/usr/bin/env python3
"""Independent root safety guard, invoked under the shared cron lock."""
import argparse,json,os,re,shutil,stat,subprocess,sys,time
from pathlib import Path
installed_backend=Path(__file__).resolve().parent/'backend'
if installed_backend.is_dir():
    sys.path.insert(0,str(installed_backend))
from nvr_features.archive_catalog import recording_key
from nvr_features.local_archive import recording_age, removal_policy, required_archives
G=1024**3
parser=argparse.ArgumentParser(); parser.add_argument('--config',default=str((Path(__file__).resolve().parent.parent if Path(__file__).resolve().parent.name=='backend' else Path(__file__).resolve().parent)/'config/storage.json')); args=parser.parse_args()
cfg=json.loads(Path(args.config).read_text()); root=Path(cfg['recordings']); mount=Path(cfg['mount']); hard=float(cfg['hardGiB'])*G

def stop(reason):
    print('SAFETY STOP:',reason,flush=True)
    command=['supervisorctl','-c','/opt/mini-nvr/supervisord.conf','stop','mediamtx'] if container else ['docker','stop','mediamtx']
    subprocess.run(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30,check=False)
    raise SystemExit(1)
container=os.environ.get('MINI_NVR_RUNTIME') in ('docker','homeassistant')
if container:
    from platform_runtime import storage_safe, unlink_record
def valid():
    if container: return storage_safe(cfg)
    return root.is_dir() and root.resolve()==root and (mount==Path('/') or mount.is_mount()) and (root==mount or mount in root.parents) and root.stat().st_dev==mount.stat().st_dev
if not valid(): stop('Storage mount missing')
# Docker restart may precede the external mount. Compare the actual bind namespace,
# not only Docker's configured source string. Fail closed on stale live bind.
try:
    pid=0
    if not container:
        from nvr_features.mediamtx_watchdog import recording_pid
        pid=recording_pid()
        if not valid(): stop('Storage mount changed while waiting for Docker')
        if pid is None:
            print('Storage Guard deferred during Docker startup/shutdown. No cleanup or restart.',flush=True)
            raise SystemExit(1)
    if pid>0:
        a=root.stat(); b=Path(f'/proc/{pid}/root/recordings').stat()
        if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino): stop('MediaMTX recording bind stale; recreate after mount')
except (OSError,ValueError,subprocess.SubprocessError): stop('Cannot verify MediaMTX recording bind')
if mount!=Path('/') and shutil.disk_usage('/').free<3*G: stop('Root disk low; deleting external video would not help')
now=time.time(); used=0; candidates=[]
state=Path(cfg.get('state',Path(args.config).resolve().parent))
try:
    required=required_archives(state)
    standalone_protection=bool(required) and not container
    age=recording_age(state,check_config=standalone_protection)
    if standalone_protection and age is None:
        raise OSError('Standalone archive protection is unprepared')
    with removal_policy(state,required) as eligible:
        for folder in root.iterdir():
            if not re.fullmatch(r'cam\d{2}(?:hd)?',folder.name) or folder.is_symlink() or not folder.is_dir(): continue
            group=[]
            for f in folder.iterdir():
                if not re.fullmatch(r'\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d-\d{1,6}(?:_(?:Z|[+-]\d\d:?\d\d))?\.(mp4|ts)',f.name): continue
                try: s=f.lstat()
                except FileNotFoundError: continue
                if not stat.S_ISREG(s.st_mode): continue
                size=max(s.st_size,s.st_blocks*512); used+=size; group.append((s.st_mtime,f,s,size))
            group.sort(key=lambda r:r[1].name)
            candidates.extend(r for r in group[:-1] if now-r[0]>=180 and eligible(recording_key(folder.name,r[1].name,r[2]),folder.name))
except (OSError,ValueError,KeyError,TypeError):
    stop('Cannot verify local archive protection')
for _,f,old,size in sorted(candidates,key=lambda r:r[0]):
    if not (age and now-old.st_mtime>=age) and used<=hard and shutil.disk_usage('/').free>=3*G and shutil.disk_usage(root).free>=2*G: break
    if not valid(): stop('Storage mount changed')
    try:
        s=f.lstat()
        if (s.st_ino,s.st_dev,s.st_mtime_ns,s.st_size)!=(old.st_ino,old.st_dev,old.st_mtime_ns,old.st_size): continue
        if container:
            if not unlink_record(cfg,f,old): continue
        else: f.unlink()
        used-=size; print('Removed',f.name,flush=True)
    except FileNotFoundError: pass
if not valid() or used>hard or shutil.disk_usage('/').free<3*G or shutil.disk_usage(root).free<2*G: stop('Hard limit/free-space guard; protected files retained')
print('Safety guard OK',flush=True)
if not container and cfg.get("monitorMediaMTX") is True:
    from nvr_features.mediamtx_watchdog import check
    check(root, Path(args.config).resolve().parent.parent, valid)
