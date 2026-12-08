"""Isolated regression for fan-out, durable jobs, catalog playback and scoped deletion."""

import contextlib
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
from nvr_features.archive_catalog import leased, storage_identity
from nvr_features.archive_drive import API, FOLDER, UPLOAD
from server import Handler, Server, atomic_json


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
    nvr=SimpleNamespace(state=root,cams=['cam01','cam02'],lock=threading.RLock())
    ops=Advanced(nvr,None,atomic_json)
    name='1'*32
    target={'kind':'drive','managed':True,'folderId':'root-fixture','accountId':'account-fixture'}
    namespace=name+'-'+storage_identity(target)
    data=b'isolated Drive upload fixture'
    digest=hashlib.sha256(data).hexdigest()
    files={}
    uploads={}
    created_folders=[]
    allocated=0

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
            if 'nvr_month' in metadata:
                parent=files[folder['parents'][0]]
                assert parent['parents']==[target['folderId']]
                assert metadata=={**parent['appProperties'],'nvr_month':folder['name']}
            else:
                assert folder['parents']==[target['folderId']]
                assert metadata=={'nvr_namespace':namespace,'nvr_stream':folder['name']}
            assert folder['id'] not in files
            created_folders.append(folder['name'])
            files[folder['id']]={**folder,'capabilities':{'canAddChildren':True}}
            if len(created_folders)==1:
                raise ConnectionError('Simulated response loss after stream folder creation')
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
        elif method=='DELETE' and url.startswith(API+'/files/'):
            assert files[key].get('mimeType')!=FOLDER
            del files[key]
            yield SimpleNamespace(status_code=204)
        else:
            raise AssertionError(f'Unexpected Drive fixture operation {method} {url}')

    progress=[]
    def upload(job_id,path,recording,file=''):
        job={'kind':'archive','id':job_id,'payload':json.dumps({'path':path,'file':file})}
        drive=ops.archive.backend(name,target,job)
        drive.progress=progress.append
        return drive.put(BytesIO(data),digest,recording)

    def folder_name(locator):
        return files[files[locator['key']]['parents'][0]]['name']

    with patch('nvr_features.archive_drive.Drive.request',autospec=True,side_effect=request):
        legacy_id='legacy-file'
        legacy_recording='f'*32
        files[legacy_id]={'id':legacy_id,'parents':[target['folderId']],'size':str(len(data)),
                          'sha256Checksum':digest,'appProperties':{
                              'nvr_namespace':namespace,'nvr_recording':legacy_recording}}
        ops.archive.reserve_drive_id('archive-drive-id/1',lambda:legacy_id)
        assert upload(1,'cam01',legacy_recording)=={'key':legacy_id} and not created_folders
        try:
            upload(2,'cam01','a'*32)
        except ConnectionError:
            pass
        else:
            raise AssertionError('Expected the first folder creation response to be lost')
        ops=Advanced(nvr,None,atomic_json)
        first=upload(2,'cam01','a'*32)
        assert upload(2,'cam01','a'*32)==first
        second=upload(3,'cam01','b'*32)
        hd=upload(4,'cam01hd','c'*32)
        other=upload(5,'cam02','d'*32)
        assert [folder_name(clip) for clip in (first,second,hd,other)]==['cam01','cam01','cam01hd','cam02']
        assert created_folders==['cam01','cam01hd','cam02']
        assert files[first['key']]['parents']==files[second['key']]['parents']
        monthly=upload(6,'cam01','e'*32,'2026-11-03_00-00-00.mp4')
        assert folder_name(monthly)=='2026-11'
        assert upload(7,'cam01','9'*32,'2026-11-05_00-00-00.mp4')!=monthly
        assert created_folders.count('2026-11')==1 and progress[-1]==len(data)
        assert folder_name(upload(8,'cam01','8'*32,'2026-12-01_00-00-00.mp4'))=='2026-12'
        reader=ops.archive.backend(name,target)
        reader.owned(monthly['key'],'e'*32,digest)
        for recording,locator in ((legacy_recording,{'key':legacy_id}),('a'*32,first),('c'*32,hd)):
            with reader.media(recording,digest,locator,2,8,len(data)) as stream:
                assert stream.read()==data[2:10]
        folder=files[first['key']]['parents'][0]
        files[folder]['parents']=['unrelated-folder']
        try:
            reader.delete('a'*32,digest,first,'permanent')
        except OSError:
            pass
        else:
            raise AssertionError('Archive deletion accepted a relocated stream folder')
        assert first['key'] in files
        files[folder]['parents']=[target['folderId']]
        reader.delete('a'*32,digest,first,'permanent')
        assert first['key'] not in files and folder in files and legacy_id in files and second['key'] in files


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
        with ops.archive.media(remote,0,64) as first, ops.archive.media(remote,64,64) as second:
            assert ops.process(cfg,'archive','cloud')
            assert len(providers[s3].storage)==1
            assert first.read()==media[:64] and second.read()==media[64:128]
            with ops.db() as db:
                assert db.execute("SELECT state FROM jobs WHERE kind='archive-delete'").fetchone()[0]=='queued'
                db.execute("UPDATE jobs SET due=0 WHERE kind='archive-delete'")
        assert ops.process(cfg,'archive','cloud')
        assert len(providers[nas].storage)==len(providers[drive].storage)==1 and not providers[s3].storage
        assert {v['id'] for v in ops.archive.rows('cam01',now-1600,now)[0]['copies']}=={nas,drive}


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as directory:
        test(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_oauth(Path(directory))
    with tempfile.TemporaryDirectory() as directory:
        test_drive_stream_folders(Path(directory))
    print('PASS old jobs, three destinations, stalled NAS, lost upload response, recovery, remote-only Range/playback, fallback, concurrent readers and scoped deletion')
    print('PASS Drive callback rejects logout, binds browser state and isolates credentials (mock provider)')
    print('PASS Drive SD/HD paths, durable folder reuse, legacy root clip playback and folder-scoped deletion (mock provider)')
