#!/usr/bin/env python3
"""Smart Playback: real temporary H264/HEVC recordings, HTTP API and regression cases."""
import datetime as dt, json, os, shutil, subprocess, tempfile, threading, time, urllib.request, urllib.error
from pathlib import Path
import server

def main():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp); root=d/'recordings'; root.mkdir(); lock=d/'lock'; lock.touch()
        cfg={'recordings':str(root),'mount':'/','hardGiB':1,'state':str(d/'state'),'cache':str(d/'cache'),'lock':str(lock),'adminHash':'00'*16+':'+'00'*32}
        t=int(time.time())-3600
        for quality,codec,audio in [('sd','libx264','pcm_mulaw'),('hd','libx265','aac')]:
            # G711 requires mov container (file name remains .mp4 as in the actual recorder).
            cmd=['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x96:rate=10','-f','lavfi','-i','sine=frequency=440:sample_rate=8000','-t','6','-c:v',codec,'-threads','1','-g','10','-pix_fmt','yuv420p','-c:a',audio]
            if quality=='hd':cmd+=['-x265-params','log-level=error:pools=1:frame-threads=1','-tag:v','hvc1']
            cmd+=['-f','mov' if quality=='sd' else 'mp4',str(d/(quality+'.mp4'))]
            subprocess.run(cmd,check=True,timeout=30)
        def rec(path,start,quality,mtime=None,corrupt=False):
            folder=root/path;folder.mkdir(exist_ok=True);p=folder/(dt.datetime.fromtimestamp(start,server.TZ).strftime('%Y-%m-%d_%H-%M-%S-%f_%z')+'.mp4')
            if corrupt:p.write_bytes(b'not a video')
            else:shutil.copyfile(d/(quality+'.mp4'),p)
            stamp=start+6 if mtime is None else mtime;os.utime(p,(stamp,stamp));return p
        rec('cam01',t,'sd');rec('cam01',t+6,'sd');rec('cam01hd',t+3,'hd');rec('cam01hd',t+20,'hd');rec('cam02hd',t+3,'hd');rec('cam03',t,'sd');rec('cam04hd',t,'hd',corrupt=True);rec('cam04',t,'sd');rec('cam05hd',t,'hd',mtime=time.time());
        app=server.NVR(cfg);srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=app;threading.Thread(target=srv.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{srv.server_port}'
        def get(path):
            with urllib.request.urlopen(base+path,timeout=35) as r:return r.read()
        def step(c,a,b,skip=True):
            data={'camera':c,'start':server.iso(a),'end':server.iso(b),'skip':skip};req=urllib.request.Request(base+'/nvr/smart/step',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','X-NVR-Action':'1'})
            with urllib.request.urlopen(req,timeout=35) as r:return json.load(r)
        try:
            a=step('cam01',t,t+30);assert a['quality']=='SD' and a['end']==t+3 and a['seek']==0
            b=step('cam01',a['end'],t+30);assert b['quality']=='HD' and b['end']==t+9
            c=step('cam01',b['end'],t+30);assert c['quality']=='SD' and c['seek']==3 and c['end']==t+12
            print('PASS SD -> HD -> SD using actual ffprobe durations and cut/seek')
            assert step('cam01',c['end'],t+30,False)['done'];g=step('cam01',c['end'],t+30);assert g['quality']=='HD' and g['skipped']==8
            print('PASS skip gap / strict stop / later HD')
            assert step('cam02',t,t+30)['quality']=='HD';assert step('cam03',t,t+30)['quality']=='SD';assert step('cam04',t,t+30)['quality']=='SD';assert step('cam05',t,t+30)['done'];assert step('cam06',t,t+30)['done']
            print('PASS HD only, SD only, corrupt HD fallback, pending, empty')
            clip=step('cam01',t+1,t+2);assert clip['seek']==1 and clip['cut']==2 and clip['end']==t+2
            assert '#EXT-X-ENDLIST' in get(b['url']).decode()
            token=b['url'].split('/')[3];path=f'/nvr/vod/{token}/{b["fileId"]}/';(d/'joined.mp4').write_bytes(get(path+'init.mp4')+get(path+'media.m4s'))
            subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(d/'joined.mp4'),'-f','null','-'],check=True,timeout=20)
            print('PASS clip end, HLS HTTP init/media and HEVC AAC decode')
            for cam,a0,b0,skip in [('bad',t,t+30,True),('cam01',t,t+3601,True),('cam01',t,t+30,'false')]:
                try:step(cam,a0,b0,skip);raise AssertionError('invalid request accepted')
                except urllib.error.HTTPError as e:assert e.code==400
            # remove the selected HD: cache can briefly retain index, but open/probe is guarded.
            row=app.find(b['fileId']);(root/row['path']/row['file']).unlink();app.scan(True)
            assert step('cam01',t+3,t+6)['quality']=='SD'
            print('PASS input validation and cleanup fallback')
        finally:srv.shutdown();srv.server_close()
if __name__=='__main__':main()
