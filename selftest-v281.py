#!/usr/bin/env python3
"""Real local HTTP auth, mocked host commands, temp job persistence; no host restart."""
import hashlib,json,tempfile,time,threading,urllib.request,urllib.error,fcntl,subprocess
from pathlib import Path
from unittest.mock import patch
import server
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp);(d/'rec').mkdir();(d/'lock').touch()
    cfg=dict(fresh=True,recordings=str(d/'rec'),mount='/',hardGiB=20,state=str(d/'state'),cache=str(d/'cache'),lock=str(d/'lock'),adminHash='00'*16+':'+hashlib.pbkdf2_hmac('sha256',b'test-password',bytes(16),300000).hex(),_configFile=str(d/'state/mini-nvr.json'))
    app=server.NVR(cfg);srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=app;threading.Thread(target=srv.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(srv.server_port)+'/nvr/'
    def req(route,body=None,cookie='',origin=None,csrf=True):
        h={'Content-Type':'application/json'}
        if csrf:h['X-NVR-Action']='1'
        if cookie:h['Cookie']=cookie
        if origin:h['Origin']=origin
        try:
            with urllib.request.urlopen(urllib.request.Request(url+route,data=None if body is None else json.dumps(body).encode(),headers=h),timeout=8) as r:return r.status,json.load(r),dict(r.headers)
        except urllib.error.HTTPError as e:return e.code,json.load(e),dict(e.headers)
    calls=[]
    def schedule(args,timeout=8):calls.append(args);assert args[0]=='/usr/bin/systemd-run';assert '--on-active=2s' in args and args[-2]=='--service-action';return ''
    action={'target':'backend','confirm':'RESTART BACKEND'}
    try:
        backend = Path('VERSION').read_text().strip()
        idle = {'state':'idle','cooldownSeconds':0,'backendVersion':backend,'mediamtxVersion':None,'viewerPasswordEditable':True}
        with patch.object(server,'mtx',return_value={'version':'v1.21.4','started':'fixture'}) as info:
            assert req('system/services')[:2]==(200,{**idle,'mediamtxVersion':'v1.21.4'})
            info.assert_called_once_with('/info',timeout=1)
        for reply in ({'version':'invalid value'}, ['unexpected']):
            with patch.object(server,'mtx',return_value=reply):
                assert req('system/services')[:2]==(200,idle)
        with patch.object(server,'mtx',side_effect=server.Problem('offline',503)):
            assert req('system/services')[:2]==(200,idle)
        assert req('config/viewer-password',{'newPassword':'changed','adminPassword':'test-password'})[0]==403
        assert req('system/restart',action)[0]==403
        current=req('system/version')[1]
        assert current['current']==backend and not current['checking']
        assert req('system/version',{},csrf=False)[0]==403
        assert req('system/version',{},origin='http://evil.invalid')[0]==403
        assert req('system/version',{})[1]['checking']
        assert req('system/version',{})[1]['checking']
        assert req('system/restart',{**action,'adminPassword':'test-password'})[0]==403
        _,_,h=req('auth/login',{'adminPassword':'test-password'});cookie=h['Set-Cookie'].split(';')[0]
        assert req('system/restart',action,cookie,csrf=False)[0]==403
        assert req('system/restart',action,cookie,origin='http://evil.invalid')[0]==403
        assert req('system/restart',{'target':'docker;reboot','confirm':'RESTART DOCKER;REBOOT'},cookie)[0]==400
        assert req('system/restart',{'target':'mediamtx','confirm':'RESTART BACKEND'},cookie)[0]==400
        with patch.object(server,'service_cmd',schedule):
            code,j,_=req('system/restart',action,cookie);assert code==202 and j['state']=='queued'
            assert req('system/restart',action,cookie)[0]==409
        assert len(calls)==1 and calls[0][-1]==j['id']
        with patch.object(server,'mtx',side_effect=server.Problem('offline',503)):
            state = req('system/services')[1]
        assert state.pop('backendVersion')==backend and state.pop('mediamtxVersion') is None
        assert state.pop('viewerPasswordEditable') is True
        assert 0 < state.pop('cooldownSeconds') <= server.SERVICE_JOB_COOLDOWN
        assert state == j
        assert server.service_job(cfg)==j and server.service_job_path(cfg).stat().st_mode&0o777==0o600
        print('PASS real loopback auth, CSRF, allowlist/confirmation, single-flight, 202 and persistent safe status')
        def cmd(args,timeout=8):calls.append(args);return 'active' if 'is-active' in args else ''
        with patch.object(server,'SERVICE_MAINT_LOCK',str(d/'maint.lock')),patch.object(server,'service_unit_identity',side_effect=['old','new']),patch.object(server,'service_cmd',cmd),patch.object(server,'service_health',return_value=True):
            assert server.execute_service_job(cfg,j['id'])==0
        assert server.service_job(cfg)['state']=='succeeded';assert ['/usr/bin/systemctl','restart','mini-nvr.service'] in calls
        assert req('system/restart',action,cookie)[0]==409
        print('PASS mock backend restart helper, invocation change, health, cooldown')
        def newjob(target):
            old=server.service_job(cfg);old['updated']=time.time()-20;server.atomic_json(server.service_job_path(cfg),old)
            with patch.object(server,'service_cmd',schedule):return req('system/restart',{'target':target,'confirm':'RESTART '+target.upper()},cookie)[1]
        j=newjob('mediamtx');container='a'*64
        old={'Id':container,'State':{'StartedAt':'old','Running':True}};new={'Id':container,'State':{'StartedAt':'new','Running':True}}
        with patch.object(server,'SERVICE_MAINT_LOCK',str(d/'maint.lock')),patch.object(server,'service_inspect_mtx',side_effect=[old,new]),patch.object(server,'service_cmd',cmd),patch.object(server,'service_health',return_value=True):
            assert server.execute_service_job(cfg,j['id'])==0
        assert ['/usr/bin/docker','restart','--time','10',container] in calls
        assert server.service_job(cfg)['state']=='succeeded'
        print('PASS mock MediaMTX restart exact inspected container ID and recovery')
        j=newjob('mediamtx');n=len(calls)
        with patch.object(server,'SERVICE_MAINT_LOCK',str(d/'maint.lock')),patch.object(server,'service_inspect_mtx',side_effect=server.Problem('Storage mount không an toàn.',409)),patch.object(server,'service_cmd',cmd):
            assert server.execute_service_job(cfg,j['id'])==1
        assert len(calls)==n and server.service_job(cfg)['state']=='failed'
        try:server.service_inspect_mtx({**cfg,'mount':str(d/'missing')});raise AssertionError('unsafe mount accepted')
        except server.Problem:pass
        print('PASS unsafe storage rejected before restart')
        j=newjob('backend')
        with open(d/'maint.lock','a') as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with patch.object(server,'SERVICE_MAINT_LOCK',str(d/'maint.lock')),patch.object(server,'service_cmd',side_effect=AssertionError('must not execute')):assert server.execute_service_job(cfg,j['id'])==1
        assert server.service_job(cfg)['state']=='failed'
        j=newjob('backend');j['created']=time.time()-300;server.atomic_json(server.service_job_path(cfg),j);assert server.service_job(cfg)['state']=='unknown';assert req('system/restart',action,cookie)[0]==409
        print('PASS maintenance lock conflict and stale unknown fail closed')
        ack={'id':j['id'],'confirm':'ACKNOWLEDGE MAINTENANCE'}
        assert req('system/maintenance/acknowledge',ack)[0]==403
        assert req('system/maintenance/acknowledge',ack,cookie,csrf=False)[0]==403
        assert req('system/services')[1]['canAcknowledge']
        with patch.object(server,'SERVICE_MAINT_LOCK',str(d/'maint.lock')),patch.object(server,'service_cmd',return_value=f'mini-nvr-web-maintenance-{j["id"]}.timer loaded active waiting'):
            assert req('system/maintenance/acknowledge',ack,cookie)[0]==409
        def check_cmd(args,timeout=8):
            assert 'restart' not in args and 'start' not in args
            return '' if args[1]=='list-units' else 'active'
        with patch.object(server,'SERVICE_MAINT_LOCK',str(d/'maint.lock')),patch.object(server,'service_cmd',check_cmd),patch.object(server,'service_unit_identity',return_value='current'),patch.object(server,'service_inspect_mtx',return_value=new),patch.object(server,'service_health',return_value=False):
            assert req('system/maintenance/acknowledge',ack,cookie)[0]==409
        with patch.object(server,'SERVICE_MAINT_LOCK',str(d/'maint.lock')),patch.object(server,'service_cmd',check_cmd),patch.object(server,'service_unit_identity',return_value='current'),patch.object(server,'service_inspect_mtx',return_value=new),patch.object(server,'service_health',return_value=True):
            assert req('system/maintenance/acknowledge',{**ack,'id':'f'*24},cookie)[0]==409
            with open(d/'maint.lock','a') as f:
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                assert req('system/maintenance/acknowledge',ack,cookie)[0]==409
            assert req('system/maintenance/acknowledge',ack,cookie)[1]['state']=='acknowledged'
            assert req('system/maintenance/acknowledge',ack,cookie)[0]==409
            boot=next(int(line.split()[1]) for line in Path('/proc/stat').read_text().splitlines() if line.startswith('btime '))
            j.update(state='unknown',created=boot-10,updated=boot+1)
            server.atomic_json(server.service_job_path(cfg),j)
            server.recover_maintenance_after_boot(cfg)
            assert server.service_job(cfg)['state']=='unknown'
            j['updated']=boot-5
            server.atomic_json(server.service_job_path(cfg),j)
            server.recover_maintenance_after_boot(cfg)
            assert server.service_job(cfg)['state']=='acknowledged'
        print('PASS stale job closes after verified reboot or Admin acknowledgement; live worker, lock, mismatch and unsafe service remain blocked')

        j['state']='failed';j['updated']=time.time()-20;server.atomic_json(server.service_job_path(cfg),j)
        with patch.object(server,'service_cmd',side_effect=subprocess.TimeoutExpired('systemd-run',8)):
            assert req('system/restart',action,cookie)[0]==503
        assert server.service_job(cfg)['state']=='queued' and req('system/restart',action,cookie)[0]==409
        print('PASS ambiguous scheduling does not retry')
    finally:srv.shutdown();srv.server_close()
