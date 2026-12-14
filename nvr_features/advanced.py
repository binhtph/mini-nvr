"""Opt-in notifications, archive jobs and retention. Runs outside recording threads."""
from bisect import bisect_left
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .archive import LimitedReader, copy_digest, destination
from .archive_catalog import SECRET_FIELDS, matches, migrate, storage_identity, store_copy, visible_copy
from .archive_manager import ArchiveBusy, ArchiveManager, MAX_QUEUE, MODES
from .retention import bind_volume, run as retention

MASK = '••••'
PRIVATE_FIELDS = {'token','url'} | SECRET_FIELDS
EVENT_TYPES = {'offline','recovery','event','storage_ok','storage_error','storage_near_full','backup_error'}
ARCHIVE_KINDS = ('archive','archive-check','archive-delete')


class DestinationRemoved(ValueError):
    pass


class ArchiveRetryDeferred(Exception):
    pass


class ArchiveDeleteSkipped(Exception):
    pass


def public_config(config):
    result=json.loads(json.dumps(config))
    for group in ('notifications','archives'):
        for target in result.get(group,{}).values():
            for key in PRIVATE_FIELDS.intersection(target):
                if target[key]:
                    target[key]=MASK
    return result


def revised_config(data, old, cameras):
    if not isinstance(data,dict) or set(data)-{'notifications','archives','retention','autoRetention'}:
        raise ValueError('Invalid operation settings')
    result=json.loads(json.dumps(data))
    if type(result.get('autoRetention',False)) is not bool:
        raise ValueError('Invalid automatic retention flag')
    for group,kinds in [('notifications',{'ntfy','webhook'}),('archives',{'nas','s3'})]:
        targets=result.get(group,{})
        if not isinstance(targets,dict) or len(targets)>16:
            raise ValueError('Invalid destinations')
        for name,target in targets.items():
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}',name) or not isinstance(target,dict):
                raise ValueError('Invalid destination')
            if group=='archives' and target.keys() & {'required','managed','credentialRef'}:
                raise ValueError('Use the managed destination editor for required backup')
            kind=target.get('kind')
            if not isinstance(kind,str) or kind not in kinds or type(target.get('enabled',False)) is not bool:
                raise ValueError('Invalid destination kind')
            cams=target.get('cameras',[])
            if not isinstance(cams,list) or any(not isinstance(c,str) or c not in cameras for c in cams):
                raise ValueError('Invalid camera selection')
            previous=old.get(group,{}).get(name,{})
            address_changed=any(target.get(k) not in (previous.get(k),MASK) for k in ('endpoint','url','kind'))
            for field in PRIVATE_FIELDS.intersection(target):
                if not isinstance(target[field],str):
                    raise ValueError('Invalid destination credential or URL')
                if field == 'secretKey' and target[field] == '' and previous.get(field):
                    target[field] = MASK
                if target[field]!=MASK: continue
                if field not in previous or (field!='url' and address_changed):
                    raise ValueError('Enter credentials for the new destination')
                target[field]=previous[field]
            if kind=='nas':
                if not isinstance(target.get('mount'),str) or not Path(target['mount']).is_absolute() or not isinstance(target.get('source'),str) or not target['source']:
                    raise ValueError('Invalid NAS source or mount')
            else:
                address=target.get('endpoint' if kind=='s3' else 'url')
                if not isinstance(address,str):
                    raise ValueError('Invalid destination URL')
                u=urlsplit(address)
                if not u.hostname or u.username or u.password or u.fragment or u.scheme not in ('http','https'):
                    raise ValueError('Invalid destination URL')
                if (kind=='s3' or target.get('token')) and u.scheme!='https':
                    raise ValueError('TLS required for credentials')
            if kind=='s3' and target.get('enabled') and not all(isinstance(target.get(k),str) and target[k] for k in ('region','bucket','accessKey','secretKey')):
                raise ValueError('Incomplete S3 destination')
            if group=='notifications':
                types=target.get('types',[])
                if not isinstance(types,list) or any(not isinstance(t,str) or t not in EVENT_TYPES for t in types) or type(target.get('cooldown',60)) is not int:
                    raise ValueError('Invalid notification rules')
    rules=result.get('retention',[])
    if not isinstance(rules,list) or len(rules)>64:
        raise ValueError('Invalid retention rules')
    for rule in rules:
        if not isinstance(rule,dict) or not isinstance(rule.get('camera'),str) or rule['camera'] not in cameras or rule.get('type') not in ('sd','event_hd'):
            raise ValueError('Invalid retention target')
        for key in ('days','gib','freeGiB'):
            value=rule.get(key,0)
            if type(value) not in (int,float) or not math.isfinite(value) or value<0:
                raise ValueError('Invalid retention threshold')
    return result


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def notify(target, event):
    url=target['url']
    u=urlsplit(url)
    if u.scheme not in ('https','http') or not u.hostname or u.username or u.password or u.fragment:
        raise ValueError('Invalid notification endpoint')
    headers={'Content-Type':'application/json'}
    body=json.dumps(event).encode()
    if target['kind']=='ntfy':
        headers['Content-Type']='text/plain'
        body=('Mini NVR '+event['type']+' '+event['camera']).strip().encode()
    elif target['kind']!='webhook':
        raise ValueError('Unknown notification destination')
    if target.get('token'):
        if u.scheme!='https':
            raise ValueError('Token delivery requires HTTPS')
        headers['Authorization']='Bearer '+target['token']
    req=Request(url,data=body,headers=headers,method='POST')
    with build_opener(NoRedirect()).open(req,timeout=8) as response:
        if not 200<=response.status<300:
            raise OSError('Notification rejected')


