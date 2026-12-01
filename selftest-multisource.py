#!/usr/bin/env python3
"""Multi-DVR mapping isolation, legacy migration, credential protection and encrypted restore."""
import json,tempfile,time,hashlib
from pathlib import Path
import server

def xml(ch,kind='VMD',state='active'):
    return f'<EventNotificationAlert><channelID>{ch}</channelID><eventType>{kind}</eventType><eventState>{state}</eventState></EventNotificationAlert>'.encode()

def mock(endpoint,payload=None):
    if endpoint.startswith('/config/paths/list'): return {'items':list(configs.values())}
    if endpoint.startswith('/paths/list'):return {'items':[]}
    p=endpoint.rsplit('/',1)[1]
    if '/add/' in endpoint:configs[p]={'name':p,**payload};return {}
    if '/patch/' in endpoint:configs[p].update(payload);return {}
    if '/delete/' in endpoint:configs.pop(p,None);return {}
    raise AssertionError(endpoint)
server.mtx=mock;server.disk=lambda p:{'free':30*server.GIB,'used':2*server.GIB,'total':32*server.GIB}
configs={}
with tempfile.TemporaryDirectory() as t:
    d=Path(t)
    def make(n):
        x=d/n;x.mkdir();(x/'rec').mkdir();(x/'lock').touch();return {'fresh':True,'recordings':str(x/'rec'),'mount':'/','hardGiB':20,'state':str(x/'config'),'cache':str(x/'cache'),'lock':str(x/'lock'),'adminHash':'unused'}
    cfg=make('original');app=server.NVR(cfg)
    for i in range(1,4):app.add_camera({'label':f'Test{i}','channel':'1','sd':f'rtsp://localhost/{i}02','hd':f'rtsp://localhost/{i}01','mode':'SD','confirm':'ADD'})
    old=server.EventFeed(app);data={'confirm':'SAVE EVENT','enabled':True,'url':'https://dvr1.example:8444','name':'DVR1','username':'viewer','password':'fake-secret-1','tls':'verify','mapping':{'cam01':1},'post':30};old.save(data)
    # Original v2.7 config lacks name/enabled.
    raw=json.loads(old.path.read_text());raw.pop('name');raw.pop('enabled');server.atomic_json(old.path,raw)
    app=server.NVR(cfg);mgr=app.events;assert mgr.details({'id':'legacy'})['name']=='Hikvision DVR';assert mgr.mapped('cam01')
    sid=mgr.save({**data,'name':'DVR2','url':'https://dvr2.example:8444','password':'fake-secret-2','mapping':{'cam02':1},'post':45})['id'];f1=mgr.feeds['legacy'];f2=mgr.feeds[sid]
    try:mgr.save({**data,'name':'Duplicate','mapping':{'cam01':2}});raise AssertionError('duplicate mapping')
    except server.Problem:pass
    try:mgr.save({**data,'id':sid,'password':'','mapping':{'cam02':1}});raise AssertionError('credential reuse on different origin')
    except server.Problem:pass
    for c in ('cam01','cam02'):app.mode({'camera':c,'mode':'SD_EVENT_HD','acceptHD':True,'confirm':'APPLY'})
    t=time.monotonic();wall=time.time();f1.message(xml(1),f1.generation,t,wall);f2.message(xml(0,'videoloss','inactive'),f2.generation,t,wall)
    assert mgr.desired('cam01','SD_EVENT_HD',t)=='BOTH' and mgr.desired('cam02','SD_EVENT_HD',t)=='SD'
    f2.message(xml(1),f2.generation,t+1,wall+1);assert mgr.desired('cam02','EVENT_HD',t+1)=='HD'
    f1.last=t-36;assert mgr.desired('cam01','EVENT_HD',t+1)=='SD' and mgr.desired('cam02','EVENT_HD',t+1)=='HD'
    assert mgr.status()['cameras']['cam01']['connected']==False and mgr.status()['cameras']['cam02']['connected']==True
    assert 'fake-secret' not in json.dumps(app.status()) and 'fake-secret' not in json.dumps(mgr.details({'id':sid}))
    print('PASS legacy migration; same channel across two sources isolated; fallback per source; duplicate mapping rejected; no public secrets')
    pack=app.export_config({'backupPassword':'strong-test-password'});assert 'fake-secret' not in json.dumps(pack)
    configs.clear();app2=server.NVR(make('restored'));r=app2.import_config({'backup':pack,'backupPassword':'strong-test-password','confirm':'RESTORE'});assert r['eventSourcesRestored']==2
    assert len(app2.events.status()['sources'])==2 and not any(x['enabled'] for x in app2.events.status()['sources'])
    assert app2.events.feeds[sid].cfg['password']=='fake-secret-2' and app2.events.desired('cam02','EVENT_HD')=='SD'
    detail=app2.events.details({'id':sid});app2.events.save({**detail,'enabled':True,'password':'','confirm':'SAVE EVENT'});assert app2.events.feeds[sid].cfg['enabled']
    r=app2.import_config({'backup':pack,'backupPassword':'strong-test-password','confirm':'RESTORE'});assert r['eventSourcesSkipped']==2 and app2.events.feeds[sid].cfg['enabled']
    app2.events.save({'id':sid,'action':'disable','confirm':'SAVE EVENT'});assert app2.events.feeds[sid].cfg['password']=='fake-secret-2'
    app2.events.save({'id':sid,'action':'delete','confirm':'SAVE EVENT'});assert sid not in app2.events.feeds and not (app2.state/('event-source-'+sid+'.json')).exists()
    print('PASS encrypted source credentials restore disabled; merge preserves existing sources; edit blank password; disable retains, delete removes')
