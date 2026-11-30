#!/usr/bin/env python3
"""Fresh empty state, camera add, persistence and quota forecast (mock API)."""
import tempfile,time,json,hashlib
from pathlib import Path
import server
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp); (d/'rec').mkdir(); (d/'lock').touch()
    cfg={'fresh':True,'recordings':str(d/'rec'),'mount':'/','hardGiB':1,'state':str(d/'state'),'cache':str(d/'cache'),'lock':str(d/'lock'),'adminHash':'00'*16+':'+hashlib.pbkdf2_hmac('sha256',b'test-password',bytes(16),300000).hex()}
    configs={}
    def mock(endpoint,payload=None):
        if endpoint.startswith('/config/paths/list'): return {'items':list(configs.values())}
        if endpoint.startswith('/paths/list'): return {'items':[]}
        name=endpoint.rsplit('/',1)[1]
        if '/add/' in endpoint: assert name not in configs; configs[name]={'name':name,'recordDeleteAfter':'30m0s',**payload}; return {}
        if '/patch/' in endpoint: configs[name].update(payload); return {}
        raise AssertionError(endpoint)
    server.mtx=mock;server.disk=lambda p:{'free':10*server.GIB,'used':2*server.GIB,'total':12*server.GIB}
    app=server.NVR(cfg); assert app.cams==[] and app.status()['cameras']==[]
    print('PASS empty fresh registry')
    a=app.add_camera({'label':'Front','channel':'9','sd':'rtsp://test:fake-secret@localhost/102','hd':'rtsp://test:fake-secret@localhost/101','mode':'SD','confirm':'ADD'}); assert a['name']=='cam01' and configs['cam01']['record'] and not configs['cam01hd']['record']
    b=app.add_camera({'label':'Single','sd':'rtsp://localhost/stream','mode':'OFF','confirm':'ADD'}); assert b['name']=='cam02' and 'cam02hd' not in configs
    assert 'fake-secret' not in json.dumps(app.status()) and (d/'state/cameras.json').stat().st_mode&0o777==0o600
    print('PASS two-stream and single-stream add; secret not in status')
    app.mode({'camera':'cam01','mode':'HD','confirm':'APPLY','acceptHD':True}); assert configs['cam01hd']['record']
    configs.clear(); app=server.NVR(cfg); app.reconcile_cameras(); assert configs['cam01hd']['record'] and not configs['cam01']['record'] and 'cam02hd' not in configs
    print('PASS registry and HD mode survive simulated restart')
    try:app.add_camera({'label':'bad','sd':'http://localhost','confirm':'ADD'});raise AssertionError('invalid source accepted')
    except server.Problem:pass
    try:app.mode({'camera':'cam02','mode':'HD','confirm':'APPLY','acceptHD':True});raise AssertionError('missing HD accepted')
    except server.Problem:pass
    print('PASS input validation')
    now=time.time(); rows=[{'path':'cam01hd','playable':True,'start':now-180+i*60,'duration':60,'allocated':6000000} for i in range(2)]
    cams=app.status()['cameras']; f=app.forecast(rows,configs,cams,app.settings,True); assert f['bytesPerSecond']==100000 and f['estimatedRetentionSeconds']==1800 and f['untilQuotaSeconds']>0
    print('PASS retention estimate with 30-minute cap')
