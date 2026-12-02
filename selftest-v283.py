#!/usr/bin/env python3
"""Mock MediaMTX, real loopback Admin/CSRF HTTP and file-lock tests."""
import copy,fcntl,hashlib,json,tempfile,threading,time,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
import server
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);(d/'rec').mkdir();(d/'lock').touch();(d/'maint').touch()
 cfg=dict(fresh=False,recordings=str(d/'rec'),mount='/',hardGiB=20,state=str(d/'state'),cache=str(d/'cache'),lock=str(d/'lock'),adminHash='00'*16+':'+hashlib.pbkdf2_hmac('sha256',b'test-password',bytes(16),300000).hex(),_configFile=str(d/'state/mini-nvr.json'))
 app=server.NVR(cfg);srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=app;threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/nvr/'
 def req(route,body=None,cookie='',csrf=True,origin=None):
  h={'Content-Type':'application/json'}
  if csrf:h['X-NVR-Action']='1'
  if cookie:h['Cookie']=cookie
  if origin:h['Origin']=origin
  try:
   with urllib.request.urlopen(urllib.request.Request(url+route,data=None if body is None else json.dumps(body).encode(),headers=h),timeout=25) as r:return r.status,json.load(r),dict(r.headers)
  except urllib.error.HTTPError as e:return e.code,json.load(e),dict(e.headers)
 conf={p:dict(name=p,source='rtsp://secret:password@localhost/'+p,record=not p.endswith('hd'),sourceOnDemand=p.endswith('hd'),sourceOnDemandCloseAfter='10s') for p in app.paths};before=copy.deepcopy(conf);calls=[];fail='';ts=server.iso(time.time()+2)
 def fake(endpoint,payload=None):
  p=endpoint.rsplit('/',1)[1]
  if endpoint.startswith('/config/paths/get/'):return copy.deepcopy(conf[p])
  if endpoint.startswith('/paths/get/'):return {'online':True,'onlineTime':server.iso(time.time()+1)}
  if endpoint.startswith('/config/paths/patch/'):
   calls.append((p,payload.copy()));assert list(payload)==['sourceOnDemandCloseAfter']
   if fail=='restore' and payload['sourceOnDemandCloseAfter']=='10s':raise server.Problem('mock fail',503)
   conf[p].update(payload)
   if fail=='first' and payload['sourceOnDemandCloseAfter']=='11s':raise server.Problem('mock ambiguous',503)
   return {}
  raise AssertionError(endpoint)
 route='cameras/reconnect';data={'path':'cam01','confirm':'RECONNECT cam01'}
 try:
  with patch.object(server,'SERVICE_MAINT_LOCK',str(d/'maint')),patch.object(server,'mtx',fake),patch.object(server,'disk',return_value={'free':30*server.GIB}),patch.object(server,'service_inspect_mtx',return_value={'State':{'Running':True}}),patch.object(app,'guard'):
   assert req(route,data)[0]==403
   _,_,h=req('auth/login',{'adminPassword':'test-password'});cookie=h['Set-Cookie'].split(';')[0]
   assert req(route,data,cookie,csrf=False)[0]==403 and req(route,data,cookie,origin='http://evil.invalid')[0]==403
   for path in ['cam99','../../etc','cam01;reboot',None,[]]:assert req(route,{'path':path,'confirm':'RECONNECT '+str(path)},cookie)[0] in (400,404)
   assert not calls
   with open(d/'maint','r') as f:
    fcntl.flock(f,fcntl.LOCK_EX);assert req(route,data,cookie)[0]==409
   app.mode_lock.acquire()
   try:assert req(route,data,cookie)[0]==409
   finally:app.mode_lock.release()
   with patch.object(server,'service_job',return_value={'state':'queued'}):assert req(route,data,cookie)[0]==409
   with patch.object(app,'guard',side_effect=server.Problem('bad storage',503)):assert req(route,data,cookie)[0]==503
   assert not calls
   code,j,_=req(route,data,cookie);assert code==200 and j['state']=='online' and 'secret' not in str(j);assert conf==before and calls==[('cam01',{'sourceOnDemandCloseAfter':'11s'}),('cam01',{'sourceOnDemandCloseAfter':'10s'})];assert req(route,data,cookie)[0]==409
   app.last_reconnect_at=-1000;fail='first';assert req(route,data,cookie)[0]==503 and conf==before
   app.last_reconnect_at=-1000;fail='restore';assert req(route,data,cookie)[0]==503 and conf['cam01']['sourceOnDemandCloseAfter']=='11s';assert all(conf[p]==before[p] for p in conf if p!='cam01');conf=copy.deepcopy(before)
   app.last_reconnect_at=-1000;fail='';hd={'path':'cam01hd','confirm':'RECONNECT cam01hd'};code,j,_=req(route,hd,cookie);assert code==200 and j['state']=='online' and conf==before;assert calls[-2:]==[('cam01hd',{'sourceOnDemandCloseAfter':'11s'}),('cam01hd',{'sourceOnDemandCloseAfter':'10s'})]
   app.last_reconnect_at=-1000
   def idle(ep,payload=None):return {'online':False} if ep.startswith('/paths/get/') else fake(ep,payload)
   with patch.object(server,'mtx',idle):code,j,_=req(route,hd,cookie);assert code==200 and j['state']=='ondemand' and conf==before
   print('PASS real loopback auth/CSRF, allowlist, maintenance/mode locks, storage guard, cooldown, single-path SD/HD, original config restore, ambiguous/failed restoration, OnDemand idle (mock MediaMTX)')
 finally:srv.shutdown();srv.server_close()
