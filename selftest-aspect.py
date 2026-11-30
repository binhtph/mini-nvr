#!/usr/bin/env python3
"""Display configuration and Hikvision bulk add, mock MediaMTX (no network cameras)."""
import tempfile,json,hashlib
from pathlib import Path
import server
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp); (d/'rec').mkdir(); (d/'lock').touch()
    cfg={'fresh':True,'recordings':str(d/'rec'),'mount':'/','hardGiB':1,'state':str(d/'state'),'cache':str(d/'cache'),'lock':str(d/'lock'),'adminHash':'00'*16+':'+hashlib.pbkdf2_hmac('sha256',b'test-password',bytes(16),300000).hex()}
    configs={}; changes=[]
    def mock(endpoint,payload=None):
        if endpoint.startswith('/config/paths/list'): return {'items':list(configs.values())}
        if endpoint.startswith('/paths/list'): return {'items':[]}
        name=endpoint.rsplit('/',1)[1];changes.append(endpoint)
        if '/add/' in endpoint: configs[name]={'name':name,'recordDeleteAfter':'30m0s',**payload}; return {}
        if '/patch/' in endpoint: configs[name].update(payload); return {}
        raise AssertionError(endpoint)
    server.mtx=mock;server.disk=lambda p:{'free':10*server.GIB,'used':2*server.GIB,'total':12*server.GIB}
    app=server.NVR(cfg)
    def reject(fn,data,code=400):
        try: fn(data)
        except server.Problem as e: assert e.code==code; return
        raise AssertionError('invalid input accepted')
    # Legacy v2.3 registry and settings without display metadata.
    server.atomic_json(app.registry_file,{'cam01':{'label':'Gate','channel':'1','sd':'rtsp://test:fake-secret@localhost/102','hd':'rtsp://test:fake-secret@localhost/101','mode':'SD'}})
    server.atomic_json(app.settings_file,{'totalGiB':1,'cameraGiB':{'cam01':0},'modes':{'cam01':'SD'}})
    app=server.NVR(cfg);app.reconcile_cameras();c=app.status()['cameras'][0]
    assert c['aspectRatioSD']==c['aspectRatioHD']=='inherit' and app.settings['defaultAspectRatio']=='auto'
    changes.clear();app.set_display({'confirm':'DISPLAY','defaultAspectRatio':'16:9'})
    app.edit_camera({'confirm':'EDIT','camera':'cam01','label':'Gate','channel':'1','aspectRatioSD':'auto','aspectRatioHD':'4:3'})
    assert not changes and 'fake-secret' in app.registry['cam01']['sd'] and configs['cam01']['record']
    reject(app.set_display,{'confirm':'DISPLAY','defaultAspectRatio':'inherit'})
    reject(app.edit_camera,{'confirm':'EDIT','camera':'cam01','label':'Gate','channel':'1','aspectRatioSD':'invalid'})
    app=server.NVR(cfg); assert app.settings['defaultAspectRatio']=='16:9' and app.registry['cam01']['aspectRatioHD']=='4:3'
    print('PASS v2.3 defaults; display updates persisted without MediaMTX changes; invalid values rejected')
    bulk={'confirm':'BULK ADD','host':'dvr.example.net','port':15554,'username':'test@user','password':'fake:secret#','channels':[1,2,3,4,5,6,7,9],'mode':'OFF','aspectRatioSD':'16:9','aspectRatioHD':'16:9'}
    r=app.bulk_camera(bulk);assert r['count']==8 and len(app.registry)==9 and not r['pending'];assert configs['cam09']['source'].endswith('/902') and configs['cam09hd']['source'].endswith('/901');assert '%40' in configs['cam09']['source'] and '%3A' in configs['cam09']['source']
    assert all(not configs[c]['record'] for c in r['names']); assert 'fake' not in json.dumps(app.status()); before=app.registry_file.read_bytes()
    reject(app.bulk_camera,{**bulk,'channels':[10,2]},409); assert before==app.registry_file.read_bytes()
    reject(app.bulk_camera,{**bulk,'channels':[10,10]});assert before==app.registry_file.read_bytes()
    print('PASS Hikvision bulk mapping, encoding, duplicate rejection and no partial registry write')
    pack=app.export_config({'backupPassword':'strong-backup-pass'});configs.clear();(d/'rec2').mkdir();cfg2={**cfg,'recordings':str(d/'rec2'),'state':str(d/'state2')};app2=server.NVR(cfg2)
    app2.import_config({'confirm':'RESTORE','backupPassword':'strong-backup-pass','backup':pack});assert app2.settings['defaultAspectRatio']=='16:9' and app2.registry['cam01']['aspectRatioSD']=='auto' and app2.registry['cam09']['aspectRatioHD']=='16:9'
    print('PASS encrypted backup/import retains global and per-stream aspect ratios')
