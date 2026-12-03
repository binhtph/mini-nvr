"""Opt-in notifications, archive jobs and retention. Runs outside recording threads."""
import contextlib
import hashlib
import json
import os
import re
import sqlite3
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .archive import copy_digest, destination
from .retention import run as retention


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
    def __init__(self,nvr,media_api):
        self.nvr,self.media_api=nvr,media_api
        self.path=nvr.state/'advanced.json'
        self.db_path=nvr.state/'operations.sqlite3'
        self.last_retention=0
        self.last_error=None

    def config(self):
        if not self.path.exists():
            return {}
        mode=self.path.stat().st_mode
        if mode & 0o077:
            raise ValueError('Set advanced.json permissions to 0600')
        return json.loads(self.path.read_text())

    @contextlib.contextmanager
    def db(self):
        conn=sqlite3.connect(self.db_path,timeout=5)
        conn.row_factory=sqlite3.Row
        try:
            with conn:
                conn.executescript("""
                    CREATE TABLE IF NOT EXISTS jobs (
                      id INTEGER PRIMARY KEY, jobkey TEXT UNIQUE, kind TEXT, dest TEXT, endpoint TEXT,
                      payload TEXT, state TEXT DEFAULT 'queued', attempts INTEGER DEFAULT 0,
                      due REAL DEFAULT 0, created REAL, digest TEXT, error TEXT);
                    CREATE INDEX IF NOT EXISTS jobs_due ON jobs(state,due,id);
                    CREATE TABLE IF NOT EXISTS observed (name TEXT PRIMARY KEY,value TEXT,stamp REAL);
                """)
                yield conn
        finally:
            conn.close()

    def enqueue(self,db,kind,name,cfg,payload,key):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}',name):
            raise ValueError('Invalid destination ID')
        fp=fingerprint(cfg)
        db.execute('INSERT OR IGNORE INTO jobs(jobkey,kind,dest,endpoint,payload,created) VALUES(?,?,?,?,?,?)',
            (kind+'/'+name+'/'+fp+'/'+key,kind,name,fp,json.dumps(payload),time.time()))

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

    def monitor(self,db,cfg):
        safe=self.nvr.storage_ok()
        if cfg.get('notifications'):
            kind='storage_error'
            if safe:
                fs=os.statvfs(self.nvr.root)
                kind='storage_near_full' if fs.f_bavail<0.05*fs.f_blocks else 'storage_ok'
            self.observe(db,cfg,'storage',kind,kind)
            try:
                states={r['name']:r for r in self.media_api('/paths/list?itemsPerPage=100')['items']}
                policy={r['name']:r for r in self.media_api('/config/paths/list?itemsPerPage=100')['items']}
            except Exception:
                states=policy={}
            for cam in self.nvr.cams:
                if self.nvr.registry.get(cam,{}).get('archived'):
                    continue
                watch=[p for p in (cam,cam+'hd') if p in policy and not policy[p].get('sourceOnDemand',True)]
                if watch:
                    online=all(states.get(p,{}).get('online',states.get(p,{}).get('ready',False)) for p in watch)
                    self.observe(db,cfg,'live/'+cam,'up' if online else 'down','recovery' if online else 'offline',cam)
                now=time.time()
                for e in self.nvr.events.intervals(cam,now-30,now):
                    if e['start']>=now-30:
                        self.observe(db,cfg,'event/'+cam+'/'+e['provider'],str(e['start']),'event',cam)
        if not safe:
            return
        disabled_paths=set()
        if any(a.get('enabled') for a in cfg.get('archives',{}).values()):
            try:
                disabled_paths={p['name'] for p in self.media_api('/config/paths/list?itemsPerPage=100')['items']
                                if p.get('record') is False}
            except Exception:
                pass
        for name,target in cfg.get('archives',{}).items():
            if not target.get('enabled'):
                continue
            fp=fingerprint(target)
            key='archive-start/'+name+'/'+fp
            db.execute('INSERT OR IGNORE INTO observed VALUES(?,?,?)',(key,'',time.time()))
            since=db.execute('SELECT stamp FROM observed WHERE name=?',(key,)).fetchone()[0]
            for r in self.nvr.snapshot:
                if (r['mtime']>=since and r['file'].endswith('.mp4') and r['playable'] and
                        (not r['protected'] or r['path'] in disabled_paths and time.time()-r['mtime']>=180) and (not target.get('cameras') or r['path'].removesuffix('hd') in target['cameras'])):
                    self.enqueue(db,'archive',name,target,{'id':r['id'],'path':r['path'],'file':r['file']},r['id'])
        db.execute("DELETE FROM jobs WHERE kind='notify' AND state IN ('done','failed') AND created<?",(time.time()-30*86400,))

    def deliver(self,job,cfg):
        payload=json.loads(job['payload'])
        target=cfg.get('archives' if job['kind']=='archive' else 'notifications',{}).get(job['dest'])
        if not target or not target.get('enabled') or job['endpoint']!=fingerprint(target):
            raise ValueError('Destination changed or disabled')
        if job['kind']=='notify':
            notify(target,payload)
            return None
        self.nvr.guard()
        r=self.nvr.find(payload['id'])
        if not r['playable'] or time.time()-r['mtime']<180:
            raise ValueError('Recording still changing')
        if r['protected']:
            policies=self.media_api('/config/paths/list?itemsPerPage=100')['items']
            if not any(p['name']==r['path'] and p.get('record') is False for p in policies):
                raise ValueError('Recorder may still be writing')
        self.nvr.probe(r)
        with self.nvr.open_record(r) as src:
            digest=copy_digest(src)
            src.seek(0)
            destination(target).put(src,digest)
            info=os.fstat(src.fileno())
            if (info.st_size,info.st_mtime_ns)!=(r['size'],r['mtime_ns']):
                raise OSError('Source changed')
        return digest

    def process(self,cfg,kind):
        # One consumer per kind. A crash leaves the job queued for restart.
        with self.db() as db:
            job=db.execute("SELECT * FROM jobs WHERE state='queued' AND kind=? AND due<=? ORDER BY id LIMIT 1",
                           (kind,time.time())).fetchone()
        if not job:
            return False
        try:
            digest=self.deliver(job,cfg)
        except Exception as error:
            attempts=job['attempts']+1
            state='failed' if attempts>=6 else 'queued'
            with self.db() as db:
                db.execute('UPDATE jobs SET state=?,attempts=?,due=?,error=? WHERE id=?',
                    (state,attempts,time.time()+min(900,5*2**attempts),type(error).__name__,job['id']))
                if state=='failed' and kind=='archive':
                    self.event(db,cfg,'backup_error',json.loads(job['payload'])['path'].removesuffix('hd'))
        else:
            with self.db() as db:
                db.execute("UPDATE jobs SET state='done',digest=?,error=NULL WHERE id=?",(digest,job['id']))
        return True

    def consumer(self,kind):
        while True:
            try:
                if self.db_path.exists() and self.path.exists() and self.process(self.config(),kind):
                    continue
            except Exception as error:
                self.last_error=type(error).__name__
            time.sleep(2)

    def serve(self):
        while True:
            try:
                cfg=self.config()
                if cfg:
                    with self.db() as db:
                        self.monitor(db,cfg)
                    if cfg.get('autoRetention') is True and time.monotonic()-self.last_retention>=300:
                        self.last_retention=time.monotonic()
                        retention(self.nvr,cfg.get('retention',[]),apply=True)
                    self.last_error=None
            except Exception as error:
                self.last_error=type(error).__name__
            time.sleep(10)

    def action(self,data):
        cfg=self.config()
        op=data.get('action','history')
        if op=='dry-run':
            return retention(self.nvr,cfg.get('retention',[]))
        if op=='retention' and data.get('confirm')=='APPLY':
            return retention(self.nvr,cfg.get('retention',[]),apply=True)
        targets={name:t for name,t in cfg.get('notifications',{}).items() if t.get('enabled')}
        archives={name:t for name,t in cfg.get('archives',{}).items() if t.get('enabled')}
        if op=='test-archive' and data.get('name') in archives:
            destination(archives[data['name']]).test()
            return {'tested':True}
        with self.db() as db:
            if op=='test' and data.get('name') in targets:
                name=data['name']
                self.enqueue(db,'notify',name,targets[name],{'type':'test','camera':'','time':int(time.time())},str(time.time_ns()))
            elif op=='retry':
                db.execute("UPDATE jobs SET state='queued',attempts=0,due=0 WHERE id=? AND state='failed'",(int(data['id']),))
            elif op!='history':
                raise ValueError('Unknown operation or destination')
            rows=db.execute('SELECT id,kind,dest,payload,state,attempts,created,digest,error FROM jobs ORDER BY id DESC LIMIT 100')
            return {'jobs':[{**dict(row),'payload':json.loads(row['payload'])} for row in rows],
                    'notifications':list(targets),'archives':list(archives),'monitorError':self.last_error}
