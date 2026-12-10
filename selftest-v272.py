#!/usr/bin/env python3
"""v2.7.2: isolated provider lifecycle, actual local HTTP/WS, actual FFmpeg frames, MQTT mock."""
import json, time, tempfile, threading, subprocess, urllib.request, urllib.error, sys, types, os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import server

def reject(fn,code=None):
    try:fn()
    except server.Problem as e:
        if code is not None:assert e.code==code,e
    else:raise AssertionError('Expected rejection')

def until(fn,seconds=5):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if fn():return
        time.sleep(.05)
    raise AssertionError('Condition timeout')

def mock(endpoint,payload=None):
    if endpoint.startswith('/config/paths/list'):return {'items':list(paths.values())}
    if endpoint.startswith('/paths/list'):return {'items':[]}
    p=endpoint.rsplit('/',1)[1]
    if '/add/' in endpoint:paths[p]={'name':p,**payload};return {}
    if '/patch/' in endpoint:paths[p].update(payload);return {}
    if '/delete/' in endpoint:paths.pop(p,None);return {}
    raise AssertionError(endpoint)
server.mtx=mock;server.disk=lambda p:{'free':30*server.GIB,'used':2*server.GIB,'total':32*server.GIB};paths={}

def config(root):
    root.mkdir();(root/'rec').mkdir();(root/'lock').touch()
    return dict(fresh=True,recordings=str(root/'rec'),mount='/',hardGiB=20,state=str(root/'state'),cache=str(root/'cache'),lock=str(root/'lock'),adminHash='unused')

