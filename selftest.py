#!/usr/bin/env python3
"""Non-destructive integration test using temporary video files and mock MediaMTX."""
import datetime as dt, hashlib, json, os, shutil, subprocess, tempfile, threading, time, urllib.request
from pathlib import Path
import server

def get(url,headers=None,body=None):
    req=urllib.request.Request(url,headers=headers or {},data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req,timeout=40) as r:return r.status,dict(r.headers),r.read()

def main(codec):
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); rec=d/'recordings'; cam=rec/'cam02'; cam.mkdir(parents=True); lock=d/'lock';lock.touch(); now=time.time()
        src=d/'sample.mp4'
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x96:rate=10','-t','3','-c:v',codec,*(['-tag:v','hvc1','-x265-params','log-level=error:pools=1:frame-threads=1'] if codec=='libx265' else []),'-threads','1','-g','10','-pix_fmt','yuv420p','-movflags','+frag_keyframe+empty_moov+default_base_moof',str(src)],check=True)
        def make(t):
            path=cam/(dt.datetime.fromtimestamp(t,server.TZ).strftime('%Y-%m-%d_%H-%M-%S-%f_%z')+'.mp4');shutil.copyfile(src,path);os.utime(path,(t+3,t+3));return path
        p1=make(now-300);p2=make(now-297);p3=make(now-60)
        app=server.NVR({'recordings':str(rec),'mount':'/','hardGiB':1,'state':str(d/'state'),'cache':str(d/'cache'),'lock':str(lock),'adminHash':'00'*16+':'+hashlib.pbkdf2_hmac('sha256',b'test-password',bytes(16),300000).hex()})
        srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=app;threading.Thread(target=srv.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(srv.server_port)
        def post(path,body):
            body={**body,'adminPassword':'test-password'}
            return json.loads(get(url+path,{'Content-Type':'application/json','X-NVR-Action':'1'},body)[2])
        try:
            rows=app.scan(True); assert len(rows)==3 and rows[-1]['protected'] and not rows[-1]['playable']
            code,headers,data=get(url+'/nvr/file/'+rows[0]['id'],{'Range':'bytes=0-1'});assert code==206 and len(data)==2 and headers['Accept-Ranges']=='bytes';print('PASS Range 206')
            code,headers,compatible=get(url+'/nvr/file/'+rows[0]['id']+'/compatible')
            assert code==200 and '_compatible.mp4' in headers['Content-Disposition'] and b'ftyp' in compatible[:32]
            play=post('/nvr/playlist',{'path':'cam02','start':server.iso(now-301),'minutes':1});assert len(play['segments'])==2
            manifest=get(url+play['url'])[2].decode();assert '#EXT-X-DISCONTINUITY' in manifest and '#EXT-X-ENDLIST' in manifest
            token=play['url'].split('/')[3]; base=f'/nvr/vod/{token}/{rows[0]["id"]}/';init=get(url+base+'init.mp4')[2];media=get(url+base+'media.m4s')[2];assert b'moov' in init and b'moof' in media
            out=d/'remux.mp4';out.write_bytes(init+media);subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(out),'-f','null','-'],check=True);print('PASS HLS manifest + init/media remux + video decode')
            subprocess.run(['ffmpeg','-v','error','-xerror','-allowed_extensions','ALL','-i',url+play['url'],'-f','null','-'],check=True,timeout=40);print('PASS HLS VOD HTTP playback across two segments')
            preview=post('/nvr/delete/preview',{'camera':'cam02','quality':'sd','method':'oldest','gib':0.001});assert preview['count']==2 and p1.exists() and p2.exists() and p3.exists()
            deleted=post('/nvr/delete/commit',{'token':preview['token'],'confirm':'DELETE'});assert deleted['count']==2 and p3.exists() and not p1.exists() and not p2.exists();print('PASS Delete preview/commit protects newest')
            post('/nvr/quotas',{'totalGiB':.5,'cameraGiB':{c:0 for c in server.CAMS},'confirm':'APPLY'});assert json.loads((d/'state/settings.json').read_text())['totalGiB']==.5;print('PASS quota persistence')
            try:get(url+'/nvr/delete/commit',{'Content-Type':'application/json'},{'token':'bad','confirm':'DELETE'});raise AssertionError('missing CSRF not blocked')
            except urllib.error.HTTPError as e:assert e.code==403
            print('PASS CSRF header required')
            try:get(url+'/nvr/delete/commit',{'Content-Type':'application/json','X-NVR-Action':'1'},{'token':'bad','confirm':'DELETE','adminPassword':'wrong'});raise AssertionError('wrong password not blocked')
            except urllib.error.HTTPError as e:assert e.code==403
            print('PASS separate management password')
            # Mock only the MediaMTX methods and free-space guard; no host modifications.
            configs={p:{'name':p,'record':not p.endswith('hd'),'sourceOnDemand':p.endswith('hd')} for p in server.PATHS}
            original_mtx=server.mtx;original_disk=server.disk
            def mock(endpoint,payload=None):
                if endpoint.startswith('/config/paths/list'):return {'items':list(configs.values())}
                if endpoint.startswith('/config/paths/patch/'):configs[endpoint.rsplit('/',1)[1]].update(payload);return {'status':'ok'}
                if endpoint.startswith('/paths/list'):return {'items':[{'name':p,'online':not v['sourceOnDemand'],'tracks':['H264']} for p,v in configs.items()]}
                raise AssertionError(endpoint)
            server.mtx=mock;server.disk=lambda p:{'free':10*server.GIB,'used':2*server.GIB,'total':12*server.GIB}
            try:
                post('/nvr/mode',{'camera':'cam02','mode':'HD','confirm':'APPLY','acceptHD':True});assert configs['cam02hd']['record'] and not configs['cam02']['record'];assert app.settings['modes']['cam02']=='HD';status=json.loads(get(url+'/nvr/status')[2]);assert status['api'] and status['cameras'][1]['mode']=='HD';print('PASS Recording mode patch/persistence and status (mock API)')
            finally:server.mtx=original_mtx;server.disk=original_disk
        finally:srv.shutdown();srv.server_close()
if __name__=='__main__':
    import sys
    main('libx265' if '--hevc' in sys.argv else 'libx264')
