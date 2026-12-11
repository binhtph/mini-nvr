#!/usr/bin/env python3
"""v2.5 tests, temporary storage and mocked MediaMTX; no host mutations."""
import hashlib,json,os,tempfile,time,threading,urllib.request,urllib.error,subprocess
from pathlib import Path
from http.cookies import SimpleCookie
from unittest.mock import patch
import server
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp); (d/'rec').mkdir(); (d/'lock').touch()
    cfg={'fresh':True,'recordings':str(d/'rec'),'mount':'/','hardGiB':1,'state':str(d/'state'),'cache':str(d/'cache'),'lock':str(d/'lock'),'adminHash':'00'*16+':'+hashlib.pbkdf2_hmac('sha256',b'test-password',bytes(16),300000).hex(),'_configFile':str(d/'state/mini-nvr.json')}
    paths={}; fake_ready=True
    def mock(endpoint,payload=None):
        if endpoint.startswith('/config/paths/list'): return {'items':list(paths.values())}
        if endpoint.startswith('/paths/list'): return {'items':[]}
        name=endpoint.rsplit('/',1)[1]
        if '/add/' in endpoint: assert name not in paths; paths[name]={'name':name,'recordDeleteAfter':'30m0s',**payload}; return {}
        if '/patch/' in endpoint: paths[name].update(payload); return {}
        if '/delete/' in endpoint: paths.pop(name); return {}
        if endpoint.startswith('/paths/get/'): return {'ready':fake_ready}
        raise AssertionError(endpoint)
    server.mtx=mock; server.disk=lambda p:{'free':10*server.GIB,'total':12*server.GIB,'used':2*server.GIB}
    app=server.NVR(cfg); srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=app;threading.Thread(target=srv.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(srv.server_port)+'/nvr/'
    def post(route,data={},cookie='',origin=None):
        headers={'Content-Type':'application/json','X-NVR-Action':'1'}
        if cookie: headers['Cookie']=cookie
        if origin: headers['Origin']=origin
        with urllib.request.urlopen(urllib.request.Request(url+route,data=json.dumps(data).encode(),headers=headers),timeout=15) as r:return json.loads(r.read()),dict(r.headers)
    def reject(route,data,code,cookie='',origin=None):
        try:post(route,data,cookie,origin);raise AssertionError('unexpected success '+route)
        except urllib.error.HTTPError as e: assert e.code==code,(e.code,e.read())
    add={'label':'Gate','channel':'1','sd':'rtsp://user:fake@localhost/102','hd':'rtsp://user:fake@localhost/101','mode':'OFF','confirm':'ADD'}
    try:
        reject('cameras/add',add,403)
        reject('auth/login',{'adminPassword':'bad'},403)
        _,h=post('auth/login',{'adminPassword':'test-password'}); raw=h['Set-Cookie'];assert 'HttpOnly' in raw and 'SameSite=Strict' in raw and 'Path=/nvr/' in raw
        cookie=raw.split(';',1)[0];token=cookie.split('=',1)[1]
        assert token not in app.admin_sessions and post('auth/status',cookie=cookie)[0]['active']
        assert post('integration/mqtt', {'enabled': True, 'host': 'broker.example.invalid',
                    'username': 'fixture', 'password': 'fixture-only'}, cookie)[0]['passwordSet']
        app.discovery.message = 'online'
        with urllib.request.urlopen(url+'status', timeout=15) as response:
            assert json.load(response)['mqttDiscovery'] == {'enabled': True, 'status': 'online'}
        reject('integration/mqtt', {}, 403)
        reject('integration/mqtt', {'enabled': False}, 403)
        assert app.discovery.config()['enabled']
        c=post('cameras/add',add,cookie)[0]['name']; assert c=='cam01'
        post('config/display',{'confirm':'DISPLAY','defaultAspectRatio':'16:9'},cookie)
        reject('config/display',{'confirm':'DISPLAY','defaultAspectRatio':'auto'},403,cookie,'http://other.example')
        post('auth/logout',cookie=cookie);reject('config/display',{'confirm':'DISPLAY','defaultAspectRatio':'auto'},403,cookie)
        _,h=post('auth/login',{'adminPassword':'test-password'}); cookie=h['Set-Cookie'].split(';',1)[0]; token=cookie.split('=',1)[1]
        k=hashlib.sha256(token.encode()).hexdigest();app.admin_sessions[k]=(time.monotonic()-1,time.monotonic()+1000);assert not post('auth/status',cookie=cookie)[0]['active']
        _,h=post('auth/login',{'adminPassword':'test-password'});cookie=h['Set-Cookie'].split(';',1)[0]
        print('PASS admin session login, reuse, logout, expiry, viewer rejection, CSRF')
        token=cookie.split('=',1)[1]
        k=hashlib.sha256(token.encode()).hexdigest()
        absolute=app.admin_sessions[k][1]
        assert post('auth/status',cookie=cookie)[0]['idleMinutes']==60
        assert post('auth/activity')[0]['active'] is False
        reject('auth/idle-timeout',{'minutes':0},403)
        reject('auth/idle-timeout',{'minutes':0},403,cookie,'http://other.example')
        for invalid in (True,15,'60',None):
            reject('auth/idle-timeout',{'minutes':invalid},400,cookie)
        for minutes in (90,30,0):
            assert post('auth/idle-timeout',{'minutes':minutes},cookie)[0]=={'idleMinutes':minutes}
            idle,existing_absolute=app.admin_sessions[k]
            assert existing_absolute==absolute
            assert minutes*60-3<=idle-time.monotonic()<=minutes*60
            assert server.NVR(cfg).admin_idle_minutes()==minutes
        app.admin_sessions[k]=(time.monotonic()-7200,absolute)
        assert post('auth/status',cookie=cookie)[0]['active']
        assert post('auth/idle-timeout',{'minutes':30},cookie)[0]['idleMinutes']==30
        app.admin_sessions[k]=(time.monotonic()+5,absolute)
        unchanged=app.admin_sessions[k]
        assert post('auth/status',cookie=cookie)[0]['active']
        assert post('advanced',{'action':'history','kind':'archive'},cookie)[0]['total']==0
        post('integration/mqtt',cookie=cookie)
        with patch('server.system_logs',return_value={'sections':[]}):
            post('system/logs',cookie=cookie)
        assert app.admin_sessions[k]==unchanged  # Passive polling cannot keep Admin unlocked.
        assert post('auth/activity',cookie=cookie)[0]['active']
        assert app.admin_sessions[k][0]>unchanged[0]+60
        app.admin_sessions[k]=(time.monotonic()-1,absolute)
        assert post('auth/activity',cookie=cookie)[0]['active'] is False
        _,h=post('auth/login',{'adminPassword':'test-password'})
        cookie=h['Set-Cookie'].split(';',1)[0]
        k=hashlib.sha256(cookie.split('=',1)[1].encode()).hexdigest()
        post('auth/idle-timeout',{'minutes':0},cookie)
        app.admin_sessions[k]=(time.monotonic()-7200,time.monotonic()-1)
        reject('auth/idle-timeout',{'minutes':60},403,cookie)
        _,h=post('auth/login',{'adminPassword':'test-password'})
        cookie=h['Set-Cookie'].split(';',1)[0]
        post('auth/idle-timeout',{'minutes':60},cookie)
        print('PASS Admin idle choices, persisted policy, passive polling, active touch, and absolute expiry')
        reject('cameras/delete',{'camera':c,'confirm':'DELETE CAMERA','deleteRecordings':True},409,cookie)
        folder=d/'rec'/c;folder.mkdir();f=folder/'2026-01-01_10-00-00-000001_+0700.mp4';f.write_bytes(b'example');os.utime(f,(time.time()-200,)*2)
        post('cameras/archive',{'camera':c,'confirm':'ARCHIVE'},cookie);assert f.exists() and c not in paths
        reject('cameras/delete',{'camera':c,'confirm':'DELETE CAMERA'},409,cookie);assert f.exists()
        os.utime(f,None);reject('cameras/delete',{'camera':c,'confirm':'DELETE CAMERA','deleteRecordings':True},409,cookie);assert f.exists()
        os.utime(f,(time.time()-200,)*2);other=folder/'unexpected.txt';other.write_text('protect me');reject('cameras/delete',{'camera':c,'confirm':'DELETE CAMERA','deleteRecordings':True},409,cookie);assert f.exists() and other.exists();other.unlink()
        r=post('cameras/delete',{'camera':c,'confirm':'DELETE CAMERA','deleteRecordings':True},cookie)[0];assert r['deletedFiles']==1 and not f.exists() and c not in app.registry and c not in app.settings['modes'] and not paths
        assert not server.NVR(cfg).registry
        print('PASS camera delete requires archive; explicit video consent; recent and unknown file safety; persisted removal')
        c=post('cameras/add',add,cookie)[0]['name']
        old=server.subprocess.Popen; app.live_audio_codec=lambda path:'pcm_mulaw'
        class Process:
            def __init__(self,cmd,**kw): self.cmd=cmd;self.dead=False;self.stderr=None;assert cmd[cmd.index('-c:v')+1]=='copy' and cmd[cmd.index('-c:a')+1]=='aac' and 'fake' not in ' '.join(cmd)
            def poll(self):return 0 if self.dead else None
            def terminate(self):self.dead=True
            def wait(self,timeout=None):return 0
        server.subprocess.Popen=Process
        try:
            r=post('audio/start',{'camera':c,'quality':'sd'})[0];assert r['path']==app.AUDIO_PATH and paths[r['path']]['record'] is False
            reject('audio/start',{'camera':c,'quality':'hd'},409)
            reject('audio/stop',{'token':'bad'},409)
            post('audio/keepalive',{'token':r['token']});post('audio/stop',{'token':r['token']});assert app.audio_relay is None and app.AUDIO_PATH not in paths
            r=post('audio/start',{'camera':c,'quality':'hd'})[0];app.audio_relay['until']=time.monotonic()-1;reject('audio/keepalive',{'token':r['token']},409);assert app.AUDIO_PATH not in paths
            print('PASS AAC relay lifecycle (mocked): one process, no recording, token lease, stop and expiry')
        finally:server.subprocess.Popen=old
        post('config/password',{'confirm':'CHANGE','newPassword':'new-password-123'},cookie);assert not post('auth/status',cookie=cookie)[0]['active'];reject('config/display',{'confirm':'DISPLAY','defaultAspectRatio':'auto'},403,cookie)
        post('auth/login',{'adminPassword':'new-password-123'});print('PASS password change invalidates old sessions')
    finally:srv.shutdown();srv.server_close()
