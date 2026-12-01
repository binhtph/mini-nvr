#!/usr/bin/env python3
"""Read-only motion checks, conservative fallback, schedule, stale response, independent sources."""
import datetime as dt, json, tempfile, time
from pathlib import Path
import server

class Fixture:
    def __init__(self,p):
        self.state=p;self.registry={f'cam{i:02d}':{'sd':f'rtsp://test/{i}','hd':f'rtsp://test/{i}hd','channel':str(i)} for i in range(1,4)};self.legacy=[]

def make_schedule(ch,ranges):
    blocks=''.join(f'<TimeBlock><dayOfWeek>{day}</dayOfWeek><TimeRange><beginTime>{a}</beginTime><endTime>{b}</endTime></TimeRange></TimeBlock>' for day,a,b in ranges)
    return server.isapi_xml(f'<Schedule xmlns="http://www.isapi.org/ver20/XMLSchema"><id>VMD_video{ch}</id><eventType>VMD</eventType><videoInputChannelID>{ch}</videoInputChannelID><TimeBlockList>{blocks}</TimeBlockList></Schedule>'.encode())

def xml(ch,kind='VMD',state='active'):
    return f'<EventNotificationAlert><channelID>{ch}</channelID><dateTime>{dt.datetime.now(server.TZ).isoformat()}</dateTime><eventType>{kind}</eventType><eventState>{state}</eventState></EventNotificationAlert>'.encode()

with tempfile.TemporaryDirectory() as t:
    app=Fixture(Path(t));m=server.EventManager(app)
    data={'confirm':'SAVE EVENT','enabled':True,'name':'DVR1','url':'https://dvr.example:8444','username':'viewer','password':'secret-example','tls':'pin','pin':'sha256//'+'A'*43+'=','mapping':{'cam01':1,'cam02':2},'post':30}
    f=m.feeds[m.save(data)['id']];g=m.feeds[m.save({**data,'name':'DVR2','url':'https://dvr2.example','mapping':{'cam03':1}})['id']]
    full=[(d,'00:00','24:00') for d in range(1,8)]; values={1:(True,True,full),2:(False,True,full)}; seen=[]
    def read(cfg,path):
        seen.append(path);ch=int(path.rsplit('/',1)[-1].split('-')[-1].split('video')[-1]) if 'motionDetection' not in path or 'schedules' in path else int(path.split('/')[-2])
        motion,center,sched=values[ch]
        if path.endswith('/motionDetection'):
            if motion is None:raise server.Problem('curl exit 22')
            return server.isapi_xml(f'<MotionDetection xmlns="http://www.isapi.org/ver20/XMLSchema"><enabled>{str(motion).lower()}</enabled></MotionDetection>'.encode())
        if '/triggers/' in path:
            if center is None:raise server.Problem('curl exit 22')
            return server.isapi_xml(f'<EventTrigger><id>VMD-{ch}</id><eventType>VMD</eventType><videoInputChannelID>{ch}</videoInputChannelID><EventTriggerNotificationList><EventTriggerNotification><notificationMethod>{"center" if center else "record"}</notificationMethod></EventTriggerNotification></EventTriggerNotificationList></EventTrigger>'.encode())
        if sched is None:raise server.Problem('curl exit 22')
        return make_schedule(ch,sched)
    f.read_xml=read;g.read_xml=read
    for x in (f,g):x.message(xml(0,'videoloss','inactive'),x.generation)
    def check(x,c,ch):x.check_camera(c,ch,x.cfg,x.generation,x.check_revision,x.identity(c))
    assert f.desired('cam01','EVENT_HD')=='SD' and f.health('cam01')['state']=='UNKNOWN'
    check(f,'cam01',1);check(f,'cam02',2);check(g,'cam03',1)
    assert f.health('cam01')['state']=='READY' and f.health('cam02')['state']=='DVR_OFF'
    assert f.desired('cam01','EVENT_HD')=='OFF' and f.desired('cam02','EVENT_HD')=='SD'
    assert m.status()['cameras']['cam02']['fallback'] and not m.status()['cameras']['cam03']['fallback']
    values[1]=(True,False,full);check(f,'cam01',1);assert f.health('cam01')['state']=='CENTER_OFF'
    assert g.health('cam03')['state']=='READY'
    values[1]=(True,True,None);check(f,'cam01',1);assert f.health('cam01')['state']=='UNKNOWN' and f.desired('cam01','EVENT_SD')=='SD'
    assert f.health('cam01')['motion'] is True
    values[1]=(True,True,[]);check(f,'cam01',1);assert f.health('cam01')['state']=='SCHEDULE_OFF'
    today=dt.datetime.now(server.TZ).isoweekday();values[1]=(True,True,[(today,'00:00','24:00')]);check(f,'cam01',1);assert f.health('cam01')['schedule']=='ARMED'
    f.clock=None;assert f.health('cam01')['state']=='UNKNOWN'
    f.message(xml(1),f.generation);assert f.desired('cam01','SD_EVENT_HD')=='BOTH' and f.last_motion('cam01') is not None
    assert not m.status()['cameras']['cam01']['fallback']
    f.expire(time.monotonic()+31);assert f.last_motion('cam01') is not None
    values[1]=(True,True,full);check(f,'cam01',1)
    assert f.health('cam01',time.monotonic()+601)['state']=='UNKNOWN'
    rev=f.check_revision;m.save({'action':'check','id':f.id,'confirm':'SAVE EVENT'});assert f.health('cam01')['state']=='UNKNOWN' and g.health('cam03')['state']=='READY'
    f.check_camera('cam01',1,f.cfg,f.generation,rev,f.identity('cam01'));assert f.health('cam01')['state']=='UNKNOWN'
    check(f,'cam01',1);assert f.health('cam01')['state']=='READY'
    f.last=time.monotonic()-100;assert f.desired('cam01','EVENT_HD')=='SD'
    assert 'secret-example' not in json.dumps(m.status())
    assert b'pinnedpubkey' in f.curl_config(f.cfg,'/ISAPI/Event/triggers/VMD-1') and b'/alertStream' not in f.curl_config(f.cfg,'/ISAPI/Event/triggers/VMD-1')
    assert all(p.startswith('/ISAPI/') for p in seen)
    print('PASS read-only XML health, DVR_OFF, CENTER_OFF, unsupported API, schedule, stale/late check, VMD override, source isolation, fallback, no secret leakage')
