#!/usr/bin/env python3
"""Log API regression: real loopback auth, subprocess bounds, mocked host logs."""
import hashlib,json,sys,tempfile,threading,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
import server
assert '[URL REDACTED]' in server.redact_log('ERR rtsp://user:pass@host/path')
for msg in ['password=MyPass','token: abcdef','Authorization: Basic ABCDEF','CAM01=secret','cookie: secret']:
 assert server.redact_log(msg)=='[Sensitive log line omitted]',msg
assert server.read_log_command([sys.executable,'-c','print("INFO test")'])=={'ok':True,'text':'INFO test','truncated':False}
r=server.read_log_command([sys.executable,'-c','print("X"*200000)']);assert r['truncated'] and len(r['text'])<=server.LOG_LIMIT
assert not server.read_log_command([sys.executable,'-c','import time;time.sleep(5)'],timeout=.1)['ok']
assert not server.read_log_command(['/not/a/program'])['ok']
print('PASS real subprocess output cap, timeout, missing command, redaction')
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);(d/'rec').mkdir();(d/'lock').touch()
 cfg=dict(fresh=True,recordings=str(d/'rec'),mount='/',hardGiB=20,state=str(d/'state'),cache=str(d/'cache'),lock=str(d/'lock'),adminHash='00'*16+':'+hashlib.pbkdf2_hmac('sha256',b'test-password',bytes(16),300000).hex(),_configFile=str(d/'state/mini-nvr.json'))
 app=server.NVR(cfg);srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=app;threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/nvr/'
 def req(route,body=None,cookie='',csrf=True,origin=None):
  h={'Content-Type':'application/json'}
  if csrf:h['X-NVR-Action']='1'
  if cookie:h['Cookie']=cookie
  if origin:h['Origin']=origin
  try:
   with urllib.request.urlopen(urllib.request.Request(url+route,data=None if body is None else json.dumps(body).encode(),headers=h),timeout=8) as r:return r.status,json.load(r),dict(r.headers)
  except urllib.error.HTTPError as e:return e.code,json.load(e),dict(e.headers)
 try:
  data={'source':'mediamtx','minutes':60,'lines':200}
  assert req('system/logs',data)[0]==403
  assert req('system/logs')[0]==404
  _,_,h=req('auth/login',{'adminPassword':'test-password'});cookie=h['Set-Cookie'].split(';')[0]
  assert req('system/logs',data,cookie,csrf=False)[0]==403
  assert req('system/logs',data,cookie,origin='http://evil.invalid')[0]==403
  for bad in ({'source':'../../etc/shadow'},{'source':'docker;reboot'},{'source':[]},{'minutes':0},{'minutes':True},{'lines':99999},{'lines':True}):assert req('system/logs',{**data,**bad},cookie)[0]==400
  calls=[]
  def mock(args):calls.append(args);return {'ok':True,'text':'INFO test cam10','truncated':False}
  with patch.object(server,'read_log_command',mock):
   code,j,_=req('system/logs',data,cookie);assert code==200 and j['sections'][0]['source']=='mediamtx';assert calls==[['/usr/bin/docker','logs','--timestamps','--since','60m','--tail','200','mediamtx']]
   code,j,_=req('system/logs',{**data,'source':'all'},cookie);assert code==200 and len(j['sections'])==6;assert len(calls)==7
   server.LOG_LOCK.acquire()
   try:assert req('system/logs',data,cookie)[0]==409
   finally:server.LOG_LOCK.release()
  print('PASS loopback Admin-only API, CSRF, fixed argv, limits, bundle, single-flight')
  route='system/diagnostics'
  assert req(route,{})[0]==403
  assert req(route,{},cookie,csrf=False)[0]==403
  assert req(route,{},cookie,origin='http://evil.invalid')[0]==403
  assert req(route,{'deep':True},cookie)[0]==400
  with patch.object(server,'read_log_command',return_value={'ok':True,'text':'===== SUMMARY =====\nOVERALL: WARN','truncated':False}) as run:
   status,report,_=req(route,{},cookie)
   assert status==200 and 'OVERALL: WARN' in report['text']
   run.assert_called_once_with(['/bin/bash',str(d/'status.sh'),'--project-dir',str(d),'--stdout-only'],timeout=120,accepted_codes=(0,1,2))
   with server.DIAGNOSTICS_LOCK: assert req(route,{},cookie)[0]==409
  print('PASS Diagnostics authorization, fixed Quick invocation and concurrency')
 finally:srv.shutdown();srv.server_close()
