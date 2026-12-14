"""Isolated regression for fan-out, durable jobs, catalog playback and scoped deletion."""

import contextlib
import datetime as dt
import hashlib
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlencode, urlsplit
from unittest.mock import patch

from nvr_features.advanced import Advanced
from nvr_features.archive_catalog import leased, storage_identity, store_copy
from nvr_features.archive_drive import API, FOLDER, UPLOAD, AuthorizationRequired, hold_folders
from server import Handler, Problem, Server, atomic_json


class Provider:
    def __init__(self, storage):
        self.storage = storage
        self.entered = None
        self.release = None
        self.drop = False

    def put(self, source, digest, recording):
        if self.entered:
            self.entered.set()
            assert self.release.wait(5)
        data = source.read()
        assert hashlib.sha256(data).hexdigest() == digest
        key = recording + '-' + digest
        self.storage.setdefault(key, data)
        if self.drop:
            self.drop = False
            raise ConnectionError('Simulated response loss after upload')
        return {'key':key}

    @contextlib.contextmanager
    def media(self, recording, digest, locator, start, length, size):
        data = self.storage[locator['key']]
        assert len(data) == size
        yield BytesIO(data[start:start+length])

    def delete(self, recording, digest, locator, mode):
        self.storage.pop(locator['key'], None)


def test_direct_drive_check(root):
    nvr=SimpleNamespace(state=root,cams=['cam01'],lock=threading.RLock())
    ops=Advanced(nvr,None,atomic_json)
    target={'kind':'drive','accountId':'fixture','folderId':'folder-fixture',
            'managed':True,'backup_enabled':False,'enabled':True}
    atomic_json(ops.path, {'archives':{'drive':target}})
    action={'action':'archive-check','name':'drive','confirm':'archive-check'}
    with ops.db() as db:
        ops.enqueue(db,'archive-check','drive',target,{},'scheduled')
        jobs=[tuple(row) for row in db.execute('SELECT * FROM jobs')]

    entered,release=threading.Event(),threading.Event()
    responses=[]
    def check(provider):
        assert provider.folder=='folder-fixture'
        entered.set()
        assert release.wait(5)
    # Uploads and scheduled maintenance hold this gate while doing provider I/O.
    with ops.archive.hold('drive'), patch('nvr_features.archive_drive.Drive.test',autospec=True,side_effect=check):
        worker=threading.Thread(target=lambda:responses.append(ops.action(action,'admin-fixture')))
        worker.start()
        try:
            assert entered.wait(5)
            assert ops.action(action,'admin-fixture')=={'ok':False}
        finally:
            release.set()
            worker.join(5)
    assert responses==[{'ok':True}]

    for problem in (AuthorizationRequired('private fixture payload'),OSError('private fixture payload'),None):
        with patch('nvr_features.archive_drive.Drive.test',side_effect=problem):
            assert ops.action(action,'admin-fixture')=={'ok':problem is None}
    with ops.db() as db:
        assert [tuple(row) for row in db.execute('SELECT * FROM jobs')]==jobs


