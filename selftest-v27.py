#!/usr/bin/env python3
"""Event mode regression; mocked MediaMTX, actual XML, no real DVR or writes to deployment."""
import datetime as dt, tempfile, time, json, hashlib
from pathlib import Path
import server
from unittest.mock import Mock

server.RecordingDemand=Mock(side_effect=lambda _path:Mock())

def xml(ch,kind='VMD',state='active'):
    return f'<EventNotificationAlert version="1.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"><channelID>{ch}</channelID><eventType>{kind}</eventType><eventState>{state}</eventState><activePostCount>1</activePostCount></EventNotificationAlert>'.encode()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp); (d/'rec').mkdir(); (d/'lock').touch()
    cfg={'fresh':True,'recordings':str(d/'rec'),'mount':'/','hardGiB':20,'state':str(d/'state'),'cache':str(d/'cache'),'lock':str(d/'lock'),'adminHash':'unused'}
    configs={}; patches=[]
    def mock(endpoint,payload=None):
        if endpoint.startswith('/config/paths/list'): return {'items':list(configs.values())}
        if endpoint.startswith('/paths/list'): return {'items':[]}
        name=endpoint.rsplit('/',1)[1]
        if '/add/' in endpoint: configs[name]={'name':name,'recordDeleteAfter':'48h',**payload}; return {}
        if '/patch/' in endpoint: configs[name].update(payload);patches.append((name,payload.copy()));return {}
        if '/delete/' in endpoint: configs.pop(name,None);return {}
        raise AssertionError(endpoint)
    server.mtx=mock;server.disk=lambda p:{'free':30*server.GIB,'used':2*server.GIB,'total':32*server.GIB}
    app=server.NVR(cfg)
    for i in range(1,4): app.add_camera({'label':f'Test {i}','channel':str(i),'sd':f'rtsp://localhost/{i}02','hd':f'rtsp://localhost/{i}01','mode':'SD','confirm':'ADD'})
    manager=app.events; assert not manager.status()['configured']
    try:app.mode({'camera':'cam01','mode':'EVENT_HD','acceptHD':True,'confirm':'APPLY'});raise AssertionError('no mapping')
    except server.Problem:pass
    data={'enabled':True,'url':'https://dvr.example.net:8444','username':'viewer','password':'fake-secret"\\test','tls':'verify','post':30,'mapping':{'cam01':1,'cam02':2},'confirm':'SAVE EVENT'}
    sid=manager.save(data)['id']; feed=manager.feeds[sid]; assert (feed.path.stat().st_mode&0o777)==0o600;assert 'fake-secret' not in json.dumps(app.status()); assert 'dvr.example.net' not in json.dumps(app.status())
    assert b'insecure' not in feed.curl_config(feed.cfg)
    print('PASS safe defaults, explicit mapping, root-only config, no credentials in status')
    for c,m in [('cam01','SD_EVENT_HD'),('cam02','EVENT_HD')]:app.mode({'camera':c,'mode':m,'acceptHD':True,'confirm':'APPLY'})
    assert configs['cam01']['record'] and not configs['cam01hd']['record'] and configs['cam02']['record']
    t=time.monotonic(); wall=time.time(); gen=feed.generation
    feed.message(xml(0,'videoloss','inactive'),gen,t,wall)
    # Simulate verified DVR settings for this regression of the original recording controller.
    for c in ('cam01','cam02'):feed.checks[c]={'generation':gen,'revision':feed.check_revision,'identity':feed.identity(c),'mono':t,'wall':wall,'motion':True,'center':True,'ranges':[(d,0,86400) for d in range(1,8)],'errors':[]}
    assert feed.desired('cam02','EVENT_HD',t)=='OFF'; assert feed.desired('cam01','SD_EVENT_HD',t)=='SD'
    for i in range(8):feed.message(xml(1),gen,t+i,wall+i)
    feed.message(xml(0,'videoloss','inactive'),gen,t+16,wall+16)
    assert feed.desired('cam01','SD_EVENT_HD',t+36)=='BOTH'; assert feed.desired('cam01','SD_EVENT_HD',t+37)=='SD'
    assert feed.desired('cam02','EVENT_HD',t+20)=='OFF';assert feed.desired('cam01','SD_EVENT_HD',t+52)=='SD'
    feed.expire(t+37); assert len(feed.history)==1 and feed.history[0]['end']-feed.history[0]['start']==7
    print('PASS eight VMD messages -> one event, post 30s from last active, heartbeat no extension, channel isolation')
    # Realtime application through original MediaMTX API reconciliation.
    feed.message(xml(1),gen);app.reconcile_cameras();assert configs['cam01']['record'] and configs['cam01hd']['record'] and not configs['cam02']['record'] and not configs['cam02hd']['record'] and configs['cam03']['record']
    old=len(patches);app.reconcile_cameras();assert len(patches)==old
    feed.last=time.monotonic()-36;app.reconcile_cameras();assert configs['cam01']['record'] and not configs['cam01hd']['record'] and configs['cam02']['record'] and configs['cam03']['record']
    print('PASS actual reconcile transitions, no repeat patch, loss of heartbeat -> SD fallback, unaffected camera')
    month=dt.datetime.now(server.TZ).strftime('%Y-%m');day=dt.datetime.now(server.TZ).date().isoformat(); assert day in app.recording_calendar('cam01hd',month)['eventDays']; assert not app.recording_calendar('cam01hd',month)['days'];assert not app.recording_calendar('cam03',month)['eventDays']
    assert feed.intervals('cam01',wall-1,wall+10)
    print('PASS separate motion vs recorded calendar markers and history isolation')
    app2=server.NVR(cfg); assert app2.settings['modes']['cam01']=='SD_EVENT_HD';assert app2.events.desired('cam01','SD_EVENT_HD')=='SD';assert len(app2.events.feeds[sid].history)==1
    app2.events.save({'id':sid,'action':'disable','confirm':'SAVE EVENT'}); assert feed.path.exists() and app2.events.desired('cam02','EVENT_HD')=='SD'
    print('PASS restart fallback, persisted history, disable keeps credentials, fallback SD')
    app.events.save({**data,'id':sid}); app.registry['cam01']['sd']='rtsp://localhost/different';assert not app.events.mapped('cam01');assert app.events.desired('cam01','SD_EVENT_HD')=='SD'
    print('PASS edited source invalidates stale mapping')
