#!/usr/bin/env python3
"""Configuration management unit/integration with mock MediaMTX, no real cameras."""
import tempfile, json, hashlib, time, urllib.request, urllib.error, threading
from pathlib import Path
import server
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp); (d/'rec').mkdir(); (d/'lock').touch(); (d/'config').mkdir()
    cfg={'fresh':True,'recordings':str(d/'rec'),'mount':'/','hardGiB':1,'state':str(d/'config'),'cache':str(d/'cache'),'lock':str(d/'lock'),'adminHash':'00'*16+':'+hashlib.pbkdf2_hmac('sha256',b'old-password',bytes(16),300000).hex(),'_configFile':str(d/'config/mini-nvr.json')}
    conf={}
    def mock(endpoint,payload=None):
        if endpoint.startswith('/config/paths/list'): return {'items':list(conf.values())}
        if endpoint.startswith('/paths/list'): return {'items':[]}
        c=endpoint.rsplit('/',1)[1]
        if '/add/' in endpoint: assert c not in conf; conf[c]={'name':c,'recordDeleteAfter':'30m0s',**payload}; return {}
        if '/patch/' in endpoint: conf[c].update(payload); return {}
        if '/delete/' in endpoint: del conf[c]; return {}
        raise AssertionError(endpoint)
    server.mtx=mock;server.disk=lambda p:{'free':10*server.GIB,'used':2*server.GIB,'total':12*server.GIB}
    app=server.NVR(cfg); srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=app;threading.Thread(target=srv.serve_forever,daemon=True).start(); url='http://127.0.0.1:'+str(srv.server_port)+'/nvr/'
    def post(path,body,password='old-password'):
        req=urllib.request.Request(url+path,data=json.dumps({**body,'adminPassword':password}).encode(),headers={'Content-Type':'application/json','X-NVR-Action':'1'})
        with urllib.request.urlopen(req,timeout=20) as r: return json.loads(r.read())
    def reject(path,body,code,password='old-password'):
        try: post(path,body,password);raise AssertionError('unexpected success')
        except urllib.error.HTTPError as e: assert e.code==code,(e.code,e.read())
    try:
        a=post('cameras/add',{'label':'Front','channel':'1','sd':'rtsp://test:fake-secret@localhost/102','hd':'rtsp://test:fake-secret@localhost/101','mode':'SD','confirm':'ADD'}); c=a['name']; assert conf[c]['record']
        post('cameras/edit',{'camera':c,'label':'Gate','channel':'2','sd':'','hd':'','confirm':'EDIT'}); assert app.registry[c]['label']=='Gate' and 'fake-secret' in app.registry[c]['sd']
        assert 'fake-secret' not in json.dumps(app.status());print('PASS edit keeps existing RTSP credentials; no credentials in status')
        # Simulated old recording remains on disk and is inventoried after archive.
        folder=d/'rec'/c; folder.mkdir(); f=folder/'2026-01-01_10-00-00-000001_+0700.mp4';f.write_bytes(b'video-test')
        post('cameras/archive',{'camera':c,'confirm':'ARCHIVE'});assert c not in conf and c+'hd' not in conf and f.exists() and app.status()['cameras'][0]['archived']
        reject('mode',{'camera':c,'mode':'SD','confirm':'APPLY'},409)
        app.reconcile_cameras();assert not conf
        assert app.scan(True)[0]['path']==c
        post('cameras/archive',{'camera':c,'confirm':'RESTORE'});assert not conf[c]['record'] and conf[c]['sourceOnDemand']
        print('PASS archive preserves recording, prevents auto reactivation; restore OFF')
        pack=post('config/export',{'backupPassword':'strong-backup-pass'});assert 'fake-secret' not in json.dumps(pack)
        reject('config/export',{'backupPassword':'strong-backup-pass'},403,'wrong')
        reject('config/export',{'backupPassword':''},400)
        reject('config/export',{'backupPassword':'','confirm':'EXPORT UNENCRYPTED'},403,'wrong')
        plain=post('config/export',{'backupPassword':'','confirm':'EXPORT UNENCRYPTED'})
        assert plain['format']=='mini-nvr-unencrypted-v1' and plain['data']['version']==2
        assert 'fake-secret' in plain['data']['cameras'][c]['sd']
        assert 'adminHash' not in plain['data']
        invalid={'format':plain['format'],'data':{**plain['data'],'cameras':'invalid'}}
        reject('config/import',{'backup':invalid,'confirm':'RESTORE'},400)
        reject('config/import',{'backup':plain,'confirm':'RESTORE'},403,'wrong')
        reject('config/import',{'backup':pack,'backupPassword':'wrong-password','confirm':'RESTORE'},400)
        import base64
        raw=bytearray(base64.b64decode(pack['data']));raw[-1]^=1
        reject('config/import',{'backup':{**pack,'data':base64.b64encode(raw).decode()},'backupPassword':'strong-backup-pass','confirm':'RESTORE'},400)
        print('PASS encrypted export, auth, wrong password and tamper rejection')
        post('cameras/edit',{'camera':c,'label':'Gate','channel':'2','sd':'rtsp://localhost/other','confirm':'EDIT'})
        reject('config/import',{'backup':pack,'backupPassword':'strong-backup-pass','confirm':'RESTORE'},409)
        conf.clear(); (d/'rec2').mkdir();cfg2={**cfg,'recordings':str(d/'rec2'),'state':str(d/'config2'),'_configFile':str(d/'config2/mini-nvr.json')}; app2=server.NVR(cfg2);srv.nvr=app2
        post('config/import',{'backup':pack,'backupPassword':'strong-backup-pass','confirm':'RESTORE'}); assert app2.registry[c]['label']=='Gate' and 'fake-secret' in app2.registry[c]['sd'] and conf[c]['sourceOnDemand']
        assert post('config/import',{'backup':plain,'confirm':'RESTORE'})['count']==1
        assert app2.registry_file.stat().st_mode&0o777==0o600 and server.NVR(cfg2).registry[c]['label']=='Gate';print('PASS restore into empty project; collision rejection, persistence, permissions')
        for invalid in (None, ''):
            reject('config/password',{'newPassword':invalid,'confirm':'CHANGE'},400)
        post('config/password',{'newPassword':'7','confirm':'CHANGE'})
        for invalid in (None, '', 'old-password'):
            reject('auth/login',{},403,invalid)
        assert post('auth/login',{},'7')['ok']
        post('config/export',{'backupPassword':'strong-backup-pass'},'7')
        assert json.loads(Path(cfg2['_configFile']).read_text())['adminHash']==app2.cfg['adminHash']
        print('PASS short Admin password, empty and missing value rejection, persistence and privileged request')
    finally:srv.shutdown();srv.server_close()