def test_paused_destination_health_history(root):
    from nvr_features.archive_manager import ArchiveManager

    nvr=SimpleNamespace(state=root,cams=['cam01'],lock=threading.RLock(),
                        storage_ok=lambda:True,snapshot=[])
    ops=Advanced(nvr,None,atomic_json)
    target={'kind':'drive','accountId':'fixture','folderId':'folder-fixture',
            'managed':True,'backup_enabled':False,'enabled':True,'autoCleanup':True,
            'deleteMode':'trash','days':1}
    cfg={'archives':{'drive':target}}
    identity=storage_identity(target)
    now=time.time()
    with ops.db() as db:
        # Simulate old maintenance entries that were visible before the upgrade.
        db.execute("INSERT INTO jobs(kind,dest,state,payload,created) VALUES ('archive-check','drive','done','{}',?)",(now-86500,))
        db.execute("INSERT INTO jobs(kind,dest,state,payload,created) VALUES ('archive-check','drive','failed','{}',?)",(now-86500,))
        db.execute("INSERT INTO jobs(kind,dest,state,payload,created) VALUES ('archive-check','drive','done','{}',?)",(now,))
        db.execute("INSERT INTO jobs(kind,dest,state,payload,created) VALUES ('archive','drive','failed','{}',?)",(now,))
        db.execute("INSERT INTO jobs(kind,dest,state,payload,created) VALUES ('archive-check','drive','done','{\"test\":true}',?)",(now,))
        db.execute('''INSERT INTO archive_copies(recording,dest,identity,path,type,start,duration,size,codec,protected,digest,locator,verified_at,verification)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',('a'*32,'drive',identity,'cam01','sd',now-172800,10,1024,
                                      'h264',0,'b'*64,'{}',now,'sha256-readback'))
    ops=Advanced(nvr,None,atomic_json)
    with patch.object(ArchiveManager,'backend') as backend:
        backend.return_value.capacity.return_value={'free':1234,'writable':True}
        # The provider is intentionally not accessed by this test.
        with patch.object(ops.archive,'reconcile'), patch.object(ops,'archive_estimate',return_value={'dailyBytes':{}}):
            ops.monitor(cfg)
            with patch('nvr_features.archive_manager.time.time',return_value=now+600):
                ops.monitor(cfg)
            with ops.db() as db:
                assert db.execute("SELECT COUNT(*) FROM jobs WHERE kind='archive-check' AND state='queued'").fetchone()[0]==1
                assert db.execute("SELECT COUNT(*) FROM jobs WHERE kind='archive-check' AND created<?",(now-86400,)).fetchone()[0]==0
                assert db.execute("SELECT state FROM jobs WHERE kind='archive-delete'").fetchone()[0]=='queued'
            # The health worker may be scheduled before or after retention.
            with patch.object(ops,'delete_archive_copy') as cleanup:
                assert ops.process(cfg,'archive')
                assert ops.process(cfg,'archive')
                cleanup.assert_called_once()
        backend.return_value.capacity.assert_called_once_with()
        backend.return_value.test.assert_not_called()
    result=ops.action({'action':'history','kind':'archive'})
    assert result['counts']=={'all':3,'queued':0,'failed':1,'done':2}
    assert sum(job['kind']=='archive-check' for job in result['jobs'])==1  # explicit manual check
    with ops.db() as db:
        assert json.loads(db.execute('SELECT value FROM observed WHERE name=?',
                                     ('archive-capacity/drive/'+identity,)).fetchone()[0])['free']==1234
    print('PASS paused upload keeps capacity and retention active, with no automatic probes in task history')


def test_history_totals(root):
    ops=Advanced(SimpleNamespace(state=root,cams=['cam01'],lock=threading.RLock()),None,atomic_json)
    with ops.db() as db:
        jobs=[('archive','drive','failed',0)]
        jobs.extend([('archive','drive','done',0)]*2645)
        jobs.extend([
            ('archive-delete','drive','done',0),('archive','drive','running',0),
            ('archive','drive','paused',0),('archive','drive','done',1),
            ('archive','nas','done',0),('notify','drive','done',0),
        ])
        db.executemany("INSERT INTO jobs(kind,dest,state,history_hidden,payload) VALUES (?,?,?,?,'{}')",jobs)
    query={'action':'history','kind':'archive','destination':'drive','limit':50}
    first=ops.action(query)
    assert first['counts']=={'all':2649,'queued':1,'failed':1,'done':2646}
    assert first['total']==2649 and first['hasMore'] and len(first['jobs'])==50
    assert first['jobs'][0]['state']=='running'
    second=ops.action({**query,'offset':50})
    assert second['counts']==first['counts'] and len(second['jobs'])==50
    assert not ({job['id'] for job in first['jobs']} & {job['id'] for job in second['jobs']})
    failures=ops.action({**query,'jobFilter':'failed'})
    assert failures['counts']==first['counts'] and failures['total']==1 and not failures['hasMore']
    assert [job['id'] for job in failures['jobs']]==[1]
    completed=ops.action({**query,'jobFilter':'done','offset':2600})
    assert completed['total']==2646 and len(completed['jobs'])==46 and not completed['hasMore']
    assert ops.action({**query,'destination':'nas'})['counts']=={'all':1,'queued':0,'failed':0,'done':1}
    print('PASS 2,649 archive jobs, global tab counts and server-side pagination per destination')


def test_retry_and_copy_history(root):
    now=time.time()
    original=root/'payload.mp4'
    original.write_bytes(b'synthetic clip')
    row={'id':'a'*32,'path':'cam01','file':original.name,'size':original.stat().st_size,
         'mtime_ns':original.stat().st_mtime_ns,'start':now-300,'mtime':now-300,
         'duration':2,'protected':False,'playable':True}
    nvr=SimpleNamespace(state=root,cams=['cam01'],lock=threading.RLock(),
                        cleanup_lock=contextlib.nullcontext, guard=lambda:None,
                        find=lambda _:row, probe=lambda _: (2,'h264',None),
                        open_record=lambda _:original.open('rb'))
    ops=Advanced(nvr,None,atomic_json)
    names={'drive':{'kind':'drive','accountId':'fixture','folderId':'folder','managed':True,'backup_enabled':True},
           'nas':{'kind':'nas','mount':'/mnt/fixture','source':'fixture','managed':True,'backup_enabled':True}}
    cfg={'archives':names}
    atomic_json(ops.path,cfg)
    provider=Provider({})

    def seed_failed(name,clip,error='OSError'):
        with ops.db() as db:
            ops.enqueue_archive(db,name,names[name],clip,'sd')
            job_id=db.execute('SELECT last_insert_rowid()').fetchone()[0]
            db.execute("UPDATE jobs SET state='failed',error=?,attempts=6,due=?,created=? WHERE id=?",
                       (error,now-1,now-3*86400,job_id))
            return job_id

    def job(job_id):
        with ops.db() as db:
            return db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()

    recovery=seed_failed('drive',row)
    with patch.object(ops.archive,'backend',return_value=provider):
        assert ops.process(cfg,'archive','cloud')
    assert job(recovery)['state']=='done' and len(provider.storage)==1
    with ops.db() as db:
        assert ops.delete_archive_history(db,automatic=True)==0
    assert job(recovery)['state']=='done'  # old history stays when the file is present
    with patch.object(provider,'media',side_effect=OSError('Temporary transport failure')):
        ops.archive.reconcile(provider,'drive',names['drive'])
    assert job(recovery)['state']=='done'

    older=dict(row,id='b'*32,start=now-3*86400)
    names['drive']['quotaBytes']=row['size']
    atomic_json(ops.path,cfg)
    outside=seed_failed('drive',older)
    with patch.object(nvr,'find',return_value=older), patch.object(ops.archive,'backend',return_value=provider):
        assert ops.process(cfg,'archive','cloud')
    assert job(outside)['state']=='expired' and len(provider.storage)==1

    newer=dict(row,id='c'*32,start=now-200)
    wait_for_quota=seed_failed('drive',newer)
    with patch.object(nvr,'find',return_value=newer), patch.object(ops.archive,'backend',return_value=provider):
        assert ops.process(cfg,'archive','cloud')
        assert job(wait_for_quota)['state']=='failed' and job(wait_for_quota)['due']>now
        assert not ops.process(cfg,'archive','cloud')
    with patch.object(provider,'media',side_effect=FileNotFoundError):
        ops.archive.reconcile(provider,'drive',names['drive'])
    assert job(recovery) is None
    with ops.db() as db:
        assert db.execute("SELECT availability FROM archive_copies WHERE recording=?",(row['id'],)).fetchone()[0]=='missing'
        db.execute("UPDATE jobs SET due=? WHERE id=?",(now-1,wait_for_quota))
    with patch.object(nvr,'find',return_value=newer), patch.object(ops.archive,'backend',return_value=provider):
        assert ops.process(cfg,'archive','cloud')
    assert job(wait_for_quota)['state']=='done'

    absent=seed_failed('nas',dict(row,id='d'*32))
    with patch.object(ops.archive,'backend',return_value=provider):
        with patch.object(nvr,'guard',side_effect=Problem('Mount error',409)):
            assert ops.process(cfg,'archive','mounted')
        assert job(absent)['state']=='failed'
        with ops.db() as db:
            db.execute('UPDATE jobs SET due=? WHERE id=?',(now-1,absent))
        with patch.object(nvr,'find',side_effect=Problem('Clip missing',404)):
            assert ops.process(cfg,'archive','mounted')
    assert job(absent)['state']=='expired'

    names['nas']['days']=2
    aged=seed_failed('nas',dict(row,id='e'*32,start=now-3*86400),'AuthorizationRequired')
    auth=seed_failed('nas',dict(row,id='f'*32),'AuthorizationRequired')
    max_job_id=auth
    with ops.db() as db:
        ops.expire_archive_uploads(db,cfg,now)
        assert ops.delete_archive_history(db,automatic=True)==3
        assert db.execute("SELECT COUNT(*) FROM archive_copies").fetchone()[0]==2
        ops.enqueue_archive(db,'nas',names['nas'],older,'sd')
        assert db.execute('SELECT MAX(id) FROM jobs').fetchone()[0]>max_job_id
        ops.enqueue_archive(db,'drive',dict(names['drive'],required=True),older,'sd')
        assert db.execute("SELECT state FROM jobs WHERE id=?",(outside,)).fetchone()[0]=='queued'
    assert job(aged) is None and job(absent) is None
    assert job(auth)['state']=='failed'
    assert ops.action({'action':'retry','kind':'archive','id':auth})['jobs']
    assert job(auth)['state']=='queued'


def test_oauth(root):
    nvr=SimpleNamespace(state=root,cams=['cam01'],lock=threading.RLock())
    ops=Advanced(nvr,None,atomic_json)
    original={'kind':'drive','label':'Test Drive','clientId':'fixture.apps.googleusercontent.com',
              'clientSecret':'client-fixture','redirectUri':'https://nvr.example.invalid/gateway/nvr/archive/oauth'}
    ingress='https://ha.example.invalid/api/hassio_ingress/fixture/nvr/archive/oauth'

    class FakeFlow:
        code_verifier='fixture-verifier'
        credentials=SimpleNamespace(token='access-fixture',refresh_token='refresh-fixture')

        def authorization_url(self,**params):
            return 'https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(params),params['state']

        def fetch_token(self,code,timeout):
            assert code=='once' and timeout==20

    folders={}
    create_calls=[]
    allocations=[]

    @contextlib.contextmanager
    def drive_request(drive,method,url,*,token,**options):
        assert token=='access-fixture'
        if method=='GET' and url==API+'/files/generateIds':
            allocations.append('folder123')
            yield SimpleNamespace(json=lambda:{'ids':['folder123']})
        elif method=='POST' and url==API+'/files':
            folder=options['json']
            assert folder=={'id':'folder123','name':'Mini NVR - Test Drive','mimeType':FOLDER}
            create_calls.append(folder['id'])
            if folder['id'] not in folders:
                folders[folder['id']]={**folder,'capabilities':{'canAddChildren':True}}
                raise ConnectionError('Simulated response loss after creating the folder')
            assert 409 in options['expected']
            yield SimpleNamespace(status_code=409)
        else:
            assert method=='GET' and url==API+'/files/folder123'
            if not folders:
                raise FileNotFoundError('Fixture folder missing or inaccessible')
            yield SimpleNamespace(json=lambda:folders['folder123'])

    def authorize(active_session=lambda session:session=='active-session'):
        grant=ops.archive.oauth_start(name,'active-session')
        state=parse_qs(urlsplit(grant['authorizationUrl']).query)['state'][0]
        ops.archive.oauth_finish(state,'once',grant['_oauthCookie'],active_session)

    with patch('nvr_features.archive_manager.provider_kinds',return_value=['drive']), \
         patch('nvr_features.archive_drive.oauth_flow',return_value=FakeFlow()), \
         patch('nvr_features.archive_drive.Drive.account',return_value={'user':{'permissionId':'lab','emailAddress':'fixture@example.invalid'}}), \
         patch('nvr_features.archive_drive.Drive.request',autospec=True,side_effect=drive_request):
        try:
            ops.archive.save_target('',dict(original,redirectUri=ingress))
        except ValueError as error:
            assert 'Home Assistant Drive callback page' in str(error)
        else:
            raise AssertionError('Saved an HA Ingress callback')
        name=ops.archive.save_target('',original)['id']
        try:
            authorize(lambda session:False)
        except ValueError:
            pass
        else:
            raise AssertionError('OAuth completed after Admin logout')
        assert not create_calls
        try:
            authorize()
        except ConnectionError:
            pass
        else:
            raise AssertionError('Expected the folder creation response to be lost')
        assert not ops.config()['archives'][name]['folderId']
        ops=Advanced(nvr,None,atomic_json)
        authorize()
        assert allocations==['folder123'] and create_calls==['folder123','folder123'] and len(folders)==1

        target=ops.config()['archives'][name]
        assert target['accountId']=='lab' and target['folderId']=='folder123' and not target['disconnected']
        identity=storage_identity(target)
        assert ops.archive.secrets()[target['credentialRef']]['refreshToken']=='refresh-fixture'
        assert 'refresh-fixture' not in json.dumps(ops.archive.list_settings())
        assert 'client-fixture' not in ops.path.read_text()
        assert not target['backup_enabled']
        ops.archive.change_state(name,'archive-resume')
        # A callback saved by v2.9.9 remains editable and retains its verified copies.
        cfg=ops.config()
        cfg['archives'][name]['redirectUri']=ingress
        ops.save(ops.path,cfg)
        try:
            authorize()
        except ValueError as error:
            assert 'Home Assistant Drive callback page' in str(error)
        else:
            raise AssertionError('Started OAuth against a saved HA Ingress callback')
        assert not ops.archive.flows
        ops.archive.save_target(name,dict(original,clientSecret='',redirectUri=ingress))
        ops.archive.save_target(name,dict(original,clientSecret='',folderId=''))
        target=ops.config()['archives'][name]
        assert target['redirectUri']==original['redirectUri']
        assert target['backup_enabled']
        assert storage_identity(target)==identity and target['folderId']=='folder123'
        assert ops.archive.secrets()[target['credentialRef']]['refreshToken']=='refresh-fixture'
        ops.archive.change_state(name,'archive-disconnect')
        assert ops.config()['archives'][name]['disconnected']
        assert 'refreshToken' not in ops.archive.secrets()[target['credentialRef']]
        authorize()
        assert storage_identity(ops.config()['archives'][name])==identity
        relay_uri='https://ha.example.invalid/local/mini-nvr-drive-oauth.html'
        ops.archive.save_target(name,dict(original,clientSecret='',redirectUri=relay_uri))
        grant=ops.archive.oauth_start(name,'active-session')
        state=parse_qs(urlsplit(grant['authorizationUrl']).query)['state'][0]
        nvr.advanced=ops
        nvr.admin_session=lambda session:session in ('active-session','another-admin')
        with Server(('127.0.0.1',0),Handler) as httpd:
            httpd.nvr=nvr
            worker=threading.Thread(target=httpd.serve_forever,daemon=True)
            worker.start()
            try:
                def finish(session,origin='https://ha.example.invalid',browser=grant['_oauthCookie']):
                    conn=HTTPConnection('127.0.0.1',httpd.server_port,timeout=3)
                    try:
                        conn.request('POST','/nvr/archive/oauth',json.dumps({'state':state,'code':'once'}),{
                            'Host':'ha.example.invalid','Origin':origin,'Content-Type':'application/json',
                            'X-NVR-Action':'1','Cookie':f'nvr_admin={session}; nvr_archive_oauth={browser}',
                        })
                        response=conn.getresponse()
                        response.read()
                        return response.status
                    finally:
                        conn.close()

                assert finish('active-session',origin='https://other.example.invalid')==403
                assert finish('logged-out')==403
                assert finish('another-admin')==400
                assert finish('active-session',browser='different-browser')==400
                assert finish('active-session')==200
                assert finish('active-session')==400
            finally:
                httpd.shutdown()
                worker.join()
        assert storage_identity(ops.config()['archives'][name])==identity
        ops.archive.save_target(name,dict(original,clientSecret=''))
        folders.clear()
        try:
            authorize()
        except FileNotFoundError:
            pass
        else:
            raise AssertionError('Reconnect ignored the missing linked folder')
        assert create_calls==['folder123','folder123']
        assert ops.config()['archives'][name]['folderId']=='folder123'
        ops.archive.save_target(name,dict(original,clientSecret='',folderId='folder456'))
        replacement=ops.config()['archives'][name]
        assert replacement['folderId']=='folder456' and replacement['disconnected']


def test_drive_stream_folders(root):
    tz=dt.timezone(dt.timedelta(hours=7))
    nvr=SimpleNamespace(state=root,cams=['cam01','cam02'],lock=threading.RLock(),tz=tz)
    ops=Advanced(nvr,None,atomic_json)
    name='1'*32
    target={'kind':'drive','managed':True,'folderId':'root-fixture','accountId':'account-fixture','autoCleanup':True,'deleteMode':'permanent'}
    namespace=name+'-'+storage_identity(target)
    data=b'isolated Drive upload fixture'
    digest=hashlib.sha256(data).hexdigest()
    files={}
    uploads={}
    created_folders=[]
    deleted_ids=[]
    trashed_ids=[]
    allocated=0
    fail_delete_for=set()
    fail_list_for=set()
    incomplete_list_for=set()

    @contextlib.contextmanager
    def request(drive,method,url,**options):
        nonlocal allocated
        key=url.rsplit('/',1)[-1]
        if method=='GET' and url==API+'/files/generateIds':
            allocated+=1
            yield SimpleNamespace(json=lambda:{'ids':[f'item-{allocated}']})
        elif method=='POST' and url==API+'/files':
            folder=options['json']
            assert folder['mimeType']==FOLDER
            metadata=folder['appProperties']
            parent_id=folder['parents'][0]
            if 'nvr_day' in metadata:
                parent=files[parent_id]
                assert metadata=={**parent['appProperties'],'nvr_day':folder['name']}
            elif 'nvr_month' in metadata and 'nvr_year' in metadata:
                parent=files[parent_id]
                assert metadata=={**parent['appProperties'],'nvr_month':folder['name']}
            elif 'nvr_year' in metadata:
                parent=files[parent_id]
                assert parent['parents']==[target['folderId']]
                assert metadata=={'nvr_namespace':namespace,'nvr_camera':parent['name'],'nvr_year':folder['name']}
            elif 'nvr_camera' in metadata:
                assert parent_id==target['folderId']
                assert metadata=={'nvr_namespace':namespace,'nvr_camera':folder['name']}
            elif 'nvr_month' in metadata:
                parent=files[parent_id]
                assert parent['parents']==[target['folderId']]
                assert metadata=={**parent['appProperties'],'nvr_month':folder['name']}
            else:
                assert parent_id==target['folderId']
                assert metadata=={'nvr_namespace':namespace,'nvr_stream':folder['name']}
            assert folder['id'] not in files
            created_folders.append(folder['name'])
            files[folder['id']]={**folder,'capabilities':{'canAddChildren':True}}
            if len(created_folders)==1:
                raise ConnectionError('Simulated response loss after folder creation')
            yield SimpleNamespace(status_code=200,json=lambda:folder)
        elif method=='POST' and url==UPLOAD:
            item=options['json']
            assert item['id'] not in files
            uploads[item['id']]=item
            yield SimpleNamespace(headers={'Location':UPLOAD+'/'+item['id']})
        elif method=='PUT' and url.startswith(UPLOAD+'/'):
            assert options['data']==data
            item=uploads.pop(key)
            files[key]={**item,'size':str(len(data)),'sha256Checksum':digest}
            yield SimpleNamespace(status_code=200,headers={})
        elif method=='GET' and url==API+'/files':
            q=options['params']['q']
            parent_id=q.split("'")[1]
            if parent_id in fail_list_for:
                raise OSError('Drive HTTP 403')
            children=[{'id':fid} for fid,f in files.items()
                      if (f.get('parents') or [])==[parent_id] and not f.get('trashed')]
            resp={'files':children[:1]}
            if parent_id in incomplete_list_for:
                resp['nextPageToken']='more-token'
            yield SimpleNamespace(json=lambda:resp)
        elif method=='GET' and url.startswith(API+'/files/'):
            if key not in files:
                raise FileNotFoundError('Fixture does not exist')
            if options['params'].get('alt')=='media':
                if 'Range' in options.get('headers',{}):
                    assert options['headers']['Range']=='bytes=2-9'
                    yield SimpleNamespace(headers={'Content-Range':f'bytes 2-9/{len(data)}'},raw=BytesIO(data[2:10]))
                else:
                    yield SimpleNamespace(raw=BytesIO(data))
            else:
                yield SimpleNamespace(json=lambda:files[key])
        elif method=='PATCH' and url.startswith(API+'/files/'):
            if key in fail_delete_for:
                raise OSError('Drive HTTP 403')
            if options['json'].get('trashed'):
                files[key]['trashed']=True
                trashed_ids.append(key)
            yield SimpleNamespace(json=lambda:files[key])
        elif method=='DELETE' and url.startswith(API+'/files/'):
            if key in fail_delete_for:
                raise OSError('Drive HTTP 403')
            del files[key]
            deleted_ids.append(key)
            yield SimpleNamespace(status_code=204)
        else:
            raise AssertionError(f'Unexpected Drive fixture operation {method} {url}')

    progress=[]
    def upload(job_id,path,recording,file='',start=None,clip_type=None):
        p={'path':path,'file':file}
        if start is not None:
            p['start']=start
        if clip_type is not None:
            p['type']=clip_type
        job={'kind':'archive','id':job_id,'payload':json.dumps(p)}
        drive=ops.archive.backend(name,target,job)
        drive.progress=progress.append
        return drive.put(BytesIO(data),digest,recording)

    def chain(locator):
        parts=[]
        cur=files[locator['key']]
        parts.append(cur['name'])
        while cur.get('parents') and cur['parents'][0]!=target['folderId']:
            cur=files[cur['parents'][0]]
            parts.append(cur['name'])
        return '/'.join(reversed(parts))

    with patch('nvr_features.archive_drive.Drive.request',autospec=True,side_effect=request):
        # Legacy root clip and legacy v2.9.11 stream/month clips remain readable & deletable.
        legacy_id='legacy-file'
        legacy_recording='f'*32
        files[legacy_id]={'id':legacy_id,'name':'legacy.mp4','parents':[target['folderId']],'size':str(len(data)),
                          'sha256Checksum':digest,'appProperties':{
                              'nvr_namespace':namespace,'nvr_recording':legacy_recording}}
        ops.archive.reserve_drive_id('archive-drive-id/1',lambda:legacy_id)
        assert upload(1,'cam01',legacy_recording)=={'key':legacy_id} and not created_folders
        legacy_stream_folder='legacy-stream-cam01hd'
        files[legacy_stream_folder]={'id':legacy_stream_folder,'name':'cam01hd','mimeType':FOLDER,
                                     'parents':[target['folderId']],'capabilities':{'canAddChildren':True},
                                     'appProperties':{'nvr_namespace':namespace,'nvr_stream':'cam01hd'}}
        legacy_month_folder='legacy-month-202611'
        files[legacy_month_folder]={'id':legacy_month_folder,'name':'2026-11','mimeType':FOLDER,
                                    'parents':[legacy_stream_folder],'capabilities':{'canAddChildren':True},
                                    'appProperties':{'nvr_namespace':namespace,'nvr_stream':'cam01hd','nvr_month':'2026-11'}}
        legacy_month_clip='legacy-month-clip'
        files[legacy_month_clip]={'id':legacy_month_clip,'name':'old-hash.mp4','parents':[legacy_month_folder],
                                  'size':str(len(data)),'sha256Checksum':digest,
                                  'appProperties':{'nvr_namespace':namespace,'nvr_recording':'e'*32,'nvr_stream':'cam01hd','nvr_month':'2026-11'}}

        # New date layout: retry after lost folder creation response.
        try:
            upload(2,'cam01','a'*32,'2026-12-01_23-59-59-000000_+0700.mp4',
                   dt.datetime(2026,12,1,23,59,59,tzinfo=tz).timestamp(),'sd')
        except ConnectionError:
            pass
        else:
            raise AssertionError('Expected the first folder creation response to be lost')
        ops=Advanced(nvr,None,atomic_json)
        t_dec01=dt.datetime(2026,12,1,23,59,59,tzinfo=tz).timestamp()
        t_dec02=dt.datetime(2026,12,2,0,0,1,tzinfo=tz).timestamp()
        first=upload(2,'cam01','a'*32,'2026-12-01_23-59-59-000000_+0700.mp4',t_dec01,'sd')
        assert upload(2,'cam01','a'*32,'2026-12-01_23-59-59-000000_+0700.mp4',t_dec01,'sd')==first
        # Same local basename on SD, HD and EVENT HD in cam01/2026/12/01 without overwriting!
        same_hd=upload(3,'cam01hd','b'*32,'2026-12-01_23-59-59-000000_+0700.mp4',t_dec01,'hd')
        same_ev=upload(4,'cam01hd','c'*32,'2026-12-01_23-59-59-000000_+0700.mp4',t_dec01,'event_hd')
        next_day=upload(5,'cam01','d'*32,'2026-12-02_00-00-01-000000_+0700.mp4',t_dec02,'sd')
        cam2_day=upload(6,'cam02','9'*32,'2026-12-01_00-05-00-000000_+0700.mp4',t_dec01,'sd')
        assert chain(first)=='cam01/2026/12/01/2026-12-01_23-59-59-000000_+0700.mp4'
        assert chain(same_hd)=='cam01/2026/12/01/2026-12-01_23-59-59-000000_+0700.mp4'
        assert chain(same_ev)=='cam01/2026/12/01/2026-12-01_23-59-59-000000_+0700.mp4'
        assert len({first['key'],same_hd['key'],same_ev['key']})==3
        assert chain(next_day)=='cam01/2026/12/02/2026-12-02_00-00-01-000000_+0700.mp4'
        assert chain(cam2_day)=='cam02/2026/12/01/2026-12-01_00-05-00-000000_+0700.mp4'
        assert progress[-1]==len(data)

        reader=ops.archive.backend(name,target)
        for recording,locator in ((legacy_recording,{'key':legacy_id}),('e'*32,{'key':legacy_month_clip}),('a'*32,first),('b'*32,same_hd),('c'*32,same_ev)):
            with reader.media(recording,digest,locator,2,8,len(data)) as stream:
                assert stream.read()==data[2:10]

        # Empty-folder pruning safety checks:
        day_01_id=files[first['key']]['parents'][0]
        month_12_id=files[day_01_id]['parents'][0]
        year_2026_id=files[month_12_id]['parents'][0]
        cam01_id=files[year_2026_id]['parents'][0]
        day_02_id=files[next_day['key']]['parents'][0]

        # 1. Relocated folder rejected on clip delete.
        files[cam01_id]['parents']=['unrelated-folder']
        try:
            reader.delete('a'*32,digest,first,'permanent',prune_empty=True)
        except OSError:
            pass
        else:
            raise AssertionError('Archive deletion accepted a relocated ancestor folder')
        files[cam01_id]['parents']=[target['folderId']]

        # 2. Delete 2 of 3 clips in 2026/12/01 -> folder still non-empty -> preserved.
        reader.delete('a'*32,digest,first,'permanent',prune_empty=True)
        reader.delete('b'*32,digest,same_hd,'permanent',prune_empty=True)
        assert day_01_id in files and cam01_id in files

        # 3. Active upload lock protects day_01_id from pruning when deleting the 3rd clip.
        with hold_folders([day_01_id]):
            reader.delete('c'*32,digest,same_ev,'permanent',prune_empty=True)
        assert same_ev['key'] not in files and day_01_id in files

        # 4. Incomplete listing (nextPageToken) prevents pruning.
        same_ev2=upload(7,'cam01hd','7'*32,'2026-12-01_23-59-59-000000_+0700.mp4',t_dec01,'event_hd')
        incomplete_list_for.add(day_01_id)
        reader.delete('7'*32,digest,same_ev2,'permanent',prune_empty=True)
        assert day_01_id in files
        incomplete_list_for.clear()

        # 5. API permission error during prune skips gracefully without failing clip deletion.
        same_ev3=upload(8,'cam01hd','6'*32,'2026-12-01_23-59-59-000000_+0700.mp4',t_dec01,'event_hd')
        fail_list_for.add(day_01_id)
        reader.delete('6'*32,digest,same_ev3,'permanent',prune_empty=True)
        assert same_ev3['key'] not in files and day_01_id in files
        fail_list_for.clear()

        # 6. User file inside day_01_id blocks pruning; removing user file allows pruning day_01_id up to month_12_id (stops because day_02_id exists).
        files['user-note']={'id':'user-note','name':'keep.txt','parents':[day_01_id]}
        same_ev4=upload(9,'cam01hd','5'*32,'2026-12-01_23-59-59-000000_+0700.mp4',t_dec01,'event_hd')
        reader.delete('5'*32,digest,same_ev4,'permanent',prune_empty=True)
        assert day_01_id in files and 'user-note' in files
        del files['user-note']

        # Now day_01_id is empty, while month_12_id still holds day_02_id.
        same_ev5=upload(10,'cam01hd','4'*32,'2026-12-01_23-59-59-000000_+0700.mp4',t_dec01,'event_hd')
        reader.delete('4'*32,digest,same_ev5,'permanent',prune_empty=True)
        assert day_01_id not in files and month_12_id in files and day_02_id in files

        # 7. Deleting day_02's last clip prunes day_02 -> month_12 -> year_2026 -> cam01 (never root!).
        reader.delete('d'*32,digest,next_day,'permanent',prune_empty=True)
        assert not any(fid in files for fid in (day_02_id,month_12_id,year_2026_id,cam01_id))
        assert legacy_id in files

        # 8. Trash mode moves empty folders to trash (never permanent DELETE) and next upload recreates tree cleanly!
        cam2_day_id=files[cam2_day['key']]['parents'][0]
        cam2_month_id=files[cam2_day_id]['parents'][0]
        cam2_year_id=files[cam2_month_id]['parents'][0]
        cam2_id=files[cam2_year_id]['parents'][0]
        deleted_before=len(deleted_ids)
        reader.delete('9'*32,digest,cam2_day,'trash',prune_empty=True)
        assert len(deleted_ids)==deleted_before
        assert all(files[fid].get('trashed') for fid in (cam2_day['key'],cam2_day_id,cam2_month_id,cam2_year_id,cam2_id))
        # Next upload after full prune recreates fresh non-trashed folders!
        recreated=upload(11,'cam02','3'*32,'2026-12-01_01-00-00-000000_+0700.mp4',t_dec01,'sd')
        assert chain(recreated)=='cam02/2026/12/01/2026-12-01_01-00-00-000000_+0700.mp4'
        assert not files[files[recreated['key']]['parents'][0]].get('trashed')
        # Repeated prune call on already-missing item is a safe no-op.
        reader.delete('missing'*4 + '0000',digest,{'key':'nonexistent'},'permanent',prune_empty=True)


def test_orphan_jobs_and_removal(root):
    nvr=SimpleNamespace(state=root,cams=['cam01'],lock=threading.RLock(),cleanup_lock=contextlib.nullcontext,
                        storage_ok=lambda:True,snapshot=[],events=SimpleNamespace(intervals=lambda *a:[]),
                        guard=lambda:None,find=lambda _:None,probe=lambda _:(2,'h264',None),open_record=lambda _:None)
    ops=Advanced(nvr,lambda *_: {'items':[]},atomic_json)
    d_remove={'kind':'nas','label':'SameLabel','mount':'/mnt/lab1','source':'s1:/a','backup_enabled':True}
    d_keep={'kind':'nas','label':'KeepLabel','mount':'/mnt/lab2','source':'s2:/b','backup_enabled':True}
    id_remove=ops.archive.save_target('',d_remove)['id']
    id_keep=ops.archive.save_target('',d_keep)['id']
    cfg=ops.config()
    row={'id':'1'*32,'path':'cam01','file':'2026-12-01_00-00-00.mp4','start':1796083200,'size':1024}
    with ops.db() as db:
        ops.enqueue_archive(db,id_remove,cfg['archives'][id_remove],row,'sd')
        ops.enqueue_archive(db,id_keep,cfg['archives'][id_keep],row,'sd')
    # Controlled race: worker claims job in ops.process(), then Admin removes destination before deliver() acquires hold().
    entered,release=threading.Event(),threading.Event()
    real_deliver=ops.deliver
    def raced_deliver(job,c):
        if job['dest']==id_remove:
            entered.set()
            assert release.wait(3)
        return real_deliver(job,c)
    with patch.object(ops,'deliver',side_effect=raced_deliver):
        worker=threading.Thread(target=ops.process,args=(cfg,'archive'))
        worker.start()
        assert entered.wait(3)
        ops.archive.change_state(id_remove,'archive-remove')
        release.set()
        worker.join(3)
    with ops.db() as db:
        assert db.execute("SELECT state,error FROM jobs WHERE dest=?",(id_remove,)).fetchone()[:]==('cancelled','DestinationRemoved')

    # Paused & disconnected keep queue on valid destination; re-added destination does not adopt old jobs.
    ops.archive.change_state(id_keep,'archive-pause')
    id_readded=ops.archive.save_target('',d_remove)['id']
    assert id_readded!=id_remove
    assert not ops.process(ops.config(),'archive')
    ops.archive.change_state(id_keep,'archive-disconnect')
    with ops.db() as db:
        assert db.execute("SELECT state FROM jobs WHERE dest=?",(id_keep,)).fetchone()[0]=='queued'
        # Seed pre-existing stuck queued jobs for a removed destination + an archive copy proof.
        ops.enqueue(db,'archive','legacy-gone',{'mount':'/x','source':'y'},{'path':'cam01','file':'stuck.mp4'},'stuck-1')
        ops.enqueue(db,'archive','legacy-gone',{'mount':'/x','source':'y'},{'path':'cam01','file':'stuck2.mp4'},'stuck-2')
        db.execute("INSERT INTO archive_copies(recording,dest,identity,path,type,start,duration,size,codec,protected,digest,locator,verified_at,verification) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   ('2'*32,id_keep,storage_identity(cfg['archives'][id_keep]),'cam01','sd',1796083200,10,1024,'h264',0,'a'*64,'{"key":"k"}',1796083210,'sha256-readback'))

    preview=ops.archive.action({'action':'archive-orphan-preview','kind':'archive'},'admin-sess')
    assert preview['total']==2 and preview['destinations']==[{'dest':'legacy-gone','count':2}]
    cancelled=ops.archive.action({'action':'archive-orphan-cancel','kind':'archive','token':preview['token'],'confirm':'CANCEL ORPHANS'},'admin-sess')
    assert cancelled['cancelled']==2 and cancelled['destinations']==['legacy-gone']
    # Valid destination's queued job & archive_copies are untouched; second preview shows 0.
    assert ops.archive.action({'action':'archive-orphan-preview','kind':'archive'},'admin-sess')['total']==0
    with ops.db() as db:
        assert db.execute("SELECT state FROM jobs WHERE dest=?",(id_keep,)).fetchone()[0]=='queued'
        assert db.execute("SELECT COUNT(*) FROM archive_copies").fetchone()[0]==1
    cleared=ops.action({'action':'clear-archive-history','kind':'archive','confirm':'CLEAR'})
    assert cleared['deleted']==3  # 1 from race + 2 from orphan cancel
    with ops.db() as db:
        assert db.execute("SELECT COUNT(*) FROM jobs WHERE dest='legacy-gone'").fetchone()[0]==0
    # archive-disable stops backup, cancels & hides all jobs and clears delivery logs for that destination.
    ops.archive.change_state(id_keep,'archive-disable')
    with ops.db() as db:
        assert db.execute("SELECT state,history_hidden FROM jobs WHERE dest=?",(id_keep,)).fetchone()[:]==('cancelled',1)
        assert db.execute("SELECT COUNT(*) FROM jobs WHERE dest=? AND history_hidden=0",(id_keep,)).fetchone()[0]==0
        assert db.execute("SELECT COUNT(*) FROM archive_copies").fetchone()[0]==1


def test(root):
    clip = root/'sample.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=160x96:r=12',
                    '-t','2','-c:v','libx264','-threads','1',str(clip)],check=True)
    stamp=clip.stat()
    now=time.time()
    row={'id':'a'*32,'path':'cam01','file':clip.name,'size':stamp.st_size,'mtime_ns':stamp.st_mtime_ns,
         'start':now-1000,'mtime':now-950,'duration':2,'protected':False,'playable':True}
    nvr=SimpleNamespace(state=root,cams=['cam01'],lock=threading.RLock(),cleanup_lock=contextlib.nullcontext,
                        guard=lambda:None,find=lambda _:row,probe=lambda _: (2,'h264',None),open_record=lambda _:clip.open('rb'))
    nas,drive,s3=('1'*32,'2'*32,'3'*32)
    shared={'enabled':True,'managed':True,'backup_enabled':True}
    names={nas:dict(shared,kind='nas',mount='/mnt/lab',source='fixture'),
           drive:dict(shared,kind='drive',accountId='fixture',folderId='folder'),
           s3:dict(shared,kind='s3',endpoint='https://s3.example.invalid',bucket='fixture')}
    cfg={'archives':names}
    ops=Advanced(nvr,lambda path:{'items':[]},atomic_json)
    with sqlite3.connect(ops.db_path) as db:
        db.execute("""CREATE TABLE jobs(id INTEGER PRIMARY KEY,jobkey TEXT UNIQUE,kind TEXT,dest TEXT,endpoint TEXT,
                   payload TEXT,state TEXT DEFAULT 'queued',attempts INTEGER DEFAULT 0,due REAL DEFAULT 0,
                   created REAL,digest TEXT,error TEXT)""")
        db.execute("INSERT INTO jobs(jobkey,kind,dest,state) VALUES ('legacy','archive','old','done')")
    atomic_json(ops.path,cfg)
    with ops.pin(row):
        assert leased(ops.db_path,row['id'])
    assert not leased(ops.db_path,row['id'])
    assert storage_identity(names[s3])==storage_identity(dict(names[s3],label='renamed',secretKey='rotated',days=2))
    assert storage_identity(names[s3])!=storage_identity(dict(names[s3],bucket='different'))
    with ops.db() as db:
        assert db.execute('SELECT state FROM jobs WHERE jobkey=\'legacy\'').fetchone()[0]=='done'
        assert db.execute('SELECT version FROM archive_schema').fetchone()[0]==1
        for name,target in names.items():
            ops.enqueue_archive(db,name,target,row,'sd')
    providers={key:Provider({}) for key in names}
    providers[nas].entered=threading.Event();providers[nas].release=threading.Event()
    providers[drive].drop=True
    with patch.object(ops.archive,'backend',side_effect=lambda name,*_:providers[name]):
        worker=threading.Thread(target=ops.process,args=(cfg,'archive','mounted'))
        worker.start()
        assert providers[nas].entered.wait(3)
        try:
            assert ops.process(cfg,'archive','cloud')  # Drive commits, then its response is lost.
            assert ops.process(cfg,'archive','cloud')  # S3 progresses despite NAS and the Drive retry.
            with ops.db() as db:
                assert db.execute('SELECT COUNT(*) FROM archive_copies').fetchone()[0]==1
        finally:
            providers[nas].release.set()
            worker.join(6)
        assert not worker.is_alive()
    ops=Advanced(nvr,lambda path:{'items':[]},atomic_json)
    with ops.db() as db:
        db.execute("UPDATE jobs SET state='running',due=0 WHERE dest=?",(drive,))
    ops=Advanced(nvr,lambda path:{'items':[]},atomic_json)
    with patch.object(ops.archive,'backend',side_effect=lambda name,*_:providers[name]):
        assert ops.process(cfg,'archive','cloud')
        assert len(providers[drive].storage)==1
        rows=ops.archive.rows('cam01',now-1600,now)
        assert len(rows)==1 and {v['id'] for v in rows[0]['copies']}==set(names)
        media=clip.read_bytes()
        clip.unlink()
        nvr.advanced=ops
        with Server(('127.0.0.1',0),Handler) as httpd:
            httpd.nvr=nvr
            loop=threading.Thread(target=httpd.serve_forever,daemon=True)
            loop.start()
            try:
                path='/nvr/archive/file/'+row['id']
                def request(route,byte_range):
                    conn=HTTPConnection('127.0.0.1',httpd.server_port,timeout=3)
                    try:
                        conn.request('GET',route,headers={'Range':byte_range})
                        response=conn.getresponse()
                        return response.status,response.getheader('X-NVR-Source'),response.read()
                    finally:
                        conn.close()

                assert request(path+'?source='+s3,'bytes=0-127')==(206,s3,media[:128])
                with contextlib.closing(HTTPConnection('127.0.0.1',httpd.server_port,timeout=3)) as conn:
                    route=path+'?source='+s3
                    conn.request('GET',route,headers={'Range':'bytes=0-127'})
                    response=conn.getresponse()
                    assert (response.status,response.getheader('X-NVR-Source'),response.read())==(206,s3,media[:128])
                    # A reused HTTP client must reconnect before requesting the whole clip.
                    assert response.getheader('Connection') == 'close'
                    conn.request('GET',route+'&download=1')
                    response=conn.getresponse()
                    assert (response.status,response.getheader('X-NVR-Source'),response.read())==(200,s3,media)
                    assert response.getheader('Connection') == 'close'
                    assert response.getheader('Content-Disposition').startswith('attachment;')
                assert request(path+'?source='+s3,'bytes=-10')==(206,s3,media[-10:])
                assert request(path+'?source='+s3,'bytes=99999999-')[0]==416
                assert request(path+'?source=missing','bytes=0-9')[0]==404
                with patch.object(providers[nas],'media',side_effect=OSError):
                    assert request(path+'?source='+nas,'bytes=0-9')[0]==503
                    assert request(path,'bytes=0-9')==(206,drive,media[:10])
                check=subprocess.run(['ffmpeg','-v','error','-i','pipe:0','-frames:v','2','-f','framemd5','-'],
                                     input=request(path+'?source='+s3,f'bytes=0-{len(media)-1}')[2],
                                     capture_output=True,check=True)
                assert len([line for line in check.stdout.splitlines() if line.startswith(b'0,')])==2
            finally:
                httpd.shutdown();loop.join()

        preview=ops.archive.action({'action':'archive-delete-preview','name':s3,'mode':'marker','all':True},'admin-fixture')
        assert preview['count']==1
        reply=ops.archive.action({'action':'archive-delete','name':s3,'token':preview['token'],'confirm':'DELETE'},'admin-fixture')
        assert reply['queued']==1
        remote=ops.archive.candidates(row['id'],s3)[0]
        ops.archive.change_state(s3,'archive-pause')
        with ops.archive.media(remote,0,64) as first, ops.archive.media(remote,64,64) as second:
            assert ops.process(cfg,'archive','cloud')
            assert len(providers[s3].storage)==1
            assert first.read()==media[:64] and second.read()==media[64:128]
            with ops.db() as db:
                job=db.execute("SELECT state,attempts,error FROM jobs WHERE kind='archive-delete'").fetchone()
                assert tuple(job)==('queued',0,None)
                db.execute("UPDATE jobs SET due=0 WHERE kind='archive-delete'")
        assert ops.process(cfg,'archive','cloud')
        assert len(providers[nas].storage)==len(providers[drive].storage)==1 and not providers[s3].storage
        assert {v['id'] for v in ops.archive.rows('cam01',now-1600,now)[0]['copies']}=={nas,drive}
        remote=ops.archive.candidates(row['id'],drive)[0]
        with patch.object(providers[drive],'media',side_effect=FileNotFoundError):
            try:
                with ops.archive.media(remote,0,1):
                    raise AssertionError('Missing copy unexpectedly opened')
            except FileNotFoundError:
                pass
        assert not ops.archive.candidates(row['id'],drive)
        with ops.db() as db:
            evidence=db.execute("SELECT availability,verification FROM archive_copies WHERE dest=?",(drive,)).fetchone()
            assert tuple(evidence)==('missing','sha256-readback')




def seed_cloud_copy(db,target,recording,start,*,path='cam01',kind='sd',size=1024):
    row={'id':recording,'path':path,'start':start,'size':size}
    store_copy(db,{'dest':'drive','endpoint':storage_identity(target)},
               (row,kind,2,'h264','a'*64,{'key':recording}))


def test_cloud_retention(root):
    now=time.time()
    nvr=SimpleNamespace(state=root,cams=['cam01','cam02'],lock=threading.RLock())
    ops=Advanced(nvr,None,atomic_json)
    target={'kind':'drive','managed':True,'accountId':'fixture','folderId':'fixture-folder',
            'backup_enabled':False,'autoCleanup':True,'deleteMode':'permanent',
            'days':1,'quotaBytes':0,'cameras':['cam01'],'types':['event_hd']}
    cfg={'archives':{'drive':target}}
    atomic_json(ops.path,cfg)

    def plan():
        with ops.db() as db:
            used=db.execute("SELECT SUM(size) FROM archive_copies WHERE availability='available'").fetchone()[0]
            ops.archive.retention(db,'drive',target,used,now)

    first,second='e'*32,'f'*32
    with ops.db() as db:
        for i in range(200):
            # Both camera and clip type are filtered before taking a batch.
            seed_cloud_copy(db,target,f'{i:032x}',now-300000+i,
                            path='cam02hd' if i<100 else 'cam01hd',
                            kind='event_hd' if i<100 else 'hd')
        seed_cloud_copy(db,target,first,now-200000,path='cam01hd',kind='event_hd')
        seed_cloud_copy(db,target,second,now-190000,path='cam01hd',kind='event_hd')
    plan()
    with ops.db() as db:
        assert {json.loads(r['payload'])['id'] for r in db.execute('SELECT payload FROM jobs')}=={first,second}

    provider=SimpleNamespace(delete=lambda *args,**options: calls.append((args[0],args[-1],options)))
    calls=[]
    with patch.object(ops.archive,'backend',return_value=provider):
        target['autoCleanup']=False
        atomic_json(ops.path,cfg)
        assert ops.process(cfg,'archive','cloud')
        target.update(autoCleanup=True,days=90)
        atomic_json(ops.path,cfg)
        assert ops.process(cfg,'archive','cloud')
        assert calls==[]
        with ops.db() as db:
            assert {row['state'] for row in db.execute('SELECT state FROM jobs')}=={'cancelled'}
            assert ops.delete_archive_history(db)==2
            # A job created before the origin marker follows current policy.
            ops.enqueue(db,'archive-delete','drive',target,
                        {'id':first,'identity':storage_identity(target),'mode':'permanent','pruneEmptyFolders':True},
                        first+'/permanent')
        target.update(days=1,deleteMode='trash')
        atomic_json(ops.path,cfg)
        assert ops.process(cfg,'archive','cloud')
        assert calls==[(first,'trash',{'prune_empty':True})]

        plan()
        assert ops.archive.action({'action':'archive-protect','name':'drive','id':second,'protected':True},'admin')
        assert ops.process(cfg,'archive','cloud')
        assert len(calls)==1

        assert ops.archive.action({'action':'archive-protect','name':'drive','id':second,'protected':False},'admin')
        target.update(days=0,quotaBytes=200*1024)
        atomic_json(ops.path,cfg)
        plan()
        # A different copy leaves the provider before the queued deletion starts.
        with ops.db() as db:
            db.execute("UPDATE archive_copies SET availability='missing' WHERE recording=?",('0'*32,))
        assert ops.process(cfg,'archive','cloud')
        assert len(calls)==1
        with ops.db() as db:
            assert db.execute("SELECT availability FROM archive_copies WHERE recording=?",(second,)).fetchone()[0]=='available'


def test_cloud_upload_policy(root):
    now=time.time()
    source=root/'clip.mp4'
    source.write_bytes(b'fixture video')
    old_id,new_id,extra='1'*32,'2'*32,'3'*32
    clip={'id':new_id,'path':'cam01','file':source.name,'start':now-500,'duration':2,
          'mtime':now-400,'mtime_ns':source.stat().st_mtime_ns,'size':source.stat().st_size,
          'protected':False,'playable':True}
    nvr=SimpleNamespace(state=root,cams=['cam01','cam02'],lock=threading.RLock(),
                        cleanup_lock=contextlib.nullcontext,guard=lambda:None,
                        find=lambda _:clip,probe=lambda _: (2,'h264',None),open_record=lambda _:source.open('rb'))
    ops=Advanced(nvr,None,atomic_json)
    target={'kind':'drive','managed':True,'accountId':'fixture','folderId':'fixture-folder',
            'backup_enabled':True,'cameras':['cam01'],'types':['sd'],'quotaBytes':clip['size']}
    cfg={'archives':{'drive':target}}
    atomic_json(ops.path,cfg)
    with ops.db() as db:
        ops.enqueue_archive(db,'drive',target,dict(clip,id=extra),'sd')
    target['cameras']=['cam02']
    atomic_json(ops.path,cfg)
    provider=Provider({})
    with patch.object(ops.archive,'backend',return_value=provider) as backend:
        assert ops.process(cfg,'archive','cloud')
        backend.assert_not_called()
        target['cameras']=['cam01']
        atomic_json(ops.path,cfg)
        with ops.db() as db:
            seed_cloud_copy(db,target,old_id,now-600,size=clip['size'])
            ops.enqueue_archive(db,'drive',target,clip,'sd')
        assert ops.process(cfg,'archive','cloud')
        assert provider.storage=={}
        with ops.db() as db:
            assert db.execute("SELECT error FROM jobs WHERE state='failed'").fetchone()[0]=='ArchiveQuotaWaiting'
            db.execute("UPDATE jobs SET due=? WHERE state='failed'",(now-1,))
        target.update(autoCleanup=True,deleteMode='trash')
        atomic_json(ops.path,cfg)

        def pause_and_fail(*args):
            ops.archive.change_state('drive','archive-pause')
            raise OSError('Fixture upload interrupted')

        with patch.object(provider,'put',side_effect=pause_and_fail):
            assert ops.process(cfg,'archive','cloud')
        with ops.db() as db:
            row=db.execute("SELECT state,error,history_hidden FROM jobs WHERE json_extract(payload,'$.id')=?",(new_id,)).fetchone()
            assert tuple(row)==('queued','OSError',0)
            db.execute("UPDATE jobs SET due=0 WHERE state='queued'")
        assert not ops.process(ops.config(),'archive','cloud')
        ops.archive.change_state('drive','archive-resume')
        assert ops.process(ops.config(),'archive','cloud')
        assert len(provider.storage)==1
        with ops.db() as db:
            assert db.execute("SELECT state FROM jobs WHERE json_extract(payload,'$.id')=?",(new_id,)).fetchone()[0]=='done'



def test_concurrent_archive(root):
    recordings = {}
    now = time.time()
    for number in (1, 2):
        clip = root/f"clip-{number}.mp4"
        clip.write_bytes(bytes([number])*1024)
        recording = f"{number:032x}"
        row = {'id':recording,'path':'cam01','file':clip.name,'size':clip.stat().st_size,
               'mtime_ns':clip.stat().st_mtime_ns,'start':now-600+number,'mtime':now-600,
               'duration':2,'protected':False,'playable':True}
        recordings[recording] = (row,clip)
    first,second = recordings
    archive_config = {'kind':'drive','label':'Fixture Drive','clientId':'fixture.apps.googleusercontent.com',
                      'clientSecret':'fixture-secret','redirectUri':'http://localhost/nvr/archive/oauth',
                      'folderId':'fixture-folder','backup_enabled':True}
    nvr = SimpleNamespace(state=root,cams=['cam01'],lock=threading.RLock(),cleanup_lock=contextlib.nullcontext,
                          guard=lambda:None, find=lambda key:recordings[key][0], probe=lambda _: (2,'h264',None),
                          open_record=lambda row:recordings[row['id']][1].open('rb'))
    ops = Advanced(nvr,lambda _: {'items':[]},atomic_json)
    nvr.advanced = ops
    with patch('nvr_features.archive_manager.provider_kinds',return_value=['drive']):
        name = ops.archive.save_target('',archive_config)['id']
        cfg = ops.config()
        target = cfg['archives'][name]
        ref = target['credentialRef']
        target.update(disconnected=False,accountId='fixture-account')
        atomic_json(ops.path,cfg)
        secrets = ops.archive.secrets()
        secrets[ref]['refreshToken'] = 'fixture-refresh'
        atomic_json(ops.archive.secret_file,secrets)

        provider = Provider({})
        with patch.object(ops.archive,'backend',return_value=provider):
            with ops.db() as db:
                ops.enqueue_archive(db,name,target,recordings[first][0],'sd')
            assert ops.process(cfg,'archive','cloud')
            with ops.db() as db:
                ops.enqueue_archive(db,name,target,recordings[second][0],'sd')
            provider.entered,provider.release = threading.Event(),threading.Event()
            with Server(('127.0.0.1',0),Handler) as httpd:
                httpd.nvr = nvr
                loop = threading.Thread(target=httpd.serve_forever,daemon=True)
                loop.start()
                worker = threading.Thread(target=ops.process,args=(cfg,'archive','cloud'))
                worker.start()
                try:
                    assert provider.entered.wait(3)

                    def request(recording,method='GET',*,byte_range=None,download=False):
                        query = urlencode({'source':name,'download':int(download)})
                        route = f"/nvr/archive/file/{recording}?{query}"
                        headers = {'Range':byte_range} if byte_range else {}
                        conn = HTTPConnection('127.0.0.1',httpd.server_port,timeout=3)
                        try:
                            conn.request(method,route,headers=headers)
                            response = conn.getresponse()
                            return (response.status,response.getheader('X-NVR-Source'),
                                    response.getheader('Content-Disposition'),response.read())
                        finally:
                            conn.close()

                    assert request(first,'HEAD') == (200,name,None,b'')
                    assert request(first,byte_range='bytes=12-31') == (206,name,None,bytes([1])*20)
                    status,source,disposition,data = request(first,download=True)
                    assert (status,source,data) == (200,name,bytes([1])*1024)
                    assert disposition.startswith('attachment;')
                    assert request(second,'HEAD')[0] == 404  # No catalog entry before read-back.
                    changes = dict(archive_config,clientSecret='',label='Renamed',quotaBytes=1024**3)
                    assert ops.archive.save_target(name,changes)['id'] == name
                    assert ops.config()['archives'][name]['credentialRef'] == ref
                    assert ops.archive.secrets()[ref]['refreshToken'] == 'fixture-refresh'
                    assert ops.archive.action({'action':'archive-protect','name':name,'id':first,'protected':True},
                                              'fixture-admin') == {'ok':True}
                    assert ops.archive.change_state(name,'archive-pause') == {'ok':True}
                    assert request(first,'HEAD')[0] == 200
                    assert ops.archive.change_state(name,'archive-resume') == {'ok':True}

                    try:
                        ops.archive.save_target(name,dict(changes,folderId='different-folder'))
                    except BlockingIOError:
                        pass
                    else:
                        raise AssertionError('Connection change overlapped with upload')

                    provider.release.set()
                    worker.join(6)
                    assert not worker.is_alive()
                    assert request(second,'HEAD')[0] == 200
                    with ops.db() as db:
                        ops.enqueue(db,'archive-delete',name,target,
                                    {'id':second,'identity':storage_identity(target),'mode':'trash','origin':'manual'},second)
                    deleting,finish_delete = threading.Event(),threading.Event()
                    delete_copy = provider.delete

                    def slow_delete(*args):
                        deleting.set()
                        assert finish_delete.wait(5)
                        delete_copy(*args)

                    with patch.object(provider,'delete',side_effect=slow_delete):
                        cleanup_worker = threading.Thread(target=ops.process,args=(cfg,'archive','cloud'))
                        cleanup_worker.start()
                        try:
                            assert deleting.wait(3)
                            assert request(first,byte_range='bytes=0-3') == (206,name,None,bytes([1])*4)
                            blocked = request(second)
                            assert blocked[0] == 503
                            assert json.loads(blocked[3])['error'] == 'Archive playback is busy; try again shortly.'
                        finally:
                            finish_delete.set()
                            cleanup_worker.join(6)
                        assert not cleanup_worker.is_alive()
                    assert request(second,'HEAD')[0] == 404
                finally:
                    provider.release.set()
                    worker.join(6)
                    httpd.shutdown()
                    loop.join(3)
                assert not worker.is_alive()
        assert not ops.archive.dest_operations and not ops.archive.dest_readers
        assert len(provider.storage)==1
        assert ops.archive.candidates(first,name)[0]['protected']
        assert not ops.archive.candidates(second,name)
        with ops.db() as db:
            assert db.execute("SELECT COUNT(*) FROM jobs WHERE kind='archive' AND state='done'").fetchone()[0]==2



if __name__=='__main__':
    with tempfile.TemporaryDirectory() as directory:
        test(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_direct_drive_check(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_retry_and_copy_history(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_paused_destination_health_history(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_history_totals(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_oauth(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_drive_stream_folders(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_orphan_jobs_and_removal(Path(directory))
    print('PASS old jobs, three destinations, stalled NAS, lost upload response, recovery, remote-only Range/playback, fallback, concurrent readers and scoped deletion')
    with tempfile.TemporaryDirectory() as directory:
        test_concurrent_archive(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_cloud_retention(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_cloud_upload_policy(Path(directory))
    print('PASS concurrent upload, remote HEAD, Range playback, download, policy edits and per-clip deletion')
    print('PASS cloud policy revalidation, scoped retention beyond 100 copies, quota and retry on pause')
    print('PASS retry eligibility, quota expiry, missing local vs mount error, verified-copy history and stable task IDs')
    print('PASS immediate Drive check while an upload holds the destination gate, without writing job rows (mock provider)')
    print('PASS Drive callback rejects logout, binds browser state and isolates credentials (mock provider)')
    print('PASS Drive original names, cam/YYYY/MM/DD tree, legacy playback, safe empty folder pruning and orphan job cleanup (mock provider)')
