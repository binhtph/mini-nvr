"""Retention/queue failure paths with synthetic metadata and a real loopback HTTP receiver."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
from nvr_features.advanced import Advanced, public_config, revised_config
from nvr_features.archive import NAS
from nvr_features.retention import plan


def test_archive_history(root):
    root.mkdir()
    ops=Advanced(SimpleNamespace(state=root),None)
    nas={'kind':'nas','mount':'/fixture','source':'fixture','enabled':True,'label':'NAS fixture'}
    drive={'kind':'drive','accountId':'fixture','folderId':'folder-fixture','enabled':True,'label':'Drive fixture'}
    ops.path.write_text(json.dumps({'archives':{'nas':nas,'drive':drive}}))
    ops.path.chmod(0o600)
    # Start with the schema of an existing installation.
    with sqlite3.connect(ops.db_path) as db:
        db.execute('''CREATE TABLE jobs (
            id INTEGER PRIMARY KEY, jobkey TEXT UNIQUE, kind TEXT, dest TEXT, endpoint TEXT,
            payload TEXT, state TEXT DEFAULT 'queued', attempts INTEGER DEFAULT 0,
            due REAL DEFAULT 0, created REAL, digest TEXT, error TEXT)''')
        db.execute("INSERT INTO jobs (jobkey,kind,dest,payload,state,digest) VALUES "
                   "('original-job','archive','drive','{}','done','fixture-digest')")
    with ops.db() as db:
        for state in ('cancelled','paused','queued','running','failed','expired'):
            ops.enqueue(db,'archive','nas',nas,{},state)
            db.execute('UPDATE jobs SET state=? WHERE id=last_insert_rowid()',(state,))
        ops.enqueue(db,'notify','alert',{'kind':'webhook'},{},'fixture')
        db.execute("UPDATE jobs SET state='done' WHERE kind='notify'")
        jobs={row['state']:row['id'] for row in db.execute("SELECT id,state FROM jobs WHERE kind='archive'")}
        notify_id=db.execute("SELECT id FROM jobs WHERE kind='notify'").fetchone()['id']

    history=ops.action({'action':'history','kind':'archive'})
    assert {row['id'] for row in history['jobs']}==set(jobs.values())
    assert history['archiveDestinations']==[
        {'id':'nas','kind':'nas','label':'NAS fixture'}, {'id':'drive','kind':'drive','label':'Drive fixture'}]

    ops.upload_progress[jobs['running']]=43
    history=ops.action({'action':'clear-archive-history','kind':'archive','confirm':'CLEAR'})
    assert next(row for row in history['jobs'] if row['state']=='running')['progress']==43
    ops.action({'action':'retry','kind':'archive','id':jobs['failed']})
    assert any(row['id']==jobs['failed'] and row['state']=='queued'
               for row in ops.action({'kind':'archive'})['jobs'])
    with ops.db() as db:
        db.execute("UPDATE jobs SET state='failed' WHERE id=?",(jobs['failed'],))
    assert {row['state'] for row in history['jobs']}=={'queued','paused','running','failed'}
    ops.action({'action':'hide-history','kind':'archive','confirm':'HIDE','id':notify_id})
    assert len(ops.action({'action':'history','kind':'notify'})['jobs'])==1
    restarted=Advanced(ops.nvr,None)
    assert len(restarted.action({'action':'history','kind':'archive'})['jobs'])==4
    with restarted.db() as db:
        original=db.execute("SELECT * FROM jobs WHERE jobkey='original-job'").fetchone()
        assert original['digest']=='fixture-digest' and original['state']=='done' and original['history_hidden']
        assert db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]==8


def run(root):
    test_archive_history(root/'archive-history')
    target={'kind':'webhook','enabled':True,'url':'https://example.invalid/alerts','token':'fixture'}
    old={'notifications':{'ops':target}}
    masked=public_config(old)
    assert all(masked['notifications']['ops'][field]=='••••' for field in ('url','token'))
    assert revised_config(masked,old,{})==old
    masked['notifications']['ops']['url']='https://other.invalid/alerts'
    try:
        revised_config(masked,old,{})
    except ValueError:
        pass
    else:
        raise AssertionError('A stored token followed an endpoint change')
    inactive={'archives':{'objects':{'kind':'s3','enabled':False,'endpoint':'https://s3.example.invalid',
              'bucket':'nvr','region':'us-east-1','accessKey':'','secretKey':''}}}
    assert revised_config(inactive,{},{})==inactive
    def save(path, cfg):
        path.write_text(json.dumps(cfg))
        path.chmod(0o600)
    scopes = Advanced(SimpleNamespace(state=root, cams={}, lock=threading.RLock()), None, save)
    inactive['archives']['objects'].update(accessKey='fixture-id',secretKey='fixture-key')
    save(scopes.path, {**inactive, **old})
    form = scopes.action({'action':'section','scope':'s3'})
    assert 'fixture-key' not in json.dumps(form)
    form['config']['archives']['objects']['secretKey'] = ''
    form['config']['archives']['objects']['region'] = 'lab-region'
    update = dict(form,action='save-section',scope='s3',confirm='SAVE')
    scopes.action(update)
    persisted = scopes.config()
    assert persisted['notifications']==old['notifications']
    assert persisted['archives']['objects']['secretKey']=='fixture-key'
    try:
        scopes.action(update)
    except ValueError:
        pass
    else:
        raise AssertionError('A stale draft overwrote a newer revision')
    received=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_POST(self):
            received.append((self.path,self.rfile.read(int(self.headers['Content-Length']))))
            self.send_response(200)
            self.end_headers()
    http=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    try:
        n=SimpleNamespace(state=root)
        ops=Advanced(n,None)
        url='http://127.0.0.1:'+str(http.server_port)
        cfg={'notifications':{name:{'kind':name,'url':url+'/'+name,'enabled':True,'types':['event'],
                'cameras':['cam01'],'cooldown':10} for name in ('webhook','ntfy')}}
        with ops.db() as db:
            ops.event(db,cfg,'event','cam02')
            ops.event(db,cfg,'event','cam01')
            ops.event(db,cfg,'event','cam01')
            assert db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]==2
        restarted=Advanced(n,None)
        with patch('nvr_features.advanced.notify',side_effect=OSError):
            assert restarted.process(cfg,'notify')
        assert restarted.process(cfg,'notify')
        with restarted.db() as db:
            db.execute('UPDATE jobs SET due=0')
        assert restarted.process(cfg,'notify')
        assert {path for path,_ in received}=={'/webhook','/ntfy'}
        assert not restarted.process(cfg,'notify')
    finally:
        http.shutdown()
        http.server_close()
    now=time.time()
    rows=[{'id':str(i),'path':path,'size':10,'allocated':10,'start':now-9000+i*100,
           'mtime':now-8990+i*100,'duration':10,'playable':True,'protected':i==0}
          for i,path in enumerate(['cam01','cam01','cam01hd','cam01hd','cam02'])]
    windows={'cam01':[{'start':rows[2]['start'],'end':rows[2]['start']+5}]}
    selected,protected=plan(rows,[{'camera':'cam01','type':'sd','days':0.01},
        {'camera':'cam01','type':'event_hd','days':0.01}],windows,0,now)
    assert set(selected)=={'1','2'} and protected=={'0'}
    try:
        NAS({'mount':str(root),'source':'fixture'}).test()
    except OSError:
        pass
    else:
        raise AssertionError('Non-mount was accepted')
    assert not list(root.glob('.nvr-test-*'))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
    print('PASS durable queues, filters, retention, NAS and removal of only finished jobs from archive history')
