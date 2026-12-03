"""Optional per-camera age/size/free-space rules with a common dry-run planner."""
import math
import os
import stat
import time
from pathlib import Path

GIB = 1024**3


def plan(records, rules, event_windows, free, now):
    selected = {}
    protected = set()
    for rule in rules:
        cam, kind = rule['camera'],rule['type']
        if kind not in ('sd','event_hd'):
            raise ValueError('Invalid retention clip type')
        age, capacity, floor = [float(rule.get(k,0)) for k in ('days','gib','freeGiB')]
        if any(not math.isfinite(x) or x<0 for x in (age,capacity,floor)):
            raise ValueError('Invalid retention threshold')
        path=cam+('hd' if kind=='event_hd' else '')
        clips=[r for r in records if r['path']==path and (kind=='sd' or any(
            r['start']<=e['end'] and r['start']+r['duration']>e['start'] for e in event_windows.get(cam,[])))]
        kept=sum(r['allocated'] for r in clips if r['id'] not in selected)
        for r in sorted(clips,key=lambda r:r['start']):
            if r['protected'] or not r['playable']:
                protected.add(r['id'])
                continue
            if r['id'] in selected:
                continue
            reasons=[]
            if age and now-r['mtime']>age*86400:
                reasons.append('age')
            if capacity and kept>capacity*GIB:
                reasons.append('quota')
            if floor and free<floor*GIB:
                reasons.append('free space')
            if reasons:
                selected[r['id']]=reasons
                free+=r['allocated']
                kept-=r['allocated']
    return selected,protected


def run(nvr,rules,apply=False):
    if not isinstance(rules,list) or len(rules)>64 or any(r.get('camera') not in nvr.cams for r in rules):
        raise ValueError('Invalid retention camera rules')
    if not rules:
        return {'selected':0,'protected':0,'removed':0,'items':[]}
    with nvr.cleanup_lock():
        if nvr.mount==Path('/') or not os.path.ismount(nvr.mount):
            raise OSError('Dedicated recording mount required')
        root=os.open(nvr.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            fs=os.fstatvfs(root)
            if fs.f_flag & os.ST_RDONLY or fs.f_bavail==0 or not nvr.storage_ok() or not os.path.samestat(os.fstat(root),nvr.root.stat()):
                raise OSError('Recording mount unavailable, full or read-only')
            rows=nvr.scan(True)
            now=time.time()
            windows={cam:nvr.events.intervals(cam,now-7*86400,now) for cam in
                     {r['camera'] for r in rules if r.get('type')=='event_hd'}}
            chosen,protected=plan(rows,rules,windows,fs.f_bavail*fs.f_frsize,now)
            removed=0
            items=[]
            for row in rows:
                key=row['id']
                if len(items)<300:
                    items.append({'id':key,'path':row['path'],'file':row['file'],
                                  'reason':chosen.get(key,['protected' if key in protected else 'within policy or outside scope']),'action':'delete' if key in chosen else 'keep'})
                if not apply or key not in chosen:
                    continue
                nvr.guard()
                folder=os.open(row['path'],os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY,dir_fd=root)
                try:
                    try:
                        s=os.stat(row['file'],dir_fd=folder,follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    if (stat.S_ISREG(s.st_mode) and s.st_dev==os.fstat(root).st_dev==row['dev']
                            and (s.st_ino,s.st_size,s.st_mtime_ns)==(row['inode'],row['size'],row['mtime_ns'])
                            and now-s.st_mtime>=180):
                        os.unlink(row['file'],dir_fd=folder)
                        removed+=1
                finally:
                    os.close(folder)
            if removed:
                nvr.scan_at=0
            return {'selected':len(chosen),'protected':len(protected),'removed':removed,'items':items}
        finally:
            os.close(root)