def fingerprint(cfg):
    # Rotating a secret can resume jobs. Changing a destination requires a new queue key.
    public={k:v for k,v in cfg.items() if k not in ('token','accessKey','secretKey','since','enabled')}
    return hashlib.sha256(json.dumps(public,sort_keys=True).encode()).hexdigest()


class Advanced:
    def __init__(self,nvr,media_api,save=None):
        self.nvr,self.media_api=nvr,media_api
        self.save=save
        self.path=nvr.state/'advanced.json'
        self.db_path=nvr.state/'operations.sqlite3'
        self.last_retention=0
        self.last_history_cleanup=0
        self.last_error=None
        self.schema_lock=threading.Lock()
        self.schema_ready=False
        self.upload_progress={}
        self.archive_daily_sample=None
        self.archive=ArchiveManager(self)

    def config(self):
        if not self.path.exists():
            return {}
        mode=self.path.stat().st_mode
        if mode & 0o077:
            raise ValueError('Set advanced.json permissions to 0600')
        return json.loads(self.path.read_text())

    @contextlib.contextmanager
    def db(self):
        fd=os.open(self.db_path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            if os.fstat(fd).st_mode & 0o077:
                os.fchmod(fd,0o600)
        finally:
            os.close(fd)
        conn=sqlite3.connect(self.db_path,timeout=15)
        conn.row_factory=sqlite3.Row
        conn.execute('PRAGMA busy_timeout=15000')
        try:
            with conn:
                with self.schema_lock:
                    if not self.schema_ready:
                        conn.execute('PRAGMA journal_mode=WAL')
                        conn.execute('PRAGMA synchronous=NORMAL')
                        conn.executescript("""
                    BEGIN IMMEDIATE;
                    CREATE TABLE IF NOT EXISTS jobs (
                      id INTEGER PRIMARY KEY, jobkey TEXT UNIQUE, kind TEXT, dest TEXT, endpoint TEXT,
                      payload TEXT, state TEXT DEFAULT 'queued', attempts INTEGER DEFAULT 0,
                      due REAL DEFAULT 0, created REAL, digest TEXT, error TEXT,
                      history_hidden INTEGER NOT NULL DEFAULT 0);
                    CREATE INDEX IF NOT EXISTS jobs_due ON jobs(state,due,id);
                    CREATE TABLE IF NOT EXISTS observed (name TEXT PRIMARY KEY,value TEXT,stamp REAL);
                    CREATE TABLE IF NOT EXISTS archive_job_keys (
                      jobkey TEXT PRIMARY KEY, expired_id INTEGER) WITHOUT ROWID;
                        """)
                        if not any(column['name']=='history_hidden' for column in conn.execute('PRAGMA table_info(jobs)')):
                            conn.execute('ALTER TABLE jobs ADD COLUMN history_hidden INTEGER NOT NULL DEFAULT 0')
                        migrate(conn)
                        conn.execute("UPDATE jobs SET state='queued' WHERE state='running'")
                        conn.commit()
                        self.schema_ready=True
                yield conn
        finally:
            conn.close()

    def enqueue(self,db,kind,name,cfg,payload,key,*,retry_expired=False):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}',name):
            raise ValueError('Invalid destination ID')
        fp=self.job_identity(kind,cfg)
        jobkey=kind+'/'+name+'/'+fp+'/'+key
        background_check=kind=='archive-check' and not payload.get('test')
        db.execute('''INSERT OR IGNORE INTO jobs(id,jobkey,kind,dest,endpoint,payload,created,history_hidden)
            SELECT COALESCE((SELECT expired_id FROM archive_job_keys WHERE jobkey=? AND ?),
                     MAX(COALESCE((SELECT MAX(id) FROM jobs),0),
                         COALESCE((SELECT CAST(value AS INTEGER) FROM observed WHERE name='jobs/high-water'),0))+1),
                   ?,?,?,?,?,?,?
            WHERE NOT EXISTS (SELECT 1 FROM archive_job_keys WHERE jobkey=? AND NOT (? AND expired_id IS NOT NULL))''',
            (jobkey,retry_expired,jobkey,kind,name,fp,json.dumps(payload),time.time(),background_check,jobkey,retry_expired))

    @staticmethod
    def delete_archive_history(db,*,automatic=False,job_id=None,missing_copy=None):
        criteria="kind IN ('archive','archive-check','archive-delete') AND state IN ('done','cancelled','expired')"
        params=()
        if automatic:
            criteria="""(kind='archive' AND state='expired') OR
                (kind IN ('archive','archive-delete') AND state='done' AND EXISTS (
                    SELECT 1 FROM archive_copies
                    WHERE recording=json_extract(jobs.payload,'$.id') AND dest=jobs.dest
                      AND identity=jobs.endpoint AND availability IN ('deleted','trashed','missing')))"""
        if missing_copy is not None:
            criteria="kind='archive' AND state='done' AND jobkey=?"
            params=(missing_copy,)
        if job_id is not None:
            criteria+=" AND id=? AND state IN ('done','cancelled')"
            params=(job_id,)
        # Keep only the key needed by the scheduler, without the job's log payload.
        db.execute(f'''INSERT INTO archive_job_keys(jobkey,expired_id)
            SELECT jobkey,CASE WHEN state='expired' THEN id END FROM jobs
            WHERE ({criteria}) AND kind!='archive-check' AND jobkey IS NOT NULL
              AND NOT (kind='archive-delete' AND state='cancelled'
                       AND COALESCE(json_extract(payload,'$.origin'),'')='retention')
            ON CONFLICT(jobkey) DO UPDATE SET expired_id=excluded.expired_id''',params)
        # A deleted ID must not be reassigned to a different task or a Drive upload.
        db.execute('''INSERT INTO observed(name,value,stamp)
            SELECT 'jobs/high-water',COALESCE(MAX(id),0),0 FROM jobs WHERE 1
            ON CONFLICT(name) DO UPDATE SET value=MAX(CAST(value AS INTEGER),CAST(excluded.value AS INTEGER))''')
        return db.execute(f'DELETE FROM jobs WHERE {criteria}',params).rowcount

    def expire_archive_uploads(self,db,cfg,now):
        for name,target in cfg.get('archives',{}).items():
            days=target.get('days')
            if days and not target.get('required'):
                db.execute('''UPDATE jobs SET state='expired',due=0,error=NULL
                    WHERE kind='archive' AND dest=? AND endpoint=? AND state IN ('queued','failed')
                    AND json_extract(payload,'$.start')<?''',
                    (name,self.job_identity('archive',target),now-days*86400))

    @staticmethod
    def job_identity(kind,target):
        if kind.startswith('archive') and (target.get('managed') or kind!='archive'):
            return storage_identity(target)
        return fingerprint(target)

    @staticmethod
    def backup_enabled(target):
        return not target.get('disconnected') and bool(target.get('backup_enabled',target.get('enabled')))

    def archive_type(self,row):
        path=row['path']
        if not path.endswith('hd'):
            return 'sd'
        a=row['start']
        b=a+max(1,row['duration'])
        if any(e['start']<b and e['end']>=a for e in self.nvr.events.intervals(path[:-2],a,b)):
            return 'event_hd'
        return 'hd'

    def archive_estimate(self, clips=None):
        """Estimate daily backup volume from the local scan, without reading clip contents."""
        now = time.time()
        day = 86400
        cutoff = now - day
        first = {}
        samples = {}
        cameras = set(self.nvr.cams)
        for clip in self.nvr.scan() if clips is None else clips:
            path = clip['path']
            camera = path.removesuffix('hd')
            start = clip['start']
            if (camera not in cameras or not clip['file'].endswith('.mp4') or
                    not clip['playable'] or clip['protected'] or start >= now):
                continue
            first[camera] = min(start, first.get(camera, now))
            if start >= cutoff:
                samples.setdefault(camera, []).append(clip)

        daily = {}
        for camera, clips in samples.items():
            coverage = now - max(cutoff, first[camera])
            if coverage < 1800:
                continue
            # Match archive_type's overlap boundaries. Query each camera's events
            # once and retain the greatest prior end to handle overlapping events.
            starts, latest_ends = [], []
            if any(clip['path'].endswith('hd') for clip in clips):
                for event in self.nvr.events.intervals(camera, cutoff, now):
                    starts.append(event['start'])
                    latest_ends.append(max(event['end'], latest_ends[-1] if latest_ends else event['end']))
            totals = {'sd': 0, 'hd': 0, 'event_hd': 0}
            for clip in clips:
                kind = 'sd'
                if clip['path'].endswith('hd'):
                    start = clip['start']
                    end = start + max(1, clip['duration'])
                    event_count = bisect_left(starts, end)
                    kind = 'event_hd' if event_count and latest_ends[event_count-1] >= start else 'hd'
                totals[kind] += clip['size']
            daily[camera] = {kind: round(size * day / coverage) for kind, size in totals.items()}
        return {'dailyBytes': daily}

    def enqueue_archive(self,db,name,target,r,clip_type):
        if db.execute('SELECT 1 FROM archive_copies WHERE recording=? AND dest=? AND identity=?',
                      (r['id'],name,storage_identity(target))).fetchone():
            return
        payload={k:r[k] for k in ('id','path','file','start','size')}
        payload['type']=clip_type
        self.enqueue(db,'archive',name,target,payload,r['id'],retry_expired=bool(target.get('required')))
        if target.get('required'):
            key='archive/'+name+'/'+self.job_identity('archive',target)+'/'+r['id']
            db.execute("UPDATE jobs SET state='queued',due=0,attempts=0 WHERE jobkey=? AND state='expired'",(key,))

    def event(self,db,cfg,kind,cam=''):
        now=time.time()
        for name,target in cfg.get('notifications',{}).items():
            if not target.get('enabled') or kind not in target.get('types',[]):
                continue
            if target.get('cameras') and cam and cam not in target['cameras']:
                continue
            cooldown=max(1,min(86400,int(target.get('cooldown',60))))
            key='cooldown/'+name+'/'+cam+'/'+kind
            old=db.execute('SELECT stamp FROM observed WHERE name=?',(key,)).fetchone()
            if old and old[0]+cooldown>now:
                continue
            db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',(key,'sent',now))
            self.enqueue(db,'notify',name,target,{'type':kind,'camera':cam,'time':int(now)},cam+'/'+kind+'/'+str(now))

    def observe(self,db,cfg,key,value,kind,cam=''):
        old=db.execute('SELECT value FROM observed WHERE name=?',(key,)).fetchone()
        if old and old[0]==value:
            return
        db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',(key,value,time.time()))
        if kind and (old or kind not in ('recovery','storage_ok')):
            self.event(db,cfg,kind,cam)

    def monitor(self,cfg):
        safe=self.nvr.storage_ok()
        notify_observations=[]
        if cfg.get('notifications'):
            kind='storage_error'
            if safe:
                fs=os.statvfs(self.nvr.root)
                kind='storage_near_full' if fs.f_bavail<0.05*fs.f_blocks else 'storage_ok'
            notify_observations.append(('storage',kind,kind,''))
            try:
                states={r['name']:r for r in self.media_api('/paths/list?itemsPerPage=100')['items']}
                policy={r['name']:r for r in self.media_api('/config/paths/list?itemsPerPage=100')['items']}
            except Exception:
                states=policy={}
            now=time.time()
            for cam in self.nvr.cams:
                if self.nvr.registry.get(cam,{}).get('archived'):
                    continue
                watch=[p for p in (cam,cam+'hd') if p in policy and not policy[p].get('sourceOnDemand',True)]
                if watch:
                    online=all(states.get(p,{}).get('online',states.get(p,{}).get('ready',False)) for p in watch)
                    notify_observations.append(('live/'+cam,'up' if online else 'down','recovery' if online else 'offline',cam))
                for e in self.nvr.events.intervals(cam,now-30,now):
                    if e['start']>=now-30:
                        notify_observations.append(('event/'+cam+'/'+e['provider'],str(e['start']),'event',cam))
        disabled_paths=set()
        active={name:target for name,target in cfg.get('archives',{}).items() if self.backup_enabled(target)}
        if safe and active:
            try:
                disabled_paths={p['name'] for p in self.media_api('/config/paths/list?itemsPerPage=100')['items']
                                if p.get('record') is False}
            except Exception:
                pass
        ready=[]
        if safe and active:
            now_scan=time.time()
            ready=[(r,self.archive_type(r)) for r in list(self.nvr.snapshot) if r['file'].endswith('.mp4') and r['playable'] and
                   (not r['protected'] or r['path'] in disabled_paths and now_scan-r['mtime']>=180)]
        if safe and cfg.get('archives'):
            sampled_at=time.monotonic()
            if self.archive_daily_sample is None or sampled_at-self.archive_daily_sample[0]>=60:
                daily=self.archive_estimate(self.nvr.snapshot)['dailyBytes']
                self.archive_daily_sample=(sampled_at,daily)
        else:
            self.archive_daily_sample=None
        daily_bytes=self.archive_daily_sample[1] if self.archive_daily_sample else {}
        with self.db() as db:
            for key,val,ev_kind,cam in notify_observations:
                self.observe(db,cfg,key,val,ev_kind,cam)
            self.archive.refresh(db,cfg,daily_bytes)
            now=time.time()
            if now-self.last_history_cleanup>=60:
                self.expire_archive_uploads(db,cfg,now)
                self.delete_archive_history(db,automatic=True)
                db.execute('''DELETE FROM jobs WHERE kind='archive-check' AND created<? AND
                    (state='done' OR (history_hidden=1 AND state IN ('failed','cancelled')))''',(now-86400,))
                db.execute("DELETE FROM jobs WHERE kind='notify' AND state IN ('done','failed') AND created<?",(now-30*86400,))
                self.last_history_cleanup=now
            db.execute('DELETE FROM archive_leases WHERE expires<=?',(time.time(),))
            if not safe or not active:
                return
            queued=db.execute("SELECT COUNT(*) FROM jobs WHERE kind='archive' AND state IN ('queued','running','failed')").fetchone()[0]
            if queued>=MAX_QUEUE or not ready:
                return
            since_map={}
            now_mark=time.time()
            for name,target in active.items():
                fp=self.job_identity('archive',target)
                key='archive-start/'+name+'/'+fp
                db.execute('INSERT OR IGNORE INTO observed VALUES(?,?,?)',(key,'',now_mark))
                since_map[name]=db.execute('SELECT stamp FROM observed WHERE name=?',(key,)).fetchone()[0]
        to_enqueue=[]
        for name,target in active.items():
            since=since_map[name]
            req=bool(target.get('required'))
            for r,clip_type in ready:
                if (req or r['mtime']>=since) and matches(target,r['path'],clip_type):
                    to_enqueue.append((name,target,r,clip_type))
        for start in range(0,len(to_enqueue),200):
            if queued>=MAX_QUEUE:
                break
            with self.db() as db:
                for name,target,r,clip_type in to_enqueue[start:start+200]:
                    if queued>=MAX_QUEUE:
                        break
                    changes=db.total_changes
                    self.enqueue_archive(db,name,target,r,clip_type)
                    queued+=db.total_changes-changes

    @contextlib.contextmanager
    def pin(self,row):
        owner=secrets.token_hex(16)
        with contextlib.ExitStack() as stack:
            with self.nvr.cleanup_lock():
                stream=stack.enter_context(self.nvr.open_record(row))
                with self.db() as db:
                    db.execute('INSERT INTO archive_leases VALUES(?,?,?)',(row['id'],owner,time.time()+600))
            try:
                yield stream
            finally:
                with self.db() as db:
                    db.execute('DELETE FROM archive_leases WHERE recording=? AND owner=?',(row['id'],owner))

    def deliver(self,job,cfg):
        payload=json.loads(job['payload'])
        if job['kind']=='notify':
            target=cfg.get('notifications',{}).get(job['dest'])
            if not target or not target.get('enabled') or job['endpoint']!=fingerprint(target):
                raise ValueError('Destination changed or disabled')
            notify(target,payload)
            return None
        deleting=job['kind']=='archive-delete'
        with self.archive.hold(job['dest'],allow_readers=not deleting,
                               delete_recording=payload.get('id') if deleting else None):
            target=(self.config() if self.path.exists() else cfg).get('archives',{}).get(job['dest'])
            if target is None:
                raise DestinationRemoved('Destination removed')
            if target.get('disconnected'):
                raise ArchiveBusy('Archive destination disconnected')
            if job['endpoint']!=self.job_identity(job['kind'],target):
                raise DestinationRemoved('Destination identity changed')
            return self.deliver_archive(job,target,payload)

    def deliver_archive(self,job,target,payload):
        if job['kind']=='archive-delete':
            return self.delete_archive_copy(job,target,payload)
        if job['kind']=='archive-check':
            backend=self.archive.backend(job['dest'],target,job)
            if payload.get('test'):
                backend.test()
            capacity=backend.capacity()
            self.archive.reconcile(backend,job['dest'],target)
            return capacity
        if not self.backup_enabled(target):
            raise ArchiveBusy('Archive backup paused')
        if not target.get('required') and target.get('days') and payload.get('start',time.time()) < time.time()-target['days']*86400:
            return None
        self.nvr.guard()
        try:
            r=self.nvr.find(payload['id'])
        except Exception as error:
            if getattr(error,'code',None)==404 and not target.get('required'):
                return None
            raise
        clip_type=payload.get('type') or self.archive_type(r)
        if not matches(target,r['path'],clip_type):
            return None
        quota=target.get('quotaBytes')
        if quota:
            with self.db() as db:
                used,newer=db.execute('''SELECT COALESCE(SUM(size),0),
                    COALESCE(SUM(CASE WHEN start>? THEN size ELSE 0 END),0)
                    FROM archive_copies WHERE dest=? AND identity=? AND availability='available' ''',
                    (r['start'],job['dest'],storage_identity(target))).fetchone()
                if newer+r['size']>quota and not target.get('required'):
                    return None
                excess=used+r['size']-quota
                # Verify the new copy before any older copy becomes eligible for rotation.
                if excess>0 and (used>quota or excess>self.archive.reclaimable_before(db,job['dest'],target,r['start'])):
                    raise ArchiveRetryDeferred
        if not r['playable'] or time.time()-r['mtime']<180:
            raise ValueError('Recording still changing')
        if r['protected']:
            policies=self.media_api('/config/paths/list?itemsPerPage=100')['items']
            if not any(p['name']==r['path'] and p.get('record') is False for p in policies):
                raise ValueError('Recorder may still be writing')
        duration,codec,_=self.nvr.probe(r)
        backend=self.archive.backend(job['dest'],target,job)
        with self.pin(r) as src:
            digest=copy_digest(src)
            src.seek(0)
            def report(sent):
                self.upload_progress[job['id']]=min(99,int(100*sent/max(1,r['size'])))
            self.upload_progress[job['id']]=0
            reader=LimitedReader(src,target.get('rateKiBs',0)*1024,
                                 None if target['kind']=='drive' else report)
            if target['kind']=='drive':
                backend.progress=report
            locator=backend.put(reader,digest,r['id'])
            info=os.fstat(src.fileno())
            if (info.st_size,info.st_mtime_ns)!=(r['size'],r['mtime_ns']):
                raise OSError('Source changed')
        return r,clip_type,duration,codec,digest,locator,storage_identity(target)

    def delete_archive_copy(self,job,target,payload):
        name=job['dest']
        # Older queued jobs did not consistently distinguish manual from automatic.
        # Only an explicit preview/confirmation under the new schema can bypass retention.
        manual=payload.get('origin')=='manual'
        with self.db() as db:
            row=db.execute('SELECT * FROM archive_copies WHERE recording=? AND dest=? AND identity=?',
                           (payload['id'],name,payload['identity'])).fetchone()
            if not row or row['availability']!='available' or row['protected'] or not visible_copy(row,{name:target}):
                if manual:
                    return
                raise ArchiveDeleteSkipped
            if manual:
                mode=payload.get('mode')
                if not target.get('managed') or mode not in MODES[target['kind']]:
                    raise ArchiveDeleteSkipped
            else:
                if not self.archive.retention_allows(db,name,target,row,time.time()):
                    raise ArchiveDeleteSkipped
                mode=target['deleteMode']
        backend=self.archive.backend(name,target,job)
        options={'prune_empty':True} if not manual and target['kind']=='drive' else {}
        backend.delete(row['recording'],row['digest'],json.loads(row['locator']),mode,**options)
        with self.db() as db:
            db.execute("UPDATE archive_copies SET availability=? WHERE dest=? AND identity=? AND recording=?",
                       ('trashed' if mode=='trash' else 'deleted',name,row['identity'],row['recording']))

    def process(self,cfg,kind,lane=None):
        now=time.time()
        with self.db() as db:
            if kind=='notify':
                rows=db.execute("SELECT * FROM jobs WHERE state='queued' AND kind='notify' AND due<=? ORDER BY due,id LIMIT 1",(now,))
            else:
                targets=cfg.get('archives',{})
                lanes={'nas':'mounted','smb':'smb','drive':'cloud','s3':'cloud'}
                names=[name for name,target in targets.items() if not target.get('disconnected') and
                       (lane is None or lane==lanes[target['kind']])]
                if not names:
                    return False
                clauses=[]
                params=[now]
                for name in names:
                    target=targets[name]
                    if self.backup_enabled(target):
                        clauses.append("(kind='archive' AND dest=? AND endpoint=?)")
                        params.extend((name,self.job_identity('archive',target)))
                    for op_kind in ('archive-check','archive-delete'):
                        clauses.append('(kind=? AND dest=? AND endpoint=?)')
                        params.extend((op_kind,name,self.job_identity(op_kind,target)))
                rows=db.execute(f"""SELECT jobs.* FROM jobs LEFT JOIN observed o ON o.name='archive-turn/'||dest
                    WHERE due<=? AND (state='queued' OR
                        (state='failed' AND kind='archive' AND due>0 AND error NOT IN ('AuthorizationRequired','RecordingMissing')))
                    AND ({' OR '.join(clauses)})
                    ORDER BY COALESCE(o.stamp,0),due,id LIMIT 1""",params)
            job=rows.fetchone()
            if job and not db.execute("UPDATE jobs SET state='running' WHERE id=? AND state=?",(job['id'],job['state'])).rowcount:
                return False
            if job and kind!='notify':
                db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',('archive-turn/'+job['dest'],'',now))
        if not job:
            return False
        try:
            result=self.deliver(job,cfg)
        except ArchiveBusy:
            # Contention is temporary. Preserve attempts and the real provider status.
            with self.db() as db:
                db.execute("UPDATE jobs SET state=?,due=? WHERE id=? AND state='running'",
                           (job['state'],time.time()+2,job['id']))
        except ArchiveDeleteSkipped:
            with self.db() as db:
                db.execute("UPDATE jobs SET state='cancelled',due=0,error='ArchiveDeleteSkipped' WHERE id=? AND state='running'",
                           (job['id'],))
        except ArchiveRetryDeferred:
            with self.db() as db:
                db.execute("UPDATE jobs SET state='failed',due=?,error=COALESCE(error,'ArchiveQuotaWaiting') WHERE id=? AND state='running'",
                           (time.time()+900+secrets.randbelow(5),job['id']))
        except Exception as error:
            latest_cfg=(self.config() if self.path.exists() else cfg)
            latest_target=latest_cfg.get('archives',{}).get(job['dest']) if job['kind']!='notify' else None
            if job['kind']!='notify' and (latest_target is None or isinstance(error,DestinationRemoved)):
                removed=latest_target is None
                with self.db() as db:
                    db.execute("UPDATE jobs SET state=?,due=0,error=? WHERE id=? AND state='running'",
                               ('cancelled' if removed else 'paused','DestinationRemoved' if removed else 'IdentityChanged',job['id']))
                return True
            attempts=job['attempts']+int(not isinstance(error,BlockingIOError))
            error_name='RecordingMissing' if job['kind']=='archive' and getattr(error,'code',None)==404 else type(error).__name__
            state='failed' if attempts>=6 or error_name in ('AuthorizationRequired','RecordingMissing') else 'queued'
            with self.db() as db:
                updated=db.execute("UPDATE jobs SET state=?,attempts=?,due=?,error=? WHERE id=? AND state='running'",
                                   (state,attempts,time.time()+min(900,5*2**min(8,attempts))+secrets.randbelow(5),error_name,job['id']))
                if not updated.rowcount:
                    return True
                db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',
                           ('delivery/'+kind+'/'+job['dest']+'/error', type(error).__name__, time.time()))
                if job['kind']=='archive-check' or error_name=='AuthorizationRequired':
                    target=latest_cfg.get('archives',{}).get(job['dest'])
                    if target:
                        db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',
                                   ('archive-capacity/'+job['dest']+'/'+storage_identity(target)+'/error',error_name,time.time()))
                if state=='failed' and job['kind']=='archive' and job['state']!='failed':
                    self.event(db,cfg,'backup_error',json.loads(job['payload'])['path'].removesuffix('hd'))
        else:
            with self.db() as db:
                digest=None
                state='done'
                if job['kind']=='archive':
                    if result is None:
                        state='expired'
                    else:
                        digest=result[4]
                        store_copy(db,dict(job,endpoint=result[6]),result[:6])
                elif job['kind']=='archive-check':
                    db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',
                               ('archive-capacity/'+job['dest']+'/'+job['endpoint'],json.dumps(result),time.time()))
                cur=db.execute("UPDATE jobs SET state=?,digest=?,error=NULL WHERE id=? AND state='running'",(state,digest,job['id']))
                if cur.rowcount:
                    db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',
                               ('delivery/'+kind+'/'+job['dest']+'/success', '', time.time()))
        finally:
            self.upload_progress.pop(job['id'],None)
        return True

    def consumer(self,kind,lane=None):
        while True:
            try:
                if self.db_path.exists() and self.path.exists() and self.process(self.config(),kind,lane):
                    continue
            except Exception as error:
                self.last_error=type(error).__name__
            time.sleep(2)

    def serve(self):
        while True:
            try:
                cfg=self.config()
                if cfg:
                    self.monitor(cfg)
                    if cfg.get('autoRetention') is True and time.monotonic()-self.last_retention>=300:
                        self.last_retention=time.monotonic()
                        retention(self.nvr,cfg.get('retention',[]),apply=True)
                    self.last_error=None
            except Exception as error:
                self.last_error=type(error).__name__
            time.sleep(10)

    def section(self, cfg, scope):
        if scope in ('nas', 's3'):
            return {'archives': {name: target for name, target in cfg.get('archives', {}).items()
                                 if target['kind'] == scope and not target.get('managed')}}
        if scope == 'notifications':
            return {'notifications': cfg.get('notifications', {})}
        if scope == 'retention':
            return {'retention': cfg.get('retention', []), 'autoRetention': cfg.get('autoRetention', False)}
        raise ValueError('Unknown settings section')

    def section_action(self, data):
        scope = data.get('scope')
        with self.nvr.lock:
            cfg = self.config()
            section = self.section(cfg, scope)
            def revision(section):
                return hashlib.sha256(json.dumps(section, sort_keys=True).encode()).hexdigest()
            if data['action'] == 'save-section':
                if data.get('revision') != revision(section) or data.get('confirm') != 'SAVE':
                    raise ValueError('Reload this section before saving')
                patch = data.get('config')
                if not isinstance(patch, dict) or set(patch) != set(section):
                    raise ValueError('Invalid settings section')
                changes = revised_config(patch, cfg, self.nvr.cams)
                if scope in ('nas', 's3'):
                    others = {n: t for n, t in cfg.get('archives', {}).items() if t['kind'] != scope or t.get('managed')}
                    if others.keys() & changes['archives'].keys() or any(t['kind'] != scope for t in changes['archives'].values()):
                        raise ValueError('Destination ID already in use')
                    changes['archives'].update(others)
                    if len(changes['archives']) > 16:
                        raise ValueError('Invalid destinations')
                old_archives=set(cfg.get('archives',{}))
                cfg.update(changes)
                self.save(self.path, cfg)
                removed=old_archives-set(cfg.get('archives',{}))
                if removed:
                    with self.db() as db:
                        db.execute(f"UPDATE jobs SET state='cancelled',error='DestinationRemoved' WHERE kind IN ('archive','archive-check','archive-delete') AND dest IN ({','.join('?' for _ in removed)}) AND state IN ('queued','failed','paused')",
                                   tuple(removed))
                section = self.section(cfg, scope)
            return {'config': public_config(section), 'revision': revision(section)}

    def action(self,data,session=None):
        op=data.get('action','history')
        if op=='archive-estimate':
            return self.archive_estimate()
        cfg=self.config()
        if isinstance(op,str) and op.startswith('archive-'):
            return self.archive.action(data,session)
        if op in ('section', 'save-section'):
            return self.section_action(data)
        if op=='bind-volume' and data.get('confirm')=='BIND':
            bind_volume(self.nvr,self.save)
            return {'bound':True}
        if op in ('settings','save-settings'):
            with self.nvr.lock:
                cfg=self.config()
                revision=lambda value:hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()
                if op=='save-settings':
                    if data.get('confirm')!='SAVE' or data.get('revision')!=revision(cfg):
                        raise ValueError('Reload current settings before saving')
                    proposed=data.get('config')
                    managed={n:t for n,t in cfg.get('archives',{}).items() if t.get('managed')}
                    if managed and isinstance(proposed,dict):
                        archives=proposed.get('archives',{})
                        if not isinstance(archives,dict): raise ValueError('Invalid archive settings')
                        proposed=dict(proposed,archives={n:t for n,t in archives.items() if n not in managed})
                    old_archives=set(cfg.get('archives',{}))
                    cfg=revised_config(proposed,cfg,self.nvr.cams)
                    if managed:
                        cfg.setdefault('archives',{}).update(managed)
                    self.save(self.path,cfg)
                    removed=old_archives-set(cfg.get('archives',{}))
                    if removed:
                        with self.db() as db:
                            db.execute(f"UPDATE jobs SET state='cancelled',error='DestinationRemoved' WHERE kind IN ('archive','archive-check','archive-delete') AND dest IN ({','.join('?' for _ in removed)}) AND state IN ('queued','failed','paused')",
                                       tuple(removed))
                return {'config':public_config(cfg),'revision':revision(cfg)}
        if op=='dry-run':
            return retention(self.nvr,cfg.get('retention',[]))
        if op=='retention' and data.get('confirm')=='APPLY':
            return retention(self.nvr,cfg.get('retention',[]),apply=True)
        targets={name:t for name,t in cfg.get('notifications',{}).items() if t.get('enabled')}
        archives={name:t for name,t in cfg.get('archives',{}).items() if t.get('enabled')}
        if op=='test-archive' and data.get('name') in cfg.get('archives', {}):
            destination(cfg['archives'][data['name']]).test()
            return {'tested':True}
        kind = data.get('kind')
        if kind not in (None, 'archive', 'notify'):
            raise ValueError('Invalid job kind')
        history_destination = data.get('destination')
        if history_destination is not None and (
            kind != 'archive' or not isinstance(history_destination, str)
            or not 1 <= len(history_destination) <= 80
        ):
            raise ValueError('Invalid archive history destination')
        groups = {
            'queued': ('queued', 'running'),
            'failed': ('failed',),
            'done': ('done', 'cancelled', 'expired'),
        }
        job_filter = data.get('jobFilter', 'all')
        if not isinstance(job_filter, str) or job_filter not in ('all', *groups) or (job_filter != 'all' and kind != 'archive'):
            raise ValueError('Invalid archive history filter')
        limit = data.get('limit', 50)
        offset = data.get('offset', 0)
        if type(limit) is not int or not 1 <= limit <= 200 or type(offset) is not int or not 0 <= offset <= 1000000:
            raise ValueError('Invalid history page')
        deleted_count = None
        with self.db() as db:
            if op=='test' and data.get('name') in targets:
                name=data['name']
                self.enqueue(db,'notify',name,targets[name],{'type':'test','camera':'','time':int(time.time())},str(time.time_ns()))
            elif op=='retry':
                job_id=int(data['id'])
                row=db.execute("SELECT id,kind,dest,endpoint FROM jobs WHERE id=? AND state='failed'",(job_id,)).fetchone()
                if row:
                    if row['kind']=='notify':
                        t=cfg.get('notifications',{}).get(row['dest'])
                        if not t or not t.get('enabled') or row['endpoint']!=fingerprint(t):
                            raise ValueError('Destination changed or disabled')
                    else:
                        t=cfg.get('archives',{}).get(row['dest'])
                        if not t or row['endpoint']!=self.job_identity(row['kind'],t):
                            raise ValueError('Archive destination unavailable')
                    db.execute("UPDATE jobs SET state='queued',attempts=0,due=0 WHERE id=? AND state='failed'",(job_id,))
            elif op=='clear-archive-history':
                if kind!='archive' or data.get('confirm')!='CLEAR':
                    raise ValueError('Confirm removal from backup history')
                deleted_count=self.delete_archive_history(db)
            elif op=='hide-history':
                job_id=data.get('id')
                if kind!='archive' or data.get('confirm')!='HIDE' or type(job_id) is not int or not 0<job_id<2**63:
                    raise ValueError('Confirm removal from backup history')
                deleted_count=self.delete_archive_history(db,job_id=job_id)
            elif op!='history':
                raise ValueError('Unknown operation or destination')
            if kind=='archive':
                kind_clause="AND kind IN ('archive','archive-check','archive-delete')"
                kind_params=()
            elif kind=='notify':
                kind_clause="AND kind='notify'"
                kind_params=()
            else:
                kind_clause=''
                kind_params=()
            if history_destination is not None:
                kind_clause += ' AND dest=?'
                kind_params += (history_destination,)
            # Read the counts and page from the same SQLite snapshot as jobs can change during polling.
            if not db.in_transaction:
                db.execute('BEGIN')
            where = f'WHERE history_hidden=0 {kind_clause}'
            counts = None
            if kind == 'archive':
                by_state = dict(db.execute(f'SELECT state, COUNT(*) FROM jobs {where} GROUP BY state', kind_params))
                counts = {'all': sum(by_state.values())}
                counts.update({group: sum(by_state.get(state, 0) for state in states)
                               for group, states in groups.items()})
                total = counts[job_filter]
                if job_filter != 'all':
                    states = groups[job_filter]
                    where += ' AND state IN (' + ','.join('?' for _ in states) + ')'
                    kind_params += states
            else:
                total = db.execute(f'SELECT COUNT(*) FROM jobs {where}', kind_params).fetchone()[0]
            selected = db.execute(
                f"SELECT id,kind,dest,payload,state,attempts,created,digest,error FROM jobs {where} "
                "ORDER BY (state='running') DESC,id DESC LIMIT ? OFFSET ?",
                (*kind_params,limit,offset)).fetchall()
            orphaned_queued=0
            if kind in (None,'archive'):
                configured=set(cfg.get('archives',{}))
                orphaned_queued=sum(
                    row[1] for row in db.execute(
                        "SELECT dest,COUNT(*) FROM jobs WHERE state='queued' AND kind IN ('archive','archive-check','archive-delete') GROUP BY dest"
                    ) if row[0] not in configured
                )
            delivery = {row['name']: {'time':row['stamp'], 'error':row['value']} for row in
                        db.execute("SELECT * FROM observed WHERE name LIKE 'delivery/%'")}
            metadata=[{'id':name,'label':target.get('label') or name,'kind':target['kind']}
                      for name,target in cfg.get('archives',{}).items()]
            result={'jobs':[{**dict(row),'payload':json.loads(row['payload']),
                             'progress':self.upload_progress.get(row['id']) if row['state']=='running' else None}
                            for row in selected],
                    'total':total,'limit':limit,'offset':offset,'hasMore':offset+len(selected)<total,
                    'orphanedQueued':orphaned_queued,
                    'notifications':list(targets),'archives':list(archives),'archiveDestinations':metadata,
                    'monitorError':self.last_error,'delivery':delivery}
            if kind=='archive':
                result['counts'] = counts
                uploads=db.execute("SELECT id,dest,payload FROM jobs WHERE history_hidden=0 AND kind='archive' AND state='running' ORDER BY id DESC")
                result['archiveUploads']=[
                    {'dest':row['dest'],'file':json.loads(row['payload']).get('file',''),
                     'progress':self.upload_progress.get(row['id'],0)}
                    for row in uploads
                ]
            if deleted_count is not None:
                result.update(deleted=deleted_count,hidden=deleted_count)
            return result
