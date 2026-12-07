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
              'clientSecret':'client-fixture','redirectUri':'https://nvr.example.invalid/nvr/archive/oauth'}

    class FakeFlow:
        code_verifier='fixture-verifier'
        credentials=SimpleNamespace(token='access-fixture',refresh_token='refresh-fixture')

        def authorization_url(self,**params):
            return 'https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(params),params['state']

        def fetch_token(self,code,timeout):
            assert code=='once' and timeout==20

    with patch('nvr_features.archive_manager.provider_kinds',return_value=['drive']), \
         patch('nvr_features.archive_drive.oauth_flow',return_value=FakeFlow()), \
         patch('nvr_features.archive_drive.Drive.account',return_value={'user':{'permissionId':'lab','emailAddress':'fixture@example.invalid'}}), \
         patch('nvr_features.archive_drive.Drive.create_folder',return_value={'id':'folder123','name':'NVR'}):
        name=ops.archive.save_target('',original)['id']
        grant=ops.archive.oauth_start(name,'active-session')
        state=parse_qs(urlsplit(grant['authorizationUrl']).query)['state'][0]
        try:
            ops.archive.oauth_finish(state,'once',grant['_oauthCookie'],lambda session:False)
        except ValueError:
            pass
        else:
            raise AssertionError('OAuth completed after Admin logout')
        grant=ops.archive.oauth_start(name,'active-session')
        state=parse_qs(urlsplit(grant['authorizationUrl']).query)['state'][0]
        ops.archive.oauth_finish(state,'once',grant['_oauthCookie'],lambda session:session=='active-session')
        target=ops.config()['archives'][name]
        assert target['accountId']=='lab' and target['folderId']=='folder123' and not target['disconnected']
        assert ops.archive.secrets()[target['credentialRef']]['refreshToken']=='refresh-fixture'
        assert 'refresh-fixture' not in json.dumps(ops.archive.list_settings())
        assert 'client-fixture' not in ops.path.read_text()
        ops.archive.change_state(name,'archive-disconnect')
        assert ops.config()['archives'][name]['disconnected']
        assert 'refreshToken' not in ops.archive.secrets()[target['credentialRef']]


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
    print('PASS old jobs, three destinations, stalled NAS, lost upload response, recovery, remote-only Range/playback, fallback, concurrent readers and scoped deletion')
    print('PASS Drive callback rejects logout, binds browser state and isolates credentials (mock provider)')
