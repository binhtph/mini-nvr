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
    # Regression: one offline/unrecorded stream or older (>30m) segments must not zero out host forecast.
    app.mode({'camera':'cam02','mode':'SD','confirm':'APPLY'})
    cams2=app.status()['cameras']
    f_partial=app.forecast(rows,configs,cams2,app.settings,True)
    assert f_partial['sampleMissing'] is True and f_partial['bytesPerSecond']==100000 and f_partial['estimatedRetentionSeconds']==1800 and f_partial['untilQuotaSeconds']>0
    older_rows=[{'path':'cam01hd','playable':True,'start':now-7200+i*60,'duration':60,'allocated':6000000} for i in range(2)]
    f_old=app.forecast(older_rows,configs,cams2,app.settings,True)
    assert f_old['bytesPerSecond']==100000 and f_old['estimatedRetentionSeconds']==1800 and f_old['untilQuotaSeconds']>0
    # Admin-only camera details returns RTSP URLs while status() stays credential-free, and admin session TTL is 60 min (3600s).
    details=app.camera_details({'camera':'cam01'})
    assert details['sd']=='rtsp://test:fake-secret@localhost/102' and details['hd']=='rtsp://test:fake-secret@localhost/101'
    assert 'fake-secret' not in json.dumps(app.status())
    tok=app.admin_login({'adminPassword':'test-password'})
    key=hashlib.sha256(tok.encode()).hexdigest()
    idle_exp,abs_exp=app.admin_sessions[key]
    assert 3590 <= idle_exp - time.monotonic() <= 3605 and 28790 <= abs_exp - time.monotonic() <= 28805
    print('PASS forecast partial-stream/wide-window fallback, admin camera_details isolation and 60-minute session TTL')