def run():
    with tempfile.TemporaryDirectory() as td:
        d=Path(td);cfg=config(d/'a');n=server.NVR(cfg)
        for i in range(1,11):n.add_camera(dict(label='Test'+str(i),channel=str(i),sd=f'rtsp://localhost/{i}02',hd=f'rtsp://localhost/{i}01',mode='SD',confirm='ADD'))
        m=n.events
        def add(p,c,**kw):
            r=m.save(dict(provider=p,name=p,enabled=True,mapping=c,confirm='SAVE EVENT',**kw));return m.feeds[r['id']]
        sw=add('software',{'cam01':'SD'});ha=add('homeassistant',{'cam02':'binary_sensor.motion','cam03':'binary_sensor.motion'},url='http://localhost:8123',password='fake-ha-token');mq=add('mqtt',{'cam04':'sensor/motion'},url='mqtt://localhost:1883');wh=add('webhook',{'cam05':'motion'},password='w'*48);on=add('onvif',{'cam06':'token1'},url='http://localhost:80/onvif/events_service',username='viewer',password='fake-onvif-password');man=add('manual',{'cam07':'manual'});legacy=add('isapi',{'cam08':1},url='https://localhost:8444',username='viewer',password='fake-isapi-password')
        reject(lambda:add('software',{'cam02':'SD'}),409);reject(lambda:add('software',{'cam01':'SD','cam02':'SD'}));reject(lambda:add('webhook',{},password='short'))
        for c in n.cams[:8]:n.mode(dict(camera=c,mode='SD_EVENT_HD',acceptHD=True,confirm='APPLY'))
        assert m.desired('cam01','EVENT_HD')=='SD';sw.touch(sw.generation);sw.signal('cam01',False,sw.generation);assert m.desired('cam01','EVENT_HD')=='OFF'
        sw.signal('cam01',True,sw.generation);assert m.desired('cam01','SD_EVENT_HD')=='BOTH';sw.signal('cam01',False,sw.generation);assert m.desired('cam01','SD_EVENT_HD')=='BOTH';sw.active['cam01']['until']=time.monotonic()-1;assert m.desired('cam01','SD_EVENT_HD')=='SD';assert m.intervals('cam01',0,time.time()+1)
        sw.signal('cam01',True,sw.generation-1);assert m.desired('cam01','EVENT_HD')=='OFF'
        ha.touch(ha.generation);ha.deliver(ha.cfg,ha.generation,'binary_sensor.motion','on');assert m.desired('cam02','EVENT_HD')==m.desired('cam03','EVENT_HD')=='HD';ha.deliver(ha.cfg,ha.generation,'binary_sensor.motion','unavailable');assert m.desired('cam02','EVENT_HD')=='SD'
        mq.touch(mq.generation);mq.deliver(mq.cfg,mq.generation,'sensor/motion','ON',1);assert m.desired('cam04','EVENT_HD')=='HD';mq.last_state['cam04']=(time.monotonic()-2,1);assert m.desired('cam04','EVENT_HD')=='SD'
        assert m.desired('cam07','EVENT_HD')=='OFF';m.trigger_manual(dict(camera='cam07',seconds=60));assert m.desired('cam07','EVENT_HD')=='HD';m.trigger_manual(dict(camera='cam07',action='stop'));assert m.desired('cam07','EVENT_HD')=='OFF'
        sw.signal('cam01',True,sw.generation);m.trigger_manual(dict(camera='cam01',seconds=60));m.trigger_manual(dict(camera='cam01',action='stop'));assert m.desired('cam01','EVENT_HD')=='HD'
        print('PASS providers, mapping isolation, active/OFF/post, stale generation, HA unavailable, MQTT lease, manual overlay',flush=True)
        # HTTP webhook exercises real loopback route/auth without Nginx; admin routes unchanged.
        srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=n;threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/nvr/events/webhook/{wh.id}'
        def hook(token='w'*48,**kw):
            payload=dict(camera='cam05',state='pulse',timestamp=time.time(),id='event-unique-1');payload.update(kw)
            req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-NVR-Event-Token':token})
            try:
                with urllib.request.urlopen(req,timeout=3) as r:return r.status,json.load(r)
            except urllib.error.HTTPError as e:return e.code,{}
        try:
            assert hook('wrong')[0]==403;assert hook(camera='cam04')[0]==400;assert hook(timestamp=time.time()-100)[0]==400
            assert hook()[0]==200;assert hook()[1]['duplicate'];assert m.desired('cam05','EVENT_HD')=='HD';assert hook(id='event-unique-2')[0]==429
        finally:srv.shutdown();srv.server_close()
        assert not any(x in json.dumps(m.status())+json.dumps(m.details({'id':ha.id})) for x in ('fake-ha-token','fake-isapi-password','w'*48,'fake-onvif-password'))
        print('PASS real HTTP webhook token, replay, timestamp, mapping, rate limit and no secrets in status',flush=True)
        # ONVIF real curl SOAP local mock, including capability URL rewrite and reference parameters.
        server.ONVIF_RENEW_INTERVAL=.3
        calls=[];body_xml='<NotificationMessage><Topic>tns:RuleEngine/CellMotionDetector/Motion</Topic><Message><Source><SimpleItem Name="VideoSourceConfigurationToken" Value="token1"/></Source><Data><SimpleItem Name="IsMotion" Value="true"/></Data></Message></NotificationMessage>'
        class Soap(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                raw=self.rfile.read(int(self.headers['Content-Length']));root=server.ET.fromstring(raw);names=[x.tag.rsplit('}',1)[-1] for x in root.iter()];calls.append((self.path,names));assert 'UsernameToken' in names and 'Password' in names
                if 'GetCapabilities' in names:out='<Capabilities><Events><XAddr>http://192.0.2.7/onvif/events_service</XAddr></Events></Capabilities>'
                elif 'CreatePullPointSubscription' in names:out='<SubscriptionReference xmlns:a="http://www.w3.org/2005/08/addressing"><a:Address>http://192.0.2.7/pull?token=1</a:Address><a:ReferenceParameters><Identifier>test</Identifier></a:ReferenceParameters></SubscriptionReference>'
                elif 'PullMessages' in names:assert 'Identifier' in names;out=body_xml
                else:out='<OK/>'
                raw=('<Envelope><Body>'+out+'</Body></Envelope>').encode();self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        ss=ThreadingHTTPServer(('127.0.0.1',0),Soap);threading.Thread(target=ss.serve_forever,daemon=True).start();oc={**on.cfg,'url':f'http://127.0.0.1:{ss.server_port}/onvif/device_service','nat':True};gen=on.generation
        reject(lambda:on.onvif_target(oc['url'],'http://192.0.2.7/pull',False))
        errors=[]
        def loop():
            try:on.onvif(oc,gen)
            except Exception as e:errors.append(str(e))
        th=threading.Thread(target=loop,daemon=True);th.start()
        try:
            until(lambda:m.desired('cam06','EVENT_HD')=='HD');until(lambda:any('Renew' in names for _,names in calls));on.generation+=1;th.join(4);assert not th.is_alive() and not errors,errors;assert any('Unsubscribe' in names for _,names in calls);assert any(path=='/pull?token=1' for path,_ in calls)
        finally:ss.shutdown();ss.server_close()
        print('PASS actual local SOAP GetCapabilities/GetEventProperties/Subscribe/Sync/Pull/Renew/Unsubscribe, NAT explicit, token mapping',flush=True)
        # HA real WebSocket loopback. Skip only if optional test server package absent.
        try:from websockets.sync.server import serve
        except ImportError:print('SKIP HA websocket test server dependency',flush=True)
        else:
            def handle(ws):
                ws.send(json.dumps({'type':'auth_required'}));assert json.loads(ws.recv())['access_token']=='fake-ha-token';ws.send(json.dumps({'type':'auth_ok'}));assert json.loads(ws.recv())['type']=='subscribe_events';assert json.loads(ws.recv())['type']=='get_states';ws.send(json.dumps({'type':'result','id':1,'success':True}));ws.send(json.dumps({'type':'result','id':2,'success':True,'result':[{'entity_id':'binary_sensor.motion','state':'on'}]}));time.sleep(.5);ws.send(json.dumps({'type':'event','id':1,'event':{'data':{'entity_id':'binary_sensor.motion','new_state':{'state':'off'}}}}));time.sleep(1)
            with serve(handle,'127.0.0.1',0) as wsrv:
                threading.Thread(target=wsrv.serve_forever,daemon=True).start();hcfg={**ha.cfg,'url':f'ws://127.0.0.1:{wsrv.socket.getsockname()[1]}'};errs=[]
                def hloop():
                    try:ha.ha(hcfg,ha.generation)
                    except Exception as e:errs.append(type(e).__name__)
                ht=threading.Thread(target=hloop,daemon=True);ht.start();until(lambda:ha.levels.get('cam02') is True);assert m.details({'id':ha.id})['entities']==['binary_sensor.motion'];assert 'entities' not in m.status()['sources'][1];until(lambda:ha.levels.get('cam02') is False);ha.generation+=1;ht.join(4);assert not ht.is_alive()
            print('PASS real local HA websocket auth, subscription, snapshot, state change and fanout',flush=True)
        # MQTT fake transport verifies callback paths; real broker/library not required.
        class Client:
            def connect(self,*a,**k):self.on_connect(self,None,None,0);return 0
            def subscribe(self,topics):assert topics==[('sensor/motion',1)];self.on_subscribe(self,None,1,[1])
            def loop(self,timeout):
                self.on_message(self,None,types.SimpleNamespace(topic='sensor/motion',payload=b'ON',retain=True));assert mq.levels.get('cam04') is not True
                self.on_message(self,None,types.SimpleNamespace(topic='sensor/motion',payload=b'ON',retain=False));assert mq.levels['cam04'];mq.generation+=1;return 0
            def disconnect(self):pass
        pkg=types.ModuleType('paho');mod=types.ModuleType('paho.mqtt');cli=types.ModuleType('paho.mqtt.client');cli.Client=Client;pkg.mqtt=mod;mod.client=cli;sys.modules.update({'paho':pkg,'paho.mqtt':mod,'paho.mqtt.client':cli});mq.reset();mq.mqtt(mq.cfg,mq.generation)
        print('PASS MQTT callback mock, retained ignored, live state accepted (no real broker)',flush=True)
        # Real FFmpeg decode and grayscale frame processing, no live RTSP server needed.
        raw=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=768x432:rate=10','-t','3','-vf','fps=2,scale=320:180,format=gray','-threads','1','-c:v','rawvideo','-f','rawvideo','pipe:1'],timeout=12);size=320*180;frames=[raw[i:i+size] for i in range(0,len(raw),size)];assert len(frames)==6;assert server.motion_score(frames[0],frames[0])==0;assert any(server.motion_score(a,b)>0 for a,b in zip(frames,frames[1:]));assert server.motion_score(bytes(32),bytes([255])*32)==1
        print('PASS real FFmpeg 768x432/10fps -> gray 320x180/2fps; score math',flush=True)
        # Exercise the complete worker pipe/selector/confirmation/stop with real FFmpeg.
        # Substitute only the RTSP input transport with a deterministic local synthetic source.
        second = add('software', {'cam09': 'SD'})
        n.mode(dict(camera='cam09',mode='SD_EVENT_HD',acceptHD=True,confirm='APPLY'))
        orig_popen = server.subprocess.Popen
        children, errors, workers = [], [], []
        sw.finish_all()
        sw.reset()
        sw.last = 0

        def popen(argv, *args, **kwargs):
            if any(arg in argv for arg in ('rtsp://127.0.0.1:8554/cam01', 'rtsp://127.0.0.1:8554/cam09')):
                first = argv.index('-rtsp_transport')
                last = argv.index('-i') + 2
                source = "nullsrc=s=768x432:r=2,geq=lum='if(mod(N,2),235,16)':cb=128:cr=128"
                argv = argv[:first] + ['-re', '-f', 'lavfi', '-i', source] + argv[last:]
                child = orig_popen(argv, *args, **kwargs)
                children.append(child)
                return child
            return orig_popen(argv, *args, **kwargs)

        def run_software(feed):
            try:
                feed.software(feed.cfg, feed.generation)
            except Exception as exc:
                errors.append(str(exc))

        server.subprocess.Popen = popen
        try:
            for feed in (sw, second):
                thread = threading.Thread(target=run_software, args=(feed,), daemon=True)
                workers.append((feed, thread))
                thread.start()
            until(lambda: all(m.desired(cam, 'EVENT_HD') == 'HD' for cam in ('cam01','cam09')), 10)
            assert len(children) == 2 and all(p.poll() is None for p in children)
            assert all(feed.score is not None and feed.score > .03 for feed, _ in workers)
            assert not server.SOFTWARE_SLOTS.acquire(False)

            second_config = second.cfg.copy()
            def action(feed, name):
                return m.save({'id':feed.id, 'action':name, 'confirm':'SAVE EVENT'})
            action(second,'disable')
            workers[1][1].join(4)
            assert not workers[1][1].is_alive() and workers[0][1].is_alive()
            assert not m.software_input_required('cam09','EVENT_HD')
            assert m.desired('cam09','EVENT_HD') == 'SD'
            assert server.SOFTWARE_SLOTS.acquire(False)
            server.SOFTWARE_SLOTS.release()
            reject(lambda: action(second,'test'))
            action(second,'enable')
            assert second.cfg == second_config and json.loads(second.path.read_text()) == second_config
            assert m.software_input_required('cam09','EVENT_HD')
            action(second,'delete')
            assert not second.path.exists() and not second.history_path.exists() and second.id not in m.feeds
        finally:
            for feed, thread in workers:
                feed.generation += 1
                thread.join(4)
            server.subprocess.Popen = orig_popen
        assert not errors and all(not thread.is_alive() for _, thread in workers), errors
        assert all(p.poll() is not None for p in children)
        print('PASS two simultaneous software motion workers with real FFmpeg synthetic frames; slot release, disable/restore, fallback, cleanup (RTSP input substituted)',flush=True)
        pack=n.export_config({'backupPassword':'test-backup-secret'});paths.clear();n2=server.NVR(config(d/'b'));result=n2.import_config({'backup':pack,'backupPassword':'test-backup-secret','confirm':'RESTORE'});assert result['eventSourcesRestored']==7;assert all(not f.cfg['enabled'] for f in n2.events.feeds.values());assert n2.events.desired('cam01','EVENT_HD')=='SD';assert n2.events.feeds[wh.id].cfg['password']=='w'*48
        print('PASS all 7 provider configs encrypted export/import disabled, fallback after migration',flush=True)

if __name__=='__main__':run()
