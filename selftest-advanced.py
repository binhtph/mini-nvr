"""Retention/queue failure paths with synthetic metadata and a real loopback HTTP receiver."""
from http.client import HTTPConnection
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
from nvr_features.archive_manager import backup_estimate
from nvr_features.retention import plan
from server import Handler, Server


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

    drive_page=ops.action({'action':'history','kind':'archive','destination':'drive','limit':1})
    assert drive_page['total']==1 and not drive_page['hasMore']
    assert [row['id'] for row in drive_page['jobs']]==[jobs['done']]
    nas_page=ops.action({'action':'history','kind':'archive','destination':'nas','limit':2})
    assert nas_page['total']==6 and nas_page['hasMore']
    assert {row['dest'] for row in nas_page['jobs']}=={'nas'}
    assert nas_page['jobs'][0]['state']=='running'

    ops.upload_progress[jobs['running']]=43
    drive_page=ops.action({'action':'history','kind':'archive','destination':'drive'})
    assert drive_page['archiveUploads']==[{'dest':'nas','file':'','progress':43}]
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
        assert db.execute('PRAGMA journal_mode').fetchone()[0]=='wal'
        eqp_hist=[r[3] for r in db.execute("EXPLAIN QUERY PLAN SELECT id,kind,dest,payload,state,attempts,created,digest,error FROM jobs WHERE history_hidden=0 AND state!='running' AND kind IN ('archive','archive-check','archive-delete') ORDER BY id DESC LIMIT 50 OFFSET 0")]
        eqp_clear=[r[3] for r in db.execute("EXPLAIN QUERY PLAN UPDATE jobs SET history_hidden=1 WHERE history_hidden=0 AND kind IN ('archive','archive-check','archive-delete') AND state IN ('done','cancelled','expired')")]
        assert any('USING INDEX jobs_history_' in step for step in eqp_hist), eqp_hist
        assert not any('TEMP B-TREE' in step for step in eqp_hist), eqp_hist
        assert any('USING INDEX jobs_clear_finished' in step for step in eqp_clear), eqp_clear
        original=db.execute("SELECT * FROM jobs WHERE jobkey='original-job'").fetchone()
        assert original['digest']=='fixture-digest' and original['state']=='done' and original['history_hidden']
        assert db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]==8


def test_history_paging_and_errors(root):
    root.mkdir()
    nvr=SimpleNamespace(state=root,admin_session=lambda s,req=False:True)
    ops=Advanced(nvr,None)
    nvr.advanced=ops
    nas={'kind':'nas','mount':'/fixture','source':'fixture','enabled':True,'label':'NAS fixture'}
    ops.path.write_text(json.dumps({'archives':{'nas':nas}}))
    ops.path.chmod(0o600)
    with ops.db() as db:
        for i in range(60):
            ops.enqueue(db,'archive','nas',nas,{'file':f'clip-{i}.mp4'},f'clip-{i}')
            db.execute("UPDATE jobs SET state='done' WHERE id=last_insert_rowid()")
    page1=ops.action({'action':'history','kind':'archive','limit':25,'offset':0})
    page2=ops.action({'action':'history','kind':'archive','limit':25,'offset':25})
    assert page1['total']==60 and len(page1['jobs'])==25 and page1['hasMore']
    assert len(page2['jobs'])==25 and page2['hasMore']
    assert {j['id'] for j in page1['jobs']}.isdisjoint({j['id'] for j in page2['jobs']})
    cleared=ops.action({'action':'clear-archive-history','kind':'archive','confirm':'CLEAR'})
    assert cleared['hidden']==60 and cleared['total']==0
    again=ops.action({'action':'clear-archive-history','kind':'archive','confirm':'CLEAR'})
    assert again['hidden']==0

    with Server(('127.0.0.1',0),Handler) as httpd:
        httpd.nvr=nvr
        t=threading.Thread(target=httpd.serve_forever,daemon=True)
        t.start()
        try:
            def post(body):
                c=HTTPConnection('127.0.0.1',httpd.server_port,timeout=3)
                try:
                    c.request('POST','/nvr/advanced',json.dumps(body),{
                        'Host':f'127.0.0.1:{httpd.server_port}','Origin':f'http://127.0.0.1:{httpd.server_port}',
                        'Content-Type':'application/json','X-NVR-Action':'1'})
                    r=c.getresponse()
                    return r.status,json.loads(r.read())
                finally:
                    c.close()

            with patch.object(ops,'action',side_effect=sqlite3.OperationalError('database is locked')):
                code,body=post({'action':'history','kind':'archive'})
                assert code==503 and 'SQLite lock' in body['error']
            with patch.object(ops,'action',side_effect=sqlite3.OperationalError('no such table: jobs')):
                code,body=post({'action':'history','kind':'archive'})
                assert code==500 and 'query failed' in body['error']
            with patch.object(ops,'action',side_effect=OSError('Mount unreachable')):
                code,body=post({'action':'test-archive','name':'nas'})
                assert code==409 and 'Check destination' in body['error']
        finally:
            httpd.shutdown();t.join()


