#!/usr/bin/env python3
"""HA App container fixture, synthetic H265/AAC and video-only recordings."""
import base64, hashlib, json, os, secrets, statistics, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import Request, urlopen
from http.cookies import SimpleCookie
from array import array

IMAGE = os.environ.get('NVR_LAB_HA_IMAGE', 'ghcr.io/binhtph/mini-nvr-ha:3.4.1')
MTX = 'bluenviron/mediamtx:1.22.1'
# The repository's lightweight selftest glob must not pull images or open
# a lab listener implicitly. Explicit lab runs opt in with a candidate or flag.
if not (os.environ.get('NVR_LAB_MEDIAMTX') or os.environ.get('NVR_LAB_HA_IMAGE')) and '--playback-window' not in sys.argv and '--stock' not in sys.argv:
    print('SKIP HA audio lab (set NVR_LAB_MEDIAMTX or pass --stock)')
    raise SystemExit(0)

work = Path(tempfile.mkdtemp(prefix='mini-nvr-hd-audio-', dir='/var/tmp'))
name = 'nvr-hd-audio-' + secrets.token_hex(4)
network = name + '-net'
containers = []
print('LAB',work,name,flush=True)

def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)

def docker(*args, **kwargs):
    return run('docker', *args, **kwargs)

def spawn_container(role, image, flags, command=()):
    cname = name+'-'+role
    docker('run', '-d', '--name', cname, '--network', network, *flags, image, *command, stdout=subprocess.DEVNULL)
    containers.append(cname)
    return cname

def request(port, route, body=None, auth=None, cookie=None):
    headers = {'X-NVR-Action':'1','Content-Type':'application/json'}
    if auth: headers['Authorization'] = 'Basic '+auth
    if cookie: headers['Cookie']=cookie
    with urlopen(Request(f'http://127.0.0.1:{port}/{route}', headers=headers,
                         data=json.dumps(body).encode() if body is not None else None), timeout=45) as r:
        return json.load(r), r.headers

def wait_for(fn, timeout):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:
            if result:=fn():return result
        except (OSError, ValueError):pass
        time.sleep(1)
    raise TimeoutError('Fixture readiness timed out')

def media_check(file, hz):
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_packets','-show_streams','-of','json',str(file)]))
    streams=data['streams']
    video=[s for s in streams if s['codec_type']=='video']
    audio=[s for s in streams if s['codec_type']=='audio']
    assert len(video)==1 and video[0]['codec_name']=='hevc' and int(video[0].get('nb_read_packets',0))>0
    if hz is None:assert not audio
    else:
        assert len(audio)==1 and audio[0]['codec_name']=='aac' and audio[0]['sample_rate']=='16000' and int(audio[0].get('nb_read_packets',0))>0, f'{file.name}: absent AAC packets'
        pcm=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(file),'-map','0:a:0','-t','5','-ac','1','-ar','16000','-f','s16le','-'])
        samples=array('h');samples.frombytes(pcm)
        assert len(samples)>16000 and max(abs(v) for v in samples)>100
        crossings=sum(a<0<=b for a,b in zip(samples,samples[1:]))
        measured=crossings*16000/len(samples)
        assert abs(measured-hz)<20,(measured,hz)
    print('SEGMENT',file.parent.name,file.name,[(s['codec_name'],s.get('sample_rate'),s.get('nb_read_packets')) for s in streams], 'tone Hz',hz,flush=True)

def hash_stream(f):
    h=hashlib.sha256()
    while b:=f.read(65536):h.update(b)
    return h.hexdigest()

def completed_files(app, paths):
    # HA App creates /media/mini-nvr as root with umask 077. A host-side
    # glob from an unprivileged runner can fail with EACCES until timeout.
    script = """
from pathlib import Path
import hashlib, json, sys
out = {}
for stream in sys.argv[1:]:
    files = sorted((Path('/media/mini-nvr') / stream).glob('*.mp4'))
    if len(files) < 3:
        print('null')
        break
    out[stream] = {}
    for f in files[-3:-1]:
        s = f.stat()
        identity = f'{stream}/{f.name}:{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}'
        out[stream][f.name] = hashlib.sha256(identity.encode()).hexdigest()[:32]
else:
    print(json.dumps(out))
"""
    return json.loads(subprocess.check_output(
        ['docker', 'exec', app, 'python3', '-c', script, *paths], timeout=15))


def check_original(port, auth, file, key):
    with file.open('rb') as f:sha=hash_stream(f)
    with urlopen(Request(f'http://127.0.0.1:{port}/nvr/file/{key}?download=1',headers={'Authorization':'Basic '+auth}),timeout=40) as f:
        got=hash_stream(f)
    assert sha==got, f'Original download mismatch {file.name}'
    print('ORIGINAL_SHA256',file.parent.name,file.name,sha,flush=True)

