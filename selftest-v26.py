#!/usr/bin/env python3
"""Audio/calendar regression: temporary samples; no changes to deployed NVR."""
import datetime as dt, json, os, shutil, subprocess, tempfile, threading, time, urllib.request, urllib.error
from pathlib import Path
import server

def run(*args):
    return subprocess.check_output(args,stderr=subprocess.PIPE,timeout=45)

def inspect(path):
    return json.loads(run('ffprobe','-v','error','-show_entries','stream=codec_type,codec_name,profile,sample_rate,channels','-of','json',str(path)))['streams']

with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp); rec=d/'rec'; rec.mkdir(); (d/'lock').touch()
    cfg={'recordings':str(rec),'mount':'/','hardGiB':1,'state':str(d/'state'),'cache':str(d/'cache'),'lock':str(d/'lock'),'adminHash':'unused'}
    app=server.NVR(cfg); srv=server.Server(('127.0.0.1',0),server.Handler);srv.nvr=app;threading.Thread(target=srv.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(srv.server_port)
    def get(path,body=None):
        req=urllib.request.Request(url+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json','X-NVR-Action':'1'} if body is not None else {})
        with urllib.request.urlopen(req,timeout=40) as r:return r.read(),dict(r.headers)
    start=dt.datetime(2025,11,30,23,59,58,tzinfo=server.TZ).timestamp()
    try:
        for i,audio in enumerate(('pcm_mulaw','pcm_alaw','aac',None),1):
            cam=f'cam{i:02d}'; folder=rec/cam;folder.mkdir(); sample=d/f'{cam}.mov'
            args=['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x96:rate=10']
            if audio: args+=['-f','lavfi','-i','sine=frequency=1000:sample_rate='+('16000' if audio=='aac' else '8000')]
            args+=['-t','4','-c:v','libx265','-x265-params','log-level=error:pools=1:frame-threads=1','-threads','1','-g','10','-tag:v','hvc1']
            if audio: args+=['-c:a',audio]
            run(*args,str(sample)); src=inspect(sample); assert next((x['codec_name'] for x in src if x['codec_type']=='audio'),None)==audio
            for off in (0,4,8):
                t=start+off; path=folder/(dt.datetime.fromtimestamp(t,server.TZ).strftime('%Y-%m-%d_%H-%M-%S-%f_%z')+'.mp4'); shutil.copyfile(sample,path);os.utime(path,(t+4,t+4))
            app.scan(True); rows=[r for r in app.scan() if r['path']==cam]; key=rows[0]['id']
            p=json.loads(get('/nvr/playlist',{'path':cam,'start':server.iso(start),'minutes':1})[0]);assert p['videoOnly']==(not audio) and len(p['segments'])==3
            # HTTP HLS decode all segments, including audio; fail if audio missing.
            if audio: run('ffmpeg','-v','error','-xerror','-allowed_extensions','ALL','-i',url+p['url'],'-map','0:v:0','-map','0:a:0','-f','null','-')
            else: run('ffmpeg','-v','error','-xerror','-allowed_extensions','ALL','-i',url+p['url'],'-map','0:v:0','-f','null','-')
            base=p['url'].rsplit('/',1)[0]+'/'+key+'/'
            remux=d/'output.mp4';remux.write_bytes(get(base+'init.mp4')[0]+get(base+'media.m4s')[0]); tracks=inspect(remux);assert tracks[0]['codec_name']=='hevc';assert next((x['codec_name'] for x in tracks if x['codec_type']=='audio'),None)==('aac' if audio else None)
            raw,h=get('/nvr/file/'+key+'?compatible=1');assert '_compatible.mp4' in h['Content-Disposition'];remux.write_bytes(raw); tracks=inspect(remux);assert next((x['codec_name'] for x in tracks if x['codec_type']=='audio'),None)==('aac' if audio else None)
            if audio: run('ffmpeg','-v','error','-xerror','-i',str(remux),'-map','0:a:0','-f','null','-')
            assert get('/nvr/file/'+key+'?download=1')[0]==sample.read_bytes()
            print('PASS H.265 +',audio or 'no audio',': HLS multi-segment decode, AAC compatible MP4, unchanged original',flush=True)
        nov=json.loads(get('/nvr/calendar?path=cam01&month=2025-11')[0]);dec=json.loads(get('/nvr/calendar?path=cam01&month=2025-12')[0]);assert nov['days']['2025-11-30']['playable']==1;assert dec['days']['2025-12-01']['playable']==3;assert dec['days']['2025-12-01']['first']==start+2
        assert not json.loads(get('/nvr/calendar?path=cam01hd&month=2025-12')[0])['days']
        try:get('/nvr/calendar?path=cam01&month=2025-13');raise AssertionError('invalid month')
        except urllib.error.HTTPError as e:assert e.code==400
        print('PASS calendar GMT+7 cross-month midnight, SD/HD isolation, validation')
        # Make sure changes in track presence do not produce inconsistent HLS track layouts.
        target=rec/'cam01'/(dt.datetime.fromtimestamp(start+4,server.TZ).strftime('%Y-%m-%d_%H-%M-%S-%f_%z')+'.mp4');shutil.copyfile(d/'cam04.mov',target);os.utime(target,(start+8,start+8))
        p=app.playlist('cam01',start,1);assert p['truncated'] and len(p['segments'])==1 and not p['videoOnly'];print('PASS stop playlist at audio layout change')
        app.live_audio_codec=lambda path:'aac'; assert app.audio_start({'camera':'cam01','quality':'sd'})['native']
        app.live_audio_codec=lambda path:None
        try:app.audio_start({'camera':'cam01','quality':'sd'});raise AssertionError('no audio accepted')
        except server.Problem as e:assert 'không có audio' in str(e)
        assert server.path_online({'online':True}) and server.path_online({'ready':True}) and not server.path_online({'online':False,'ready':True});print('PASS smart live AAC bypass, no-audio rejection, online/ready compatibility')
    finally:srv.shutdown();srv.server_close()