def test_archive_estimate(root):
    root.mkdir()
    now = 1000000
    def clip(path, age, size, **overrides):
        return dict(path=path, start=now-age, size=size, duration=120,
                    file='fixture.mp4', playable=True, protected=False) | overrides
    clips = [
        clip('cam01', 90000, 900),
        clip('cam01', 3600, 600),
        clip('cam01hd', 3200, 900),
        clip('cam01hd', 2500, 1200),
        clip('cam01', 1900, 900, protected=True),
        clip('cam01', 1800, 900, file='fixture.ts'),
        clip('cam02', 120, 600),
    ]
    events = SimpleNamespace(intervals=lambda camera, start, end: [
        {'start': now-3300, 'end': now-2900},
        {'start': now-3270, 'end': now-3250},
        {'start': now-2380, 'end': now-2200},
    ])
    nvr = SimpleNamespace(state=root, cams=['cam01','cam02'], scan=lambda: clips,
                          snapshot=clips, events=events, storage_ok=lambda: True)
    ops = Advanced(nvr,None)
    target = {'kind':'nas','cameras':['cam01'],'types':['sd','hd'],'quotaBytes':3600}
    expected = {'days':2, 'dailyBytes':1800}
    with patch('nvr_features.advanced.time.time', return_value=now):
        assert ops.action({'action':'archive-estimate'}) == {
            'dailyBytes': {'cam01': {'sd':600, 'hd':1200, 'event_hd':900}}
        }
        ops.monitor({'archives':{'estimate':target}})
        assert ops.archive.summary[0]['backupEstimate'] == expected
        nvr.storage_ok = lambda: False
        ops.monitor({'archives':{'estimate':target}})
        assert ops.archive.summary[0]['backupEstimate'] == {'days':None, 'dailyBytes':None}

    daily = {'cam01': {'sd':600, 'hd':1200, 'event_hd':900}}
    assert backup_estimate(target, nvr.cams, daily, 1000, None) == expected
    assert backup_estimate(target, nvr.cams, daily, 1000, 350)['days'] == 0.75
    chronological = {**target, 'days':1, 'autoCleanup':True, 'deleteMode':'permanent'}
    assert backup_estimate(chronological, nvr.cams, daily, 1000, None)['days'] == 1
    assert backup_estimate({**chronological, 'autoCleanup':False}, nvr.cams, daily, 1000, None) == expected
    assert backup_estimate({**target, 'cameras':[]}, nvr.cams, daily, 1000, None)['dailyBytes'] is None
    assert backup_estimate({**target, 'quotaBytes':0}, nvr.cams, daily, 1000, None)['days'] is None


def run(root):
    test_archive_estimate(root/'archive-estimate')
    test_archive_history(root/'archive-history')
    test_history_paging_and_errors(root/'history-paging')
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