try:
    media=work/'media';data=work/'data';samples=work/'samples'
    for d in (media,data,samples):d.mkdir(mode=0o700)
    pwd=secrets.token_hex(10)
    (data/'options.json').write_text(json.dumps(dict(admin_password=pwd,viewer_password=pwd,direct_web=True,quota_gib=4,timezone='Etc/UTC')))
    auth=base64.b64encode(('viewer:'+pwd).encode()).decode()
    profiles={'sd':('768x432',10,440),'hd':('1920x1080',15,880),'video':('768x432',10,None)}
    for profile,(size,fps,hz) in profiles.items():
        args=['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',f'testsrc2=size={size}:rate={fps}']
        if hz:args+=['-f','lavfi','-i',f'sine=frequency={hz}:sample_rate=16000']
        args+=['-t','8','-c:v','libx265','-preset','ultrafast','-x265-params',f'pools=2:frame-threads=2:keyint={fps}:min-keyint={fps}:scenecut=0:bframes=0:log-level=error']
        args+=['-c:a','aac','-ar','16000','-ac','1'] if hz else ['-an']
        run(*args,str(samples/(profile+'.mp4')),stderr=subprocess.DEVNULL)
    docker('network','create',network,stdout=subprocess.DEVNULL)
    camera=spawn_container('camera',MTX,['--network-alias','testcam','-e','MTX_API=yes'])
    for profile in profiles:
        spawn_container(profile,IMAGE,['-v',f'{samples}:/samples:ro','--entrypoint','ffmpeg'],
                        ['-nostdin','-v','warning','-re','-stream_loop','-1','-i',f'/samples/{profile}.mp4','-c','copy','-f','rtsp','-rtsp_transport','tcp',f'rtsp://testcam:8554/{profile}'])
    extra = []
    if os.environ.get('NVR_LAB_MEDIAMTX'):
        candidate = Path(os.environ['NVR_LAB_MEDIAMTX']).resolve(strict=True)
        assert candidate.is_file()
        extra = ['-v',f'{candidate}:/usr/local/bin/mediamtx:ro']
    app=spawn_container('app',IMAGE,[*extra,'-v',f'{data}:/data','-v',f'{media}:/media','-p','127.0.0.1::8088'])
    addr=subprocess.check_output(['docker','port',app,'8088/tcp'],text=True).strip()
    port=int(addr.rsplit(':',1)[1])
    wait_for(lambda:request(port,'nvr/ready',auth=auth)[0]['ready'],90)
    if extra or os.environ.get('NVR_LAB_HA_IMAGE'):
        assert subprocess.check_output(['docker','exec',app,'mediamtx','--version']).strip() == b'v1.22.1-nvr.1'
    _,h=request(port,'nvr/auth/login',{'adminPassword':pwd},auth)
    cookie=SimpleCookie(h['Set-Cookie']);cookie='; '.join(f'{k}={v.value}' for k,v in cookie.items())
    for role,sd,hd in [('synthetic dual','sd','hd'),('synthetic video only','video',None)]:
        body={'confirm':'ADD','label':role,'channel':'1','sd':'rtsp://testcam:8554/'+sd,'mode':'SD'}
        if hd:body['hd']='rtsp://testcam:8554/'+hd
        result,_=request(port,'nvr/cameras/add',body,auth,cookie)
        if hd:request(port,'nvr/mode',{'camera':result['name'],'mode':'BOTH','confirm':'APPLY','acceptHD':True},auth,cookie)
    print('RECORDING_STARTED',flush=True)
    target={'cam01':440,'cam01hd':880,'cam02':None}
    files=wait_for(lambda: completed_files(app, target),230)
    # Wait for the completed-file index and its four-second write safety window.
    time.sleep(8)
    for path,clips in files.items():
        folder = work / 'checked' / path
        folder.mkdir(parents=True)
        for filename, key in clips.items():
            assert Path(filename).name == filename and filename.endswith('.mp4')
            file = folder / filename
            docker('cp', f'{app}:/media/mini-nvr/{path}/{filename}', str(file), timeout=30)
            media_check(file,target[path])
            check_original(port,auth,file,key)
    print('PASS two completed SD/HD and video-only segments, HEVC + AAC 16 kHz tone and original SHA256',flush=True)
    if '--playback-window' in sys.argv:
        (work/'playback.json').write_text(json.dumps(dict(port=port,camera='cam01',file=next(iter(files['cam01hd'])))))
        print('PLAYBACK_WINDOW',port,work,flush=True)
        time.sleep(120)
finally:
    for c in reversed(containers):
        logs=subprocess.run(['docker','logs','--tail','100',c],capture_output=True)
        (work/(c+'.log')).write_bytes(logs.stdout+logs.stderr)
        docker('rm','-f',c,stdout=subprocess.DEVNULL)
    subprocess.run(['docker','network','rm',network],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    print('Lab artifacts retained:',work,flush=True)
