#!/usr/bin/env python3
"""Mini NVR: loopback-only, no Docker socket, no RTSP credentials exposed."""
import calendar, base64, argparse, collections, contextlib, datetime as dt, fcntl, hashlib, hmac, json, math, os, re, secrets, shutil, socket, stat, struct, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie, CookieError
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode, quote
from urllib.request import Request, urlopen

GIB=1024**3; MIB=1024**2
TZ=dt.timezone(dt.timedelta(hours=7))
CAMS=[f'cam{i:02d}' for i in range(1,9)]
PATHS=[p for c in CAMS for p in (c,c+'hd')]
MODES={'OFF':(False,False),'SD':(True,False),'HD':(False,True),'BOTH':(True,True)}
MTX='http://127.0.0.1:9997/v3'
ASPECTS=('auto','16:9','4:3','crop')
def audio_args(audio):
    if audio is None: return ['-an']
    if audio.get('codec_name')=='aac' and audio.get('profile') in ('LC',None,'unknown'):
        return ['-map','0:a:0','-c:a','copy']
    return ['-map','0:a:0','-c:a','aac','-profile:a','aac_low','-b:a','32k','-ar','16000','-ac','1']
def audio_signature(audio):
    if audio is None: return ('none',)
    if audio_args(audio)[-1]=='copy': return ('aac',str(audio.get('sample_rate')),audio.get('channels'),audio.get('profile'))
    return ('aac','16000',1,'LC')
def path_online(status): return bool(status.get('online',status.get('ready',False)))

def aspect(value, inherit=False):
    if value not in ASPECTS and not (inherit and value=='inherit'): raise Problem('Aspect Ratio không hợp lệ.')
    return value
def display_fields(data,old=None):
    old=old or {}
    return {k:aspect(data.get(k,old.get(k,'inherit')),True) for k in ('aspectRatioSD','aspectRatioHD')}
NAME=re.compile(r'^\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d-\d{1,6}(?:_(?:Z|[+-]\d\d:?\d\d))?\.(?:mp4|ts)$')
class Problem(Exception):
    def __init__(self,msg,code=400): super().__init__(msg); self.code=code

def epoch(value):
    try:
        d=dt.datetime.fromisoformat(str(value).replace('Z','+00:00'))
        if d.tzinfo is None: raise ValueError()
        return d.timestamp()
    except (ValueError,TypeError,OverflowError): raise Problem('Thời gian không hợp lệ (cần timezone).')
def iso(t): return dt.datetime.fromtimestamp(t,TZ).isoformat(timespec='milliseconds')
def timestamp(name):
    if not NAME.fullmatch(name): return None
    x=name.rsplit('.',1)[0]
    try:
        if x.endswith('_Z'): x=x[:-2]+'_+0000'
        if x.count('_')==2: return dt.datetime.strptime(x,'%Y-%m-%d_%H-%M-%S-%f_%z').timestamp()
        return dt.datetime.strptime(x,'%Y-%m-%d_%H-%M-%S-%f').replace(tzinfo=TZ).timestamp()
    except ValueError: return None

def number(x,low,high,label):
    try:
        if isinstance(x,bool): raise ValueError()
        v=float(x)
        if not math.isfinite(v) or not low<=v<=high: raise ValueError()
        return v
    except (ValueError,TypeError): raise Problem(f'{label}: giá trị phải từ {low:g} đến {high:g}.')

def mtx(endpoint, payload=None):
    try:
        req=Request(MTX+endpoint, data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='DELETE' if '/paths/delete/' in endpoint else ('GET' if payload is None else ('POST' if '/paths/add/' in endpoint else 'PATCH')))
        with urlopen(req,timeout=5) as res:
            raw=res.read(); return json.loads(raw) if raw else {}
    except Exception: raise Problem('MediaMTX Control API không phản hồi hoặc từ chối yêu cầu.',503)

def disk(p):
    d=shutil.disk_usage(p); return {'total':d.total,'used':d.used,'free':d.free}

def atomic_json(path,value):
    tmp=path.with_suffix('.tmp'); fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f: json.dump(value,f,indent=2); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)

EVENT_MODES={'EVENT_SD','EVENT_HD','SD_EVENT_HD'}
ALL_MODES=set(MODES)|EVENT_MODES
HD_MODES={'HD','BOTH','EVENT_HD','SD_EVENT_HD'}

# Health checks are read-only, independent from alertStream, and fail closed to SD.
EVENT_CHECK_INTERVAL=300
EVENT_CHECK_TTL=600

def isapi_xml(raw):
    import xml.etree.ElementTree as ET
    if len(raw)>262144 or b'<!' in raw: raise ValueError('Invalid XML')
    root=ET.fromstring(raw)
    for node in root.iter(): node.tag=node.tag.rsplit('}',1)[-1]
    return root

def schedule_ranges(root,ch):
    # Recognize explicit weekly TimeBlockList only. Unknown firmware stays UNKNOWN.
    if root.tag!='Schedule' or root.findtext('eventType','').lower()!='vmd': raise ValueError('Schedule format')
    if root.findtext('id')!=f'VMD_video{ch}': raise ValueError('Schedule ID')
    ident=root.findtext('videoInputChannelID') or root.findtext('dynVideoInputChannelID')
    if ident is not None and ident!=str(ch): raise ValueError('Schedule channel')
    if root.findtext('enabled','').lower()=='false': return []
    lst=root.find('TimeBlockList')
    if lst is None: raise ValueError('Missing schedule')
    def sec(x):
        m=re.fullmatch(r'(\d{2}):(\d{2})(?::(\d{2}))?',x or '')
        if not m: raise ValueError('Time format')
        h,mn,ss=(int(v or 0) for v in m.groups())
        if h>24 or mn>59 or ss>59 or (h==24 and (mn or ss)): raise ValueError('Time range')
        return h*3600+mn*60+ss
    ranges=[]
    for block in lst:
        if block.tag!='TimeBlock': raise ValueError('Schedule block')
        day=int(block.findtext('dayOfWeek','0'))
        a,b=sec(block.findtext('TimeRange/beginTime')),sec(block.findtext('TimeRange/endTime'))
        if not 1<=day<=7 or a>b: raise ValueError('Schedule range')
        if a!=b: ranges.append((day,a,b))
    return ranges

def full_week(ranges):
    for day in range(1,8):
        end=0
        for _,a,b in sorted(x for x in ranges if x[0]==day):
            if a>end: break
            end=max(end,b)
        if end!=86400:return False
    return True

class EventFeed:
    """One explicit Hikvision mapping; no motion analysis, no DVR config writes."""
    def __init__(self,n,source_id='legacy'):
        self.n=n; self.id=source_id; self.retired=False; self.lock=threading.RLock()
        suffix='' if source_id=='legacy' else '-'+source_id
        self.path=n.state/('event-source'+suffix+'.json'); self.history_path=n.state/('event-history'+suffix+'.json')
        self.cfg=None; self.generation=0; self.check_revision=0; self.checks={}; self.clock=None; self.last=0.; self.last_wall=None; self.error='Not configured'; self.active={}; self.history=[]
        if self.path.exists():
            try: self.cfg=json.loads(self.path.read_text())
            except Exception: self.error='Invalid event-source.json'
        if self.history_path.exists():
            try: self.history=json.loads(self.history_path.read_text())[-2000:]
            except Exception: self.history=[]
    def identity(self,c):
        e=self.n.registry.get(c)
        if e: return hashlib.sha256(json.dumps([e.get('sd'),e.get('hd'),e.get('channel')]).encode()).hexdigest()
        return 'legacy:'+c if c in self.n.legacy else None
    def mapped(self,c):
        with self.lock:
            cfg=self.cfg or {}; mapping=cfg.get('mapping',{}); entry=mapping.get(c)
            return bool(entry and entry.get('identity')==self.identity(c) and not self.n.registry.get(c,{}).get('archived'))
    def save(self,data):
        if data.get('confirm')!='SAVE EVENT': raise Problem('Cần xác nhận SAVE EVENT.')
        if type(data.get('enabled')) is not bool: raise Problem('Cần enabled=true hoặc false.')
        if data['enabled'] is False:
            with self.lock:
                self.finish_all(); self.path.unlink(missing_ok=True); self.cfg=None; self.generation+=1; self.last=0.; self.last_wall=None; self.error='Disabled'
            return {'ok':True}
        cfg=self.build(data)
        with self.lock:
            self.finish_all(); atomic_json(self.path,cfg); self.cfg=cfg; self.generation+=1; self.last=0.; self.last_wall=None; self.error='Connecting'
        return {'ok':True}
    def build(self,data,registry=None,enabled=True):
        registry=self.n.registry if registry is None else registry
        url=data.get('url',''); user=data.get('username',''); pw=data.get('password',''); pin=data.get('pin',''); tls=data.get('tls','verify')
        try:
            u=urlsplit(url)
            if u.scheme!='https' or not u.hostname or u.username or u.password or u.path not in ('','/') or u.query or u.fragment or not 1<=(u.port or 443)<=65535 or len(url)>300 or any(ord(c)<33 for c in url): raise ValueError()
        except (ValueError,TypeError,AttributeError): raise Problem('Nhập HTTPS origin của DVR (không có path hoặc tài khoản).')
        if not isinstance(user,str) or not user or ':' in user or not isinstance(pw,str) or not pw or len(user)>128 or len(pw)>256 or any(ord(x)<32 or ord(x)==127 for x in user+pw): raise Problem('Tài khoản ISAPI không hợp lệ.')
        if tls not in ('verify','pin','insecure') or (tls=='pin' and (not isinstance(pin,str) or not re.fullmatch(r'sha256//[A-Za-z0-9+/]{43}=',pin))): raise Problem('TLS hoặc SHA256 public-key pin không hợp lệ.')
        post=number(data.get('post',30),15,120,'Post recording'); mapping=data.get('mapping')
        if not isinstance(mapping,dict) or not 0<=len(mapping)<=32: raise Problem('Cần mapping camera -> channel ISAPI.')
        out={}; seen=set()
        for c,ch in mapping.items():
            if c not in registry and c not in self.n.legacy or registry.get(c,{}).get('archived') or type(ch)!=int or not 1<=ch<=256 or ch in seen: raise Problem('Mapping camera/channel không hợp lệ hoặc trùng channel.')
            seen.add(ch); out[c]={'channel':ch,'identity':self.identity_for(c,registry)}
        cfg={'url':url.rstrip('/'),'username':user,'password':pw,'tls':tls,'pin':pin if tls=='pin' else '', 'post':post,'mapping':out}
        name=data.get('name','Hikvision DVR')
        if not isinstance(name,str) or not 1<=len(name.strip())<=64 or any(ord(x)<32 for x in name): raise Problem('Tên nguồn không hợp lệ.')
        cfg.update(name=name.strip(),enabled=enabled,heartbeat=number(data.get('heartbeat',35),20,180,'Heartbeat timeout'),retry=number(data.get('retry',3),2,60,'Reconnect delay'))
        return cfg
    def identity_for(self,c,registry):
        e=registry.get(c)
        if e: return hashlib.sha256(json.dumps([e.get('sd'),e.get('hd'),e.get('channel')]).encode()).hexdigest()
        return 'legacy:'+c if c in self.n.legacy else None
    def remove_camera(self,c):
        with self.lock:
            self.active.pop(c,None); self.history=[e for e in self.history if e['camera']!=c]; self.persist()
            if self.cfg and c in self.cfg['mapping']:
                cfg={**self.cfg,'mapping':{k:v for k,v in self.cfg['mapping'].items() if k!=c}}
                atomic_json(self.path,cfg); self.cfg=cfg; self.generation+=1; self.last=0.
    def connected(self,now=None):
        now=time.monotonic() if now is None else now
        return bool(self.cfg and self.cfg.get('enabled',True) and self.last and now-self.last<=self.cfg.get('heartbeat',35))
    def desired(self,c,mode,now=None):
        if mode not in EVENT_MODES: return mode
        now=time.monotonic() if now is None else now
        with self.lock:
            # Fail safe on missing mapping, no heartbeat, bad auth or network outage.
            if not self.mapped(c) or not self.connected(now): return 'SD'
            active=c in self.active and now<self.active[c]['until']
            # A received VMD is stronger evidence than cached configuration. Honor it.
            if not active and self.health(c,now)['state']!='READY': return 'SD'
            return ('SD' if active else 'OFF') if mode=='EVENT_SD' else ('HD' if active else 'OFF') if mode=='EVENT_HD' else ('BOTH' if active else 'SD')
    def health(self,c,now=None):
        now=time.monotonic() if now is None else now
        with self.lock:
            v=self.checks.get(c)
            if not v or v['generation']!=self.generation or v['revision']!=self.check_revision or v['identity']!=self.identity(c) or now-v['mono']>EVENT_CHECK_TTL:
                return {'state':'UNKNOWN','motion':None,'center':None,'schedule':'UNKNOWN','checkedAt':None,'reason':'Chưa kiểm tra hoặc kết quả hết hạn'}
            motion,center,ranges=v['motion'],v['center'],v['ranges']; schedule='UNKNOWN'
            if ranges is not None:
                if full_week(ranges): schedule='ALWAYS'
                elif not ranges: schedule='OUTSIDE'
                elif self.clock and self.clock[0]==self.generation and now-self.clock[1]<=self.cfg.get('heartbeat',35):
                    # Offset from recent DVR XML; refuse skewed/naive clocks.
                    local=dt.datetime.fromtimestamp(time.time(),self.clock[2]); sec=local.hour*3600+local.minute*60+local.second
                    schedule='ARMED' if any(d==local.isoweekday() and a<=sec<b for d,a,b in ranges) else 'OUTSIDE'
            state,reason=('UNKNOWN','Chưa xác minh đủ Motion, Center và lịch')
            if motion is False:state,reason='DVR_OFF','Motion Detection trên DVR đang tắt'
            elif center is False:state,reason='CENTER_OFF','Notify Surveillance Center chưa bật'
            elif schedule=='OUTSIDE':state,reason='SCHEDULE_OFF','Ngoài lịch Motion Detection'
            elif motion is True and center is True and schedule in ('ALWAYS','ARMED'):state,reason='READY','Đã xác minh cấu hình; cần VMD thực tế để nghiệm thu'
            if state=='UNKNOWN' and v['errors']:reason+=': '+', '.join(v['errors'])
            return {'state':state,'motion':motion,'center':center,'schedule':schedule,'checkedAt':v['wall'],'reason':reason}
    def check_camera(self,c,ch,cfg,generation,revision,identity):
        errors=[]; motion=None; center=None; ranges=None
        def get(path,kind):
            try:return self.read_xml(cfg,path)
            except Exception as e:
                errors.append(kind+': '+(str(e) if isinstance(e,Problem) else 'XML/API không xác minh được'));return None
        root=get(f'/ISAPI/System/Video/inputs/channels/{ch}/motionDetection','Motion')
        if root is not None and root.tag=='MotionDetection':
            v=root.findtext('enabled','').lower();motion=True if v=='true' else False if v=='false' else None
        root=get(f'/ISAPI/Event/triggers/VMD-{ch}','Center')
        if root is not None and root.tag=='EventTrigger' and root.findtext('id')==f'VMD-{ch}' and root.findtext('eventType','').lower()=='vmd':
            ident=root.findtext('videoInputChannelID') or root.findtext('dynVideoInputChannelID')
            lst=root.find('EventTriggerNotificationList')
            if lst is not None and (ident is None or ident==str(ch)):
                center=any(x.findtext('notificationMethod','').lower()=='center' for x in lst.findall('EventTriggerNotification'))
        root=get(f'/ISAPI/Event/schedules/motionDetections/VMD_video{ch}','Schedule')
        if root is None:
            root=get('/ISAPI/Event/schedules/motionDetections','Schedule list')
        if root is not None:
            try:
                if root.tag=='MotionDetectionScheduleList':
                    root=next(x for x in root.findall('Schedule') if x.findtext('id')==f'VMD_video{ch}')
                ranges=schedule_ranges(root,ch)
            except (ValueError,TypeError,StopIteration):errors.append('Schedule: XML không nhận diện')
        with self.lock:
            if self.retired or generation!=self.generation or revision!=self.check_revision or identity!=self.identity(c) or not self.mapped(c):return
            self.checks[c]={'generation':generation,'revision':revision,'identity':identity,'mono':time.monotonic(),'wall':time.time(),'motion':motion,'center':center,'ranges':ranges,'errors':errors}
    @classmethod
    def read_xml(cls,cfg,path):
        try:
            result=subprocess.run(['curl','-q','--config','-','--digest','--fail','--silent','--connect-timeout','4','--max-time','7','--max-filesize','262144','--noproxy','*','--globoff','--proto','=https'],input=cls.curl_config(cfg,path),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=9)
            if result.returncode:raise Problem('curl exit '+str(result.returncode))
            return isapi_xml(result.stdout)
        except subprocess.TimeoutExpired:raise Problem('timeout')
    def check_worker(self):
        while not self.retired:
            job=None
            with self.lock:
                if self.connected():
                    cfg=self.cfg; now=time.monotonic()
                    due=[]
                    for c,e in cfg['mapping'].items():
                        if not self.mapped(c):continue
                        v=self.checks.get(c,{})
                        fresh=v.get('generation')==self.generation and v.get('revision')==self.check_revision and v.get('identity')==self.identity(c)
                        if not fresh or now-v.get('mono',0)>=EVENT_CHECK_INTERVAL:due.append((v.get('mono',0) if fresh else -1,c,e['channel']))
                    if due:
                        _,c,ch=min(due);job=(c,ch,cfg,self.generation,self.check_revision,self.identity(c))
            if job:
                try:self.check_camera(*job)
                except Exception:print('ISAPI configuration check failed',flush=True)
            time.sleep(1)
    def last_motion(self,c):
        with self.lock:
            ident=self.identity(c)
            return max((e['end'] for e in self.history+list(self.active.values()) if e['camera']==c and e['identity']==ident),default=None)
    def status(self):
        with self.lock:
            cfg=self.cfg or {}; now=time.monotonic()
            return {'configured':bool(self.cfg),'connected':self.connected(now),'lastMessage':self.last_wall,'message':self.error,'post':cfg.get('post',30),'mapping':{c:e['channel'] for c,e in cfg.get('mapping',{}).items() if self.mapped(c)},'active':{c:round(max(0,e['until']-now),1) for c,e in self.active.items() if e['until']>now and self.mapped(c)},'recentVMD':[c for c,e in self.active.items() if e['until']>now and now-(e['until']-cfg.get('post',30))<=3 and self.mapped(c)]}
    def persist(self):
        # Bounded metadata, at most 7 days, one row per event (not per VMD message).
        cutoff=time.time()-7*86400; self.history=[e for e in self.history if e['end']>=cutoff][-2000:]
        try: atomic_json(self.history_path,self.history)
        except OSError: print('Event history write failed; check storage',flush=True)
    def finish(self,c):
        e=self.active.pop(c,None)
        if e:
            self.history.append({k:e[k] for k in ('camera','identity','start','end')}); self.persist()
    def finish_all(self):
        for c in list(self.active): self.finish(c)
    def expire(self,now=None):
        now=time.monotonic() if now is None else now
        with self.lock:
            for c,e in list(self.active.items()):
                if now>=e['until'] or not self.mapped(c): self.finish(c)
    def intervals(self,c,start,end):
        with self.lock:
            rows=self.history+list(self.active.values()); ident=self.identity(c)
            return [{'start':e['start'],'end':e['end']} for e in rows if e['camera']==c and e['identity']==ident and e['end']>=max(start,time.time()-7*86400) and e['start']<end]
    def message(self,xml,generation,now=None,wall=None):
        import xml.etree.ElementTree as ET
        if len(xml)>65536 or b'<!' in xml: return
        try:
            root=ET.fromstring(xml)
            if root.tag.rsplit('}',1)[-1]!='EventNotificationAlert': return
            fields={x.tag.rsplit('}',1)[-1]:x.text for x in root}
        except (ET.ParseError,ValueError): return
        if not fields.get('eventType') or fields.get('eventState') not in ('active','inactive'): return
        now=time.monotonic() if now is None else now; wall=time.time() if wall is None else wall
        with self.lock:
            if generation!=self.generation or not self.cfg or not self.cfg.get('enabled',True): return
            if not self.connected(now):self.check_revision+=1
            self.last=now; self.last_wall=wall; self.error='Connected'
            try:
                clock=dt.datetime.fromisoformat(fields.get('dateTime','').replace('Z','+00:00'))
                if clock.tzinfo is not None and abs(clock.timestamp()-wall)<=300:self.clock=(generation,now,clock.tzinfo)
                else:self.clock=None
            except (ValueError,TypeError,AttributeError,OverflowError):self.clock=None
            self.expire(now)
            if fields['eventType'].lower()!='vmd' or fields['eventState']!='active': return
            try: ch=int(fields.get('channelID') or '')
            except ValueError: return
            c=next((c for c,e in self.cfg['mapping'].items() if e['channel']==ch and self.mapped(c)),None)
            if not c: return
            # Use receipt time, not DVR clock, for control. History is motion interval only.
            e=self.active.setdefault(c,{'camera':c,'identity':self.identity(c),'start':wall,'end':wall,'until':now})
            e.update(end=wall,until=now+self.cfg['post'])
    @staticmethod
    def curl_config(cfg,path='/ISAPI/Event/notification/alertStream'):
        def q(s): return '"'+s.replace('\\','\\\\').replace('"','\\"')+'"'
        text='url = '+q(cfg['url']+path)+'\nuser = '+q(cfg['username']+':'+cfg['password'])+'\n'
        if cfg['tls'] in ('pin','insecure'): text+='insecure\n'
        if cfg['tls']=='pin': text+='pinnedpubkey = '+q(cfg['pin'])+'\n'
        return text.encode()
    def listener(self):
        import selectors
        opening=b'<EventNotificationAlert'; closing=b'</EventNotificationAlert>'
        while not self.retired:
            with self.lock: cfg=self.cfg; generation=self.generation
            if not cfg or not cfg.get('enabled',True): time.sleep(1); continue
            p=None; reason='Disconnected; retrying'; buf=b''
            try:
                p=subprocess.Popen(['curl','-q','--config','-','--digest','--fail','--silent','--no-buffer','--connect-timeout','10','--noproxy','*','--globoff','--proto','=https'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
                p.stdin.write(self.curl_config(cfg)); p.stdin.close(); started=time.monotonic(); last_xml=started
                with selectors.DefaultSelector() as sel:
                    sel.register(p.stdout,selectors.EVENT_READ)
                    while not self.retired and generation==self.generation:
                        if time.monotonic()-last_xml>cfg.get('heartbeat',35): reason='Event heartbeat timeout'; break
                        if not sel.select(1):
                            if p.poll() is not None: break
                            continue
                        chunk=os.read(p.stdout.fileno(),8192)
                        if not chunk: break
                        buf+=chunk
                        while True:
                            i=buf.find(opening)
                            if i<0: buf=buf[-len(opening):]; break
                            buf=buf[i:]; j=buf.find(closing)
                            if j<0:
                                if len(buf)>65536: buf=b''
                                break
                            j+=len(closing); xml,buf=buf[:j],buf[j:]
                            self.message(xml,generation); last_xml=self.last or last_xml
                rc=p.poll()
                if rc is not None: reason='ISAPI curl exit '+str(rc)+' (22: HTTP; 60: certificate; 90: pin)'
            except Exception as e: reason='ISAPI listener error: '+type(e).__name__
            finally:
                if p:
                    if p.poll() is None: p.terminate()
                    try: p.wait(timeout=2)
                    except subprocess.TimeoutExpired: p.kill(); p.wait()
                    if p.stdout: p.stdout.close()
                with self.lock:
                    if generation==self.generation:
                        self.last=0.; self.error=reason; self.finish_all()
            # React quickly to edits/deletion even during a reconnect delay.
            deadline=time.monotonic()+cfg.get('retry',3)
            while not self.retired and generation==self.generation and time.monotonic()<deadline: time.sleep(.5)

class EventManager:
    """Up to eight independent ISAPI feeds. Each source owns its channel namespace."""
    def __init__(self,n):
        self.n=n; self.lock=threading.RLock(); self.feeds={}; self.threads={}; self.check_threads={}
        ids=set()
        if (n.state/'event-source.json').exists() or (n.state/'event-history.json').exists(): ids.add('legacy')
        for p in n.state.glob('event-source-*.json'):
            i=p.stem.removeprefix('event-source-')
            if re.fullmatch(r'[a-f0-9]{12}',i): ids.add(i)
        for i in sorted(ids): self.feeds[i]=EventFeed(n,i)
    def owner(self,c):
        matches=[f for f in self.feeds.values() if f.mapped(c)]
        return matches[0] if len(matches)==1 else None
    def mapped(self,c):
        with self.lock: return self.owner(c) is not None
    def desired(self,c,mode,now=None):
        if mode not in EVENT_MODES:return mode
        with self.lock:
            f=self.owner(c); return f.desired(c,mode,now) if f else 'SD'
    def save(self,data):
        if data.get('confirm')!='SAVE EVENT': raise Problem('Cần xác nhận SAVE EVENT.')
        action=data.get('action','save'); i=data.get('id')
        with self.lock:
            f=self.feeds.get(i) if isinstance(i,str) else None
            if i and not f: raise Problem('Nguồn không tồn tại.',404)
            if action=='check':
                targets=[f] if f else list(self.feeds.values())
                for target in targets:
                    with target.lock:target.check_revision+=1
                return {'ok':True,'queued':len(targets)}
            if action=='test':
                if not f or not f.cfg or not f.cfg.get('enabled',True):raise Problem('Bật nguồn trước khi test.')
                with f.lock:f.finish_all();f.generation+=1;f.last=0.;f.last_wall=None;f.error='Reconnecting'
                return {'ok':True}
            if action=='delete':
                if not f:raise Problem('Chọn nguồn.')
                with f.lock:
                    f.path.unlink(missing_ok=True); f.retired=True; f.generation+=1; f.cfg=None; f.history_path.unlink(missing_ok=True); f.active.clear(); f.history.clear()
                self.feeds.pop(i); return {'ok':True}
            if action=='disable' or data.get('enabled') is False:
                if not f or not f.cfg:raise Problem('Chọn nguồn.')
                with f.lock:
                    cfg={**f.cfg,'enabled':False}; atomic_json(f.path,cfg); f.finish_all(); f.cfg=cfg; f.generation+=1; f.last=0.; f.error='Disabled'
                return {'ok':True}
            if action!='save':raise Problem('Action không hợp lệ.')
            if not f:
                if sum(bool(x.cfg) for x in self.feeds.values())>=8:raise Problem('Tối đa 8 nguồn ISAPI.')
                i=secrets.token_hex(6); f=EventFeed(self.n,i)
            data=dict(data)
            if not data.get('password') and f.cfg:
                if data.get('url','').rstrip('/')!=f.cfg.get('url') or data.get('username')!=f.cfg.get('username'):raise Problem('Đổi URL/tài khoản cần nhập lại mật khẩu ISAPI.')
                data['password']=f.cfg.get('password','')
            cfg=f.build(data)
            for other in self.feeds.values():
                if other is not f and set(cfg['mapping']) & set((other.cfg or {}).get('mapping',{})):raise Problem('Camera đã map nguồn khác. Gỡ mapping cũ trước.',409)
            with f.lock:
                atomic_json(f.path,cfg); f.finish_all(); f.cfg=cfg; f.generation+=1; f.last=0.; f.last_wall=None; f.error='Connecting'
            self.feeds[i]=f; return {'ok':True,'id':i}
    def details(self,data):
        with self.lock:
            f=self.feeds.get(data.get('id'))
            if not f or not f.cfg:raise Problem('Nguồn không tồn tại.',404)
            with f.lock:
                cfg=f.cfg; return {**{k:cfg.get(k) for k in ('name','url','username','tls','pin','post')},'name':cfg.get('name','Hikvision DVR'),'heartbeat':cfg.get('heartbeat',35),'retry':cfg.get('retry',3),'id':f.id,'enabled':cfg.get('enabled',True),'passwordSet':bool(cfg.get('password')),'mapping':{c:e['channel'] for c,e in cfg['mapping'].items()}}
    def status(self):
        with self.lock:
            sources=[]; mapping={}; active={}; cameras={}
            for i,f in self.feeds.items():
                if not f.cfg:continue
                s=f.status(); cfg=f.cfg; name=cfg.get('name','Hikvision DVR'); enabled=cfg.get('enabled',True)
                sources.append({'id':i,'name':name,'enabled':enabled,**s})
                for c,e in cfg['mapping'].items():
                    valid=self.owner(c) is f
                    if valid: mapping[c]=e['channel']
                    if valid and c in s['active'] and s['connected']:active[c]=s['active'][c]
                    health=f.health(c); connected=valid and s['connected']; receiving=active.get(c,0)>0
                    cameras[c]={'sourceId':i,'sourceName':name,'channel':e['channel'],'mapped':valid,'connected':connected,'active':active.get(c,0),'phase':('VMD' if c in s.get('recentVMD',[]) else 'POST') if receiving else 'IDLE','health':health,'fallback':not connected or (not receiving and health['state']!='READY'),'lastMotion':f.last_motion(c) if valid else None}
            return {'configured':bool(sources),'connected':any(s['connected'] for s in sources),'sources':sources,'mapping':mapping,'active':active,'cameras':cameras}
    def remove_camera(self,c):
        with self.lock:
            for f in self.feeds.values():f.remove_camera(c)
    def expire(self):
        with self.lock:
            for f in self.feeds.values():f.expire()
    def intervals(self,c,start,end):
        with self.lock:return sorted((e for f in self.feeds.values() for e in f.intervals(c,start,end)),key=lambda e:e['start'])
    def listener(self):
        while True:
            with self.lock:
                for i,f in self.feeds.items():
                    if f.cfg and (i not in self.threads or not self.threads[i].is_alive()):
                        t=threading.Thread(target=f.listener,daemon=True);self.threads[i]=t;t.start()
                    if f.cfg and (i not in self.check_threads or not self.check_threads[i].is_alive()):
                        t=threading.Thread(target=f.check_worker,daemon=True);self.check_threads[i]=t;t.start()
                for i,t in list(self.check_threads.items()):
                    if i not in self.feeds and not t.is_alive():self.check_threads.pop(i)
                for i,t in list(self.threads.items()):
                    if i not in self.feeds and not t.is_alive():self.threads.pop(i)
            time.sleep(.5)
    def export(self):
        with self.lock:
            return [{'id':i,**json.loads(json.dumps(f.cfg))} for i,f in self.feeds.items() if f.cfg]
    def prepare_import(self,items,registry):
        if not isinstance(items,list) or len(items)>8:raise Problem('Backup event sources không hợp lệ.')
        prepared=[]; seen=set(); ids=set()
        for item in items:
            if not isinstance(item,dict):raise Problem('Backup event source không hợp lệ.')
            i=item.get('id'); m=item.get('mapping')
            if not isinstance(i,str) or not re.fullmatch(r'(?:legacy|[a-f0-9]{12})',i) or i in ids or not isinstance(m,dict):raise Problem('Backup event mapping không hợp lệ.')
            if any(not isinstance(e,dict) for e in m.values()) or seen & set(m):raise Problem('Backup event mapping trùng.')
            # Retain only identity-valid mappings; old/stale mapping never attaches to replacement camera.
            f=EventFeed(self.n,i); clean={c:e.get('channel') for c,e in m.items() if e.get('identity')==f.identity_for(c,registry) and c in registry and not registry[c].get('archived')}
            cfg=f.build({**item,'mapping':clean},registry,enabled=False); prepared.append((i,cfg));seen.update(m);ids.add(i)
        return prepared
    def restore(self,prepared):
        with self.lock:
            if any(f.cfg for f in self.feeds.values()):return {'eventSourcesRestored':0,'eventSourcesSkipped':len(prepared)}
            for i,cfg in prepared:
                f=self.feeds.get(i) or EventFeed(self.n,i)
                with f.lock:atomic_json(f.path,cfg);f.cfg=cfg;f.last=0.;f.error='Disabled (restored)';f.generation+=1
                self.feeds[i]=f
            return {'eventSourcesRestored':len(prepared),'eventSourcesSkipped':0}

class NVR:
    def __init__(self, cfg):
        self.cfg=cfg; self.root=Path(cfg['recordings']); self.mount=Path(cfg['mount']); self.hard=float(cfg['hardGiB'])
        self.state=Path(cfg['state']); self.state.mkdir(parents=True,exist_ok=True)
        self.cache=Path(cfg['cache']); self.cache.mkdir(parents=True,exist_ok=True)
        self.settings_file=self.state/'settings.json'; self.lock=threading.RLock(); self.scan_lock=threading.Lock(); self.remux_lock=threading.Lock(); self.mode_lock=threading.Lock()
        self.snapshot=[]; self.scan_at=0; self.probes=collections.OrderedDict(); self.sessions={}; self.plans={}; self.last_quota='Chưa chạy'; self.last_mode=''; self.cpu_prev=None; self.admin_failures=[]; self.admin_sessions={}; self.audio_lock=threading.Lock(); self.audio_relay=None
        self.registry_file=self.state/'cameras.json'; self.registry=json.loads(self.registry_file.read_text()) if self.registry_file.exists() else {}
        self.legacy=[] if cfg.get('fresh') else list(CAMS)
        self.settings={'totalGiB':self.hard,'cameraGiB':{c:0 for c in self.cams},'modes':{},'defaultAspectRatio':'auto'}
        if self.settings_file.exists():
            saved=json.loads(self.settings_file.read_text()); self.settings.update(saved)
        self.settings['totalGiB']=min(self.hard,max(0.05,float(self.settings['totalGiB'])))
        self.settings['cameraGiB']={c:min(self.hard,max(0,float(self.settings['cameraGiB'].get(c,0)))) for c in self.cams}
        self.settings['modes']={c:m for c,m in self.settings['modes'].items() if c in self.cams and m in ALL_MODES}
        for c,e in self.registry.items(): self.settings['modes'].setdefault(c,'OFF' if e.get('archived') else e.get('mode','SD'))
        if not self.registry_file.exists(): atomic_json(self.registry_file,self.registry)
        if not self.settings_file.exists(): atomic_json(self.settings_file,self.settings)
        for f in self.cache.glob('*.tmp'): f.unlink(missing_ok=True)
        self.events=EventManager(self)
    @property
    def cams(self): return sorted(set(self.legacy)|set(self.registry))
    def has_hd(self,c): return c in self.legacy or bool(self.registry.get(c,{}).get('hd'))
    @property
    def paths(self): return [p for c in self.cams for p in ([c,c+'hd'] if self.has_hd(c) else [c])]
    @staticmethod
    def source(value):
        if not isinstance(value,str) or len(value)>2048 or any(x.isspace() or ord(x)<32 for x in value): raise Problem('RTSP URL không hợp lệ.')
        try:
            u=urlsplit(value)
            if u.scheme not in ('rtsp','rtsps') or not u.hostname or u.fragment or u.port==0: raise ValueError()
        except ValueError: raise Problem('Chỉ hỗ trợ URL rtsp:// hoặc rtsps:// hợp lệ.')
        return value
    def reconcile_cameras(self):
        if not self.registry: return
        actual={p['name']:p for p in (mtx('/config/paths/list?itemsPerPage=100').get('items') or [])}
        for c,entry in list(self.registry.items()):
            if entry.get('archived'):
                for path in (c,c+'hd'):
                    if path in actual: mtx('/config/paths/delete/'+path)
                continue
            mode=self.settings['modes'].get(c,entry.get('mode','SD')); pair=MODES[self.events.desired(c,mode)]
            for p,src,rec in ((c,entry['sd'],pair[0]),(c+'hd',entry.get('hd'),pair[1])):
                if not src: continue
                # Keep on-demand if filesystem protection has tripped; don't re-enable recording.
                if rec and (not self.storage_ok() or disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB): rec=False
                desired={'source':src,'sourceOnDemand':not rec,'record':rec,'rtspTransport':'tcp','sourceOnDemandStartTimeout':'20s','sourceOnDemandCloseAfter':'10s'}
                if p not in actual: mtx('/config/paths/add/'+p,desired)
                elif any(actual[p].get(k)!=v for k,v in desired.items() if k not in ('sourceOnDemandStartTimeout','sourceOnDemandCloseAfter')): mtx('/config/paths/patch/'+p,desired)
    def add_camera(self,data):
        if data.get('confirm')!='ADD': raise Problem('Cần xác nhận ADD.')
        label=str(data.get('label','')).strip(); channel=str(data.get('channel','')).strip()
        if not 1<=len(label)<=64 or len(channel)>32: raise Problem('Tên camera 1–64 ký tự; kênh tối đa 32 ký tự.')
        sd=self.source(data.get('sd')); hd=self.source(data['hd']) if data.get('hd') else None
        mode=data.get('mode','SD')
        if mode not in ('OFF','SD'): raise Problem('Khi thêm chỉ chọn OFF hoặc SD.')
        if mode=='SD':
            self.guard()
            if disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB: raise Problem('Dung lượng an toàn không đủ.',409)
        with self.mode_lock:
            if len(self.cams)>=32: raise Problem('Tối đa 32 camera.')
            actual={p['name'] for p in (mtx('/config/paths/list?itemsPerPage=100').get('items') or [])}
            c=next((f'cam{i:02d}' for i in range(1,100) if f'cam{i:02d}' not in self.cams and f'cam{i:02d}' not in actual and f'cam{i:02d}hd' not in actual and not (self.root/f'cam{i:02d}').exists() and not (self.root/f'cam{i:02d}hd').exists()),None)
            if not c: raise Problem('Không còn ID camera.')
            with self.lock:
                self.registry[c]={'label':label,'channel':channel or '—','sd':sd,'hd':hd,'mode':mode,**display_fields(data)}
                atomic_json(self.registry_file,self.registry)
                self.settings['cameraGiB'][c]=0; self.settings['modes'][c]=mode; atomic_json(self.settings_file,self.settings)
                self.scan_at=0
            try: self.reconcile_cameras()
            except Problem: return {'ok':True,'name':c,'pending':True}
        return {'ok':True,'name':c,'pending':False}
    def bulk_camera(self,data):
        if data.get('confirm')!='BULK ADD': raise Problem('Cần xác nhận BULK ADD.')
        host=data.get('host'); port=data.get('port'); user=data.get('username'); pw=data.get('password'); channels=data.get('channels'); mode=data.get('mode','OFF')
        if not isinstance(host,str) or not re.fullmatch(r'[a-zA-Z0-9.-]{1,253}',host) or type(port)!=int or not 1<=port<=65535: raise Problem('Hostname/IPv4 hoặc port không hợp lệ.')
        if not all(isinstance(v,str) and 1<=len(v)<=256 for v in (user,pw)): raise Problem('Username/password RTSP bắt buộc (1–256 ký tự).')
        if not isinstance(channels,list) or not 1<=len(channels)<=32 or any(type(v)!=int or not 1<=v<=64 for v in channels) or len(set(channels))!=len(channels): raise Problem('Chọn 1–32 kênh khác nhau từ 1 đến 64.')
        if mode not in ('OFF','SD'): raise Problem('Khi thêm chỉ chọn OFF hoặc SD.')
        fields=display_fields(data)
        prefix=f'rtsp://{quote(user,safe="")}:{quote(pw,safe="")}@{host}:{port}/Streaming/Channels/'
        with self.mode_lock,self.lock:
            if len(self.cams)+len(channels)>32: raise Problem('Tối đa 32 camera, kể cả archived.')
            if mode=='SD':
                self.guard()
                if disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB: raise Problem('Dung lượng an toàn không đủ.',409)
            actual={p['name'] for p in mtx('/config/paths/list?itemsPerPage=100').get('items',[])}
            registry=dict(self.registry); settings=json.loads(json.dumps(self.settings)); names=[]
            # Reject duplicate endpoints even when a different account is supplied.
            def endpoint(src):
                u=urlsplit(src);return (u.hostname,u.port or 554,u.path,u.query)
            existing={endpoint(e['sd']) for e in registry.values()}
            for ch in channels:
                sd=self.source(prefix+str(ch*100+2)); hd=self.source(prefix+str(ch*100+1))
                if endpoint(sd) in existing: raise Problem('Kênh '+str(ch)+' đã tồn tại; không thêm trùng.',409)
                c=next((f'cam{i:02d}' for i in range(1,100) if f'cam{i:02d}' not in registry and f'cam{i:02d}' not in self.legacy and f'cam{i:02d}' not in actual and f'cam{i:02d}hd' not in actual and not (self.root/f'cam{i:02d}').exists() and not (self.root/f'cam{i:02d}hd').exists()),None)
                if not c: raise Problem('Không còn ID camera.')
                registry[c]={'label':c.upper(),'channel':str(ch),'sd':sd,'hd':hd,'mode':mode,**fields}; settings['cameraGiB'][c]=0; settings['modes'][c]=mode; names.append(c); existing.add(endpoint(sd))
            self.persist_registry(registry,settings)
        with self.mode_lock: return {**self.sync_result(),'names':names,'count':len(names)}
    def set_display(self,data):
        if data.get('confirm')!='DISPLAY': raise Problem('Cần xác nhận DISPLAY.')
        value=aspect(data.get('defaultAspectRatio'))
        with self.lock:
            settings={**self.settings,'defaultAspectRatio':value}; atomic_json(self.settings_file,settings); self.settings=settings
        return {'ok':True,'defaultAspectRatio':value}
    def managed_camera(self,c):
        if c not in self.registry: raise Problem('Camera chưa thuộc registry động.',409)
        return self.registry[c]
    def persist_registry(self,registry,settings):
        # Both files are individually atomic; preserve the previous generation for recovery.
        with self.lock:
            atomic_json(self.state/'registry-recovery.json',{'cameras':self.registry,'settings':self.settings})
            atomic_json(self.registry_file,registry)
            try: atomic_json(self.settings_file,settings)
            except Exception:
                atomic_json(self.registry_file,self.registry); raise
            self.registry=registry; self.settings=settings; self.scan_at=0
    def sync_result(self):
        try: self.reconcile_cameras(); return {'ok':True,'pending':False}
        except Problem: return {'ok':True,'pending':True}
    def edit_camera(self,data):
        if data.get('confirm')!='EDIT': raise Problem('Cần xác nhận EDIT.')
        c=data.get('camera')
        with self.mode_lock, self.lock:
            old=self.managed_camera(c); label=str(data.get('label','')).strip(); channel=str(data.get('channel','')).strip()
            if not 1<=len(label)<=64 or len(channel)>32: raise Problem('Tên/kênh không hợp lệ.')
            if old.get('archived'): raise Problem('Khôi phục camera trước khi sửa.',409)
            entry={**old,'label':label,'channel':channel or '—','sd':self.source(data['sd']) if data.get('sd') else old['sd'],'hd':self.source(data['hd']) if data.get('hd') else old.get('hd'),**display_fields(data,old)}
            self.persist_registry({**self.registry,c:entry},self.settings)
            if all(entry.get(k)==old.get(k) for k in ('sd','hd')): return {'ok':True,'pending':False}
        with self.mode_lock: return self.sync_result()
    def archive_camera(self,data):
        c=data.get('camera'); action=data.get('confirm')
        if action not in ('ARCHIVE','RESTORE'): raise Problem('Cần xác nhận ARCHIVE hoặc RESTORE.')
        with self.mode_lock, self.lock:
            old=self.managed_camera(c); entry={**old,'archived':action=='ARCHIVE','mode':'OFF'}
            settings=json.loads(json.dumps(self.settings)); settings['modes'][c]='OFF'
            self.persist_registry({**self.registry,c:entry},settings)
        with self.mode_lock: return self.sync_result()
    def delete_camera(self,data):
        c=data.get('camera')
        if not isinstance(c,str) or not re.fullmatch(r'cam[0-9]{2}',c) or data.get('confirm')!='DELETE CAMERA': raise Problem('Cần xác nhận DELETE CAMERA.')
        with self.mode_lock, self.cleanup_lock(), self.lock:
            old=self.managed_camera(c)
            if not old.get('archived'): raise Problem('Archive camera trước khi xóa vĩnh viễn.',409)
            actual={p['name'] for p in (mtx('/config/paths/list?itemsPerPage=100').get('items') or [])}
            if any(p in actual for p in (c,c+'hd')): raise Problem('Chờ MediaMTX ngắt path trước khi xóa.',409)
            files=[]; folders=[]
            for path in (c,c+'hd'):
                folder=self.root/path
                if folder.is_symlink(): raise Problem('Thư mục camera không an toàn.',409)
                if not folder.exists(): continue
                if not folder.is_dir(): raise Problem('Đường dẫn camera không hợp lệ.',409)
                folders.append(folder)
                for f in folder.iterdir():
                    info=f.lstat()
                    if not stat.S_ISREG(info.st_mode) or not NAME.fullmatch(f.name): raise Problem('Có file lạ; cần kiểm tra thủ công, không xóa.',409)
                    if time.time()-info.st_mtime<180: raise Problem('Còn file mới ghi trong 180 giây; thử lại sau.',409)
                    files.append((f,info))
            if files and data.get('deleteRecordings') is not True: raise Problem('Camera còn video. Dùng Archive để giữ video, hoặc xác nhận xóa toàn bộ video.',409)
            # No stream is configured, shared cleanup lock held; verify every inode before unlink.
            for f,info in files:
                self.guard(); now=f.lstat()
                if (now.st_dev,now.st_ino,now.st_size,now.st_mtime_ns)!=(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns): raise Problem('File đã thay đổi; dừng xóa, kiểm tra lại.',409)
                f.unlink()
            for folder in folders: folder.rmdir()
            settings=json.loads(json.dumps(self.settings)); settings['modes'].pop(c,None); settings['cameraGiB'].pop(c,None)
            registry=dict(self.registry); registry.pop(c)
            self.persist_registry(registry,settings)
            self.plans.clear(); self.sessions.clear()
            self.events.remove_camera(c)
            return {'ok':True,'deletedFiles':len(files)}
    def test_camera(self,data):
        c=data.get('camera'); old=self.managed_camera(c); quality=data.get('quality')
        if old.get('archived') or quality not in ('sd','hd') or (quality=='hd' and not old.get('hd')): raise Problem('Stream không khả dụng.',409)
        path=c+('hd' if quality=='hd' else '')
        # Test only through local MediaMTX; never put source credentials in ffprobe arguments.
        try:
            p=subprocess.run(['ffprobe','-v','error','-rtsp_transport','tcp','-show_entries','stream=codec_type,codec_name,width,height,r_frame_rate,sample_aspect_ratio,display_aspect_ratio,sample_rate,channels','-of','json','rtsp://127.0.0.1:8554/'+path],capture_output=True,timeout=25,check=True)
            streams=json.loads(p.stdout).get('streams',[])
            video=next((x for x in streams if x.get('codec_type')=='video'),None)
            if video is None: raise ValueError()
            return {'ok':True,'video':video,'audio':[x for x in streams if x.get('codec_type')=='audio']}
        except Exception: raise Problem('Không đọc được stream qua MediaMTX trong 25 giây. Kiểm tra URL, kết nối và log.',422)
    @staticmethod
    def backup_key(password,salt):
        if not isinstance(password,str) or not 12<=len(password)<=256: raise Problem('Mật khẩu backup phải có 12–256 ký tự.')
        return hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000,dklen=32)
    def export_config(self,data):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        if self.legacy: raise Problem('Chỉ export registry động; camera YAML cũ cần migrate trước.',409)
        salt=secrets.token_bytes(16); nonce=secrets.token_bytes(12)
        with self.mode_lock, self.lock:
            raw=json.dumps({'version':1,'cameras':self.registry,'settings':self.settings,'eventSources':self.events.export()},ensure_ascii=False).encode()
        encrypted=AESGCM(self.backup_key(data.get('backupPassword'),salt)).encrypt(nonce,raw,b'MiniNVR-config-v1')
        return {'format':'mini-nvr-encrypted-v1','data':base64.b64encode(salt+nonce+encrypted).decode()}
    def import_config(self,data):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        if data.get('confirm')!='RESTORE' or self.legacy: raise Problem('Chỉ restore registry động; cần xác nhận RESTORE.')
        pack=data.get('backup'); password=data.get('backupPassword')
        if not isinstance(pack,dict) or pack.get('format')!='mini-nvr-encrypted-v1' or not isinstance(pack.get('data'),str): raise Problem('Định dạng backup không hợp lệ.')
        try:
            blob=base64.b64decode(pack['data'],validate=True)
            if not 44<=len(blob)<=350000: raise ValueError()
            obj=json.loads(AESGCM(self.backup_key(password,blob[:16])).decrypt(blob[16:28],blob[28:],b'MiniNVR-config-v1'))
        except Exception: raise Problem('Không giải mã được backup; sai mật khẩu hoặc file bị thay đổi.')
        if not isinstance(obj,dict) or obj.get('version')!=1 or not isinstance(obj.get('cameras'),dict) or not isinstance(obj.get('settings'),dict): raise Problem('Nội dung backup không hợp lệ.')
        imported=obj['cameras']; cfg=obj['settings']; clean={}; modes={}; quotas={}
        if not isinstance(cfg.get('modes'),dict) or not isinstance(cfg.get('cameraGiB'),dict): raise Problem('Thiếu recording mode hoặc quota.')
        total=number(cfg.get('totalGiB'),.05,self.hard,'Quota tổng backup (hard cap host mới)')
        default=aspect(cfg.get('defaultAspectRatio','auto'))
        for c,e in imported.items():
            if not re.fullmatch(r'cam(?:0[1-9]|[1-9][0-9])',c) or not isinstance(e,dict): raise Problem('ID camera không hợp lệ.')
            label=e.get('label'); channel=e.get('channel'); archived=e.get('archived',False)
            if not isinstance(label,str) or not 1<=len(label)<=64 or not isinstance(channel,str) or len(channel)>32 or type(archived)!=bool: raise Problem('Metadata camera không hợp lệ.')
            sd=self.source(e.get('sd')); hd=self.source(e['hd']) if e.get('hd') else None
            mode=cfg['modes'].get(c,e.get('mode','OFF'))
            if mode not in ALL_MODES or (mode in HD_MODES and not hd) or (archived and mode!='OFF'): raise Problem('Mode backup không hợp lệ.')
            clean[c]={'label':label,'channel':channel,'sd':sd,'hd':hd,'archived':archived,'mode':mode,**display_fields(e)}; modes[c]=mode
            quotas[c]=number(cfg['cameraGiB'].get(c,0),0,total,c)
        with self.mode_lock, self.lock:
            if len(set(self.registry)|set(clean))>32: raise Problem('Tối đa 32 camera (kể cả archived).')
            actual={p['name'] for p in mtx('/config/paths/list?itemsPerPage=100').get('items',[])}
            for c,e in clean.items():
                if c not in self.registry and any(p in actual or (self.root/p).exists() for p in (c,c+'hd')): raise Problem('ID '+c+' đã có path hoặc bản ghi ngoài registry.',409)
                if c in self.registry and any(e.get(k)!=self.registry[c].get(k) for k in ('sd','hd')): raise Problem('ID '+c+' đang thuộc URL khác. Restore vào registry trống hoặc sửa camera trước.',409)
            self.guard()
            if any(m!='OFF' for m in modes.values()) and (disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB): raise Problem('Dung lượng an toàn không đủ.',409)
            # Never lower quota through import: avoid unintended automatic deletion on existing host.
            settings=json.loads(json.dumps(self.settings)); settings['totalGiB']=total if not self.registry else max(total,settings['totalGiB'])
            settings['cameraGiB'].update({c:q if c not in self.registry else settings['cameraGiB'].get(c,0) for c,q in quotas.items()}); settings['modes'].update(modes)
            if 'defaultAspectRatio' in cfg or not self.registry: settings['defaultAspectRatio']=default
            # Older backups have no display fields: preserve existing overrides when merging.
            for c,e in clean.items():
                if c in self.registry:
                    e.update(display_fields(imported[c],self.registry[c]))
            prepared=self.events.prepare_import(obj.get('eventSources',[]),{**self.registry,**clean})
            self.persist_registry({**self.registry,**clean},settings)
            event_result=self.events.restore(prepared)
        with self.mode_lock: return {**self.sync_result(),'count':len(clean),**event_result}
    def change_password(self,data):
        new=data.get('newPassword'); path=self.cfg.get('_configFile')
        if data.get('confirm')!='CHANGE' or not isinstance(new,str) or not 10<=len(new)<=256 or not path: raise Problem('Mật khẩu mới 10–256 ký tự; cần xác nhận CHANGE.')
        with self.lock:
            salt=secrets.token_bytes(16); value=salt.hex()+':'+hashlib.pbkdf2_hmac('sha256',new.encode(),salt,300000).hex()
            cfg={k:v for k,v in self.cfg.items() if k!='_configFile'}; cfg['adminHash']=value
            atomic_json(Path(path),cfg); self.cfg['adminHash']=value; self.admin_sessions.clear()
        return {'ok':True}
    @staticmethod
    def duration_seconds(value):
        if not isinstance(value,str): return None
        units={'h':3600,'m':60,'s':1,'d':86400,'ms':.001,'us':.000001,'µs':.000001,'ns':.000000001}
        pieces=re.findall(r'(\d+(?:\.\d+)?)(ms|us|µs|ns|h|m|s|d)',value)
        if not pieces or ''.join(a+b for a,b in pieces)!=value: return None
        return sum(float(a)*units[b] for a,b in pieces)
    def forecast(self,rows,conf,cameras,settings,valid):
        now=time.time(); total_rate=0; missing=False; limits=[]; enabled=0
        for c in cameras:
            rate=0; unknown=False; caps=[]; active=0
            for st in c['streams']:
                if not st['record']: continue
                active+=1; enabled+=1
                sample=[r for r in rows if r['path']==st['path'] and r['playable'] and r['start']>=now-1800 and r['duration']>0]
                seconds=sum(r['duration'] for r in sample)
                if seconds<60 or len(sample)<2: unknown=True
                else: rate+=sum(r['allocated'] for r in sample)/seconds
                retention=self.duration_seconds(conf.get(st['path'],{}).get('recordDeleteAfter'))
                if retention: caps.append(retention); limits.append(retention)
            c['bytesPerSecond']=rate if active and not unknown else (0 if not active else None)
            c['retentionCapSeconds']=min(caps) if caps else None
            c['historySeconds']=max(0,now-min((r['start'] for r in rows if r['path'] in (c['name'],c['name']+'hd')),default=now))
            if unknown: missing=True
            total_rate+=rate
        used=sum(r['allocated'] for r in rows)
        # Root reserve is a separate safety condition on external storage, not its capacity.
        root_free=disk('/')['free']; extra=0
        if valid and root_free>=3*GIB:
            limits_extra=[settings['totalGiB']*GIB-used,disk(self.root)['free']-2*GIB]
            if self.root.stat().st_dev==Path('/').stat().st_dev: limits_extra.append(root_free-3*GIB)
            extra=max(0,min(limits_extra))
        budget=min(settings['totalGiB']*GIB,used+extra)
        common=budget/total_rate if total_rate and not missing else None
        for c in cameras:
            r=c['bytesPerSecond']; q=c['quotaGiB']*GIB; caps=[x for x in (common,c['retentionCapSeconds'],q/r if q and r else None) if x is not None]
            c['estimatedRetentionSeconds']=min(caps) if r and not missing and caps else None
            c['untilQuotaSeconds']=max(0,q-c['bytes'])/r if q and r else None
        caps=[x for x in (common,min(limits) if limits else None,*(c['estimatedRetentionSeconds'] for c in cameras)) if x is not None]
        return {'bytesPerSecond':total_rate if enabled and not missing else (0 if not enabled else None),'estimatedRetentionSeconds':min(caps) if common is not None and caps else None,'untilQuotaSeconds':extra/total_rate if total_rate and not missing else None,'historySeconds':max(0,now-min((r['start'] for r in rows),default=now)),'sampleMissing':missing,'enabledStreams':enabled,'safeExtraBytes':extra}
    def check_admin(self,data):
        # Second credential: existing Basic Auth is viewing access only.
        password=data.get('adminPassword'); stored=self.cfg.get('adminHash','')
        if not isinstance(password,str) or not 1<=len(password)<=256 or ':' not in stored: raise Problem('Cần mật khẩu quản trị Mini NVR.',403)
        with self.lock:
            self.admin_failures=[t for t in self.admin_failures if time.monotonic()-t<60]
            if len(self.admin_failures)>=5: raise Problem('Quá nhiều lần thử; đợi 60 giây.',429)
            salt,digest=stored.split(':',1)
            calc=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),300000).hex()
            if not hmac.compare_digest(calc,digest):
                self.admin_failures.append(time.monotonic()); raise Problem('Sai mật khẩu quản trị.',403)
            self.admin_failures.clear()
    def admin_login(self,data):
        self.check_admin(data)
        token=secrets.token_urlsafe(32); now=time.monotonic(); key=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            self.admin_sessions={k:v for k,v in self.admin_sessions.items() if v[0]>now and v[1]>now}
            while len(self.admin_sessions)>=32: self.admin_sessions.pop(next(iter(self.admin_sessions)))
            self.admin_sessions[key]=(now+1800,now+28800)
        return token
    def admin_session(self,token,touch=False):
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',token): return False
        key=hashlib.sha256(token.encode()).hexdigest(); now=time.monotonic()
        with self.lock:
            v=self.admin_sessions.get(key)
            if not v or min(v)<=now:
                self.admin_sessions.pop(key,None); return False
            if touch: self.admin_sessions[key]=(min(now+1800,v[1]),v[1])
            return True
    def admin_logout(self,token):
        if isinstance(token,str):
            with self.lock: self.admin_sessions.pop(hashlib.sha256(token.encode()).hexdigest(),None)
    def storage_ok(self):
        return self.root.is_dir() and not self.root.is_symlink() and self.root.resolve()==self.root and (self.mount==Path('/') or self.mount.is_mount()) and (self.root==self.mount or self.mount in self.root.parents) and self.root.stat().st_dev==self.mount.stat().st_dev
    def guard(self):
        if not self.storage_ok(): raise Problem('Storage không được mount đúng; đã khóa ghi/xóa qua Web UI.',503)
    @contextlib.contextmanager
    def cleanup_lock(self):
        self.guard()
        with open(self.cfg['lock'],'r+') as f:
            try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: raise Problem('Cleanup đang chạy, thử lại sau.',409)
            try: yield
            finally: fcntl.flock(f,fcntl.LOCK_UN)
    def scan(self,force=False):
        self.guard()
        with self.scan_lock:
            if not force and time.monotonic()-self.scan_at<4: return self.snapshot
            rows=[]; now=time.time()
            for path in self.paths:
                folder=self.root/path
                if not folder.is_dir() or folder.is_symlink(): continue
                group=[]
                for p in folder.iterdir():
                    t=timestamp(p.name)
                    if t is None: continue
                    try: s=p.lstat()
                    except FileNotFoundError: continue
                    if not stat.S_ISREG(s.st_mode): continue
                    key=hashlib.sha256(f'{path}/{p.name}:{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}'.encode()).hexdigest()[:32]
                    group.append({'id':key,'path':path,'file':p.name,'start':t,'mtime':s.st_mtime,'mtime_ns':s.st_mtime_ns,'inode':s.st_ino,'dev':s.st_dev,'size':s.st_size,'allocated':max(s.st_size,s.st_blocks*512)})
                group.sort(key=lambda r:r['start'])
                for i,r in enumerate(group):
                    newest=i==len(group)-1
                    r['protected']=newest or now-r['mtime']<180
                    r['playable']=r['size']>0 and (not newest or now-r['mtime']>120) and now-r['mtime']>4
                    # Wall-clock approximation for overview only. ffprobe gives actual duration for playback.
                    dur=max(0,min(180,r['mtime']-r['start']))
                    if i+1<len(group): dur=min(dur,max(0,group[i+1]['start']-r['start']))
                    r['duration']=dur
                rows.extend(group)
            self.snapshot=sorted(rows,key=lambda r:r['start']); self.scan_at=time.monotonic(); return self.snapshot
    def find(self,key):
        if not re.fullmatch('[0-9a-f]{32}',str(key)): raise Problem('ID bản ghi không hợp lệ.')
        r=next((r for r in self.scan() if r['id']==key),None)
        if not r: r=next((r for r in self.scan(True) if r['id']==key),None)
        if not r: raise Problem('Bản ghi đã hết retention hoặc bị xóa.',404)
        return r
    def open_record(self,r):
        self.guard(); folder=self.root/r['path']
        if folder.is_symlink(): raise Problem('Storage path không an toàn.',409)
        try:
            fd=os.open(folder/r['file'],os.O_RDONLY|os.O_NOFOLLOW); f=os.fdopen(fd,'rb'); s=os.fstat(fd)
            if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)!=(r['dev'],r['inode'],r['size'],r['mtime_ns']) or not stat.S_ISREG(s.st_mode): f.close(); raise Problem('Bản ghi đang thay đổi.',409)
            return f
        except FileNotFoundError: raise Problem('Bản ghi không còn tồn tại.',404)
    def probe(self,r):
        with self.lock:
            if r['id'] in self.probes: self.probes.move_to_end(r['id']); return self.probes[r['id']]
        with self.open_record(r) as f:
            try:
                p=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name,profile,sample_rate,channels,duration:format=duration','-of','json',f'/proc/self/fd/{f.fileno()}'],pass_fds=(f.fileno(),),capture_output=True,timeout=10,check=True)
                data=json.loads(p.stdout); v=next(x for x in data['streams'] if x.get('codec_type')=='video'); dur=float(v.get('duration') or data['format']['duration']); codec=v['codec_name']
                if not math.isfinite(dur) or not 0<dur<=600 or codec not in ('hevc','h264'): raise ValueError()
                result=(dur,codec,next((x for x in data['streams'] if x.get('codec_type')=='audio'),None))
            except Exception: raise Problem('Không đọc được H.264/H.265 hoặc duration của bản ghi.',422)
        with self.lock:
            self.probes[r['id']]=result
            while len(self.probes)>4096: self.probes.popitem(last=False)
        return result
    def status(self):
        valid=self.storage_ok(); rows=self.scan() if valid else []
        with self.lock:
            vals=[int(x) for x in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]; idle=vals[3]+vals[4]; total=sum(vals); cpu=None
            if self.cpu_prev and total>self.cpu_prev[0]: cpu=round(100*(1-(idle-self.cpu_prev[1])/(total-self.cpu_prev[0])),1)
            self.cpu_prev=(total,idle); settings=json.loads(json.dumps(self.settings))
        mem={line.split(':')[0]:int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if ':' in line and len(line.split())>=2}
        try:
            conf={p['name']:p for p in (mtx('/config/paths/list?itemsPerPage=100').get('items') or [])}; states={p['name']:p for p in (mtx('/paths/list?itemsPerPage=100').get('items') or [])}; api=True
        except Problem: conf={}; states={}; api=False
        cameras=[]
        for i,c in enumerate(self.cams):
            streams=[]
            for p in (c,c+'hd'):
                rr=[r for r in rows if r['path']==p]; cf=conf.get(p,{}); st=states.get(p,{}); online=bool(st.get('online',st.get('ready',False)))
                last=max((r['mtime'] for r in rr),default=0); archived=bool(self.registry.get(c,{}).get('archived')); rec=(False if archived and api and p not in conf else cf.get('record')) if p in self.paths else False; recent=last>time.time()-180
                streams.append({'path':p,'online':online if api else None,'record':rec,'onDemand':cf.get('sourceOnDemand'),'tracks':st.get('tracks') or [],'files':len(rr),'bytes':sum(r['allocated'] for r in rr),'last':last or None,'recent':recent,'state':('UNAVAILABLE' if p not in self.paths else 'UNKNOWN' if not api else 'ARCHIVED' if archived and p not in conf else 'ONLINE' if online else 'IDLE' if cf.get('sourceOnDemand') else 'OFFLINE')})
            mode=next((m for m,pair in MODES.items() if tuple(x['record'] for x in streams)==pair and all(x['record'] is not None for x in streams)),None)
            cameras.append({'name':c,'channel':self.registry.get(c,{}).get('channel',9 if i==7 else i+1),'label':self.registry.get(c,{}).get('label',c.upper()),'dynamic':c in self.registry,'archived':bool(self.registry.get(c,{}).get('archived')),'hasHD':self.has_hd(c),**display_fields(self.registry.get(c,{})),'streams':streams,'mode':mode,'managed':settings['modes'].get(c),'bytes':sum(x['bytes'] for x in streams),'quotaGiB':settings['cameraGiB'].get(c,0)})
        forecast=self.forecast(rows,conf,cameras,settings,valid) if api and valid else {}
        return {'forecast':forecast,'time':time.time(),'host':socket.gethostname(),'cpu':cpu,'cores':os.cpu_count(),'ram':{'total':mem['MemTotal'],'available':mem['MemAvailable'],'used':mem['MemTotal']-mem['MemAvailable']},'swap':{'total':mem['SwapTotal'],'used':mem['SwapTotal']-mem['SwapFree']},'load':os.getloadavg(),'uptime':float(Path('/proc/uptime').read_text().split()[0]),'rootDisk':disk('/'),'storageDisk':disk(self.root) if valid else None,'storageOK':valid,'storagePath':str(self.root),'hardGiB':self.hard,'settings':settings,'totalBytes':sum(r['allocated'] for r in rows),'fileCount':len(rows),'protectedCount':sum(r['protected'] for r in rows),'api':api,'cameras':cameras,'lastQuota':self.last_quota,'lastMode':self.last_mode,'events':self.events.status()}
    def timeline(self,path,start,end):
        if path not in self.paths or not 0<end-start<=86401: raise Problem('Khoảng thời gian hoặc camera không hợp lệ.')
        rows=[r for r in self.scan() if r['path']==path and r['start']<end and r['start']+max(r['duration'],1)>start]
        return [{'id':r['id'],'start':r['start'],'duration':r['duration'],'bytes':r['size'],'playable':r['playable'],'protected':r['protected']} for r in rows]
    def recording_calendar(self,path,month):
        if path not in self.paths or not isinstance(month,str) or not re.fullmatch(r'\d{4}-\d{2}',month): raise Problem('Camera hoặc tháng không hợp lệ.')
        try:
            year,mon=map(int,month.split('-')); days=calendar.monthrange(year,mon)[1]
            start=dt.datetime(year,mon,1,tzinfo=TZ).timestamp(); end=start+days*86400
        except (ValueError,OverflowError): raise Problem('Tháng không hợp lệ.')
        result={}
        for r in self.scan():
            if r['path']!=path or r['size']<=0: continue
            a=max(start,r['start']); b=min(end,r['start']+max(r['duration'],1))
            if a>=b: continue
            day=dt.datetime.fromtimestamp(a,TZ).date()
            while True:
                midnight=dt.datetime.combine(day,dt.time.min,tzinfo=TZ).timestamp()
                if midnight>=b: break
                entry=result.setdefault(day.isoformat(),{'count':0,'playable':0,'first':None})
                entry['count']+=1
                if r['playable']:
                    entry['playable']+=1; t=max(midnight,a)
                    entry['first']=t if entry['first'] is None else min(t,entry['first'])
                day+=dt.timedelta(days=1)
        event_days=set()
        for e in self.events.intervals(path.removesuffix('hd'),start,end):
            a=max(start,e['start']); b=min(end,max(e['end'],e['start']+1)); day=dt.datetime.fromtimestamp(a,TZ).date()
            while dt.datetime.combine(day,dt.time.min,tzinfo=TZ).timestamp()<b:
                event_days.add(day.isoformat()); day+=dt.timedelta(days=1)
        return {'path':path,'month':month,'days':result,'eventDays':sorted(event_days)}
    def playlist(self,path,start,minutes):
        if path not in self.paths: raise Problem('Camera không hợp lệ.')
        end=start+number(minutes,1,60,'Thời lượng')*60
        rows=[r for r in self.scan(True) if r['path']==path and r['playable'] and r['start']<end and r['start']+max(r['duration'],1)>start-1]
        rows=rows[:100]; items=[]; offset=0
        for r in rows:
            try: dur,codec,audio=self.probe(r)
            except Problem: continue
            if r['start']+dur<=start: continue
            items.append({'id':r['id'],'start':r['start'],'duration':dur,'codec':codec,'offset':offset,'audio':audio_signature(audio),'sourceAudio':audio.get('codec_name') if audio else None}); offset+=dur
        if not items: raise Problem('Không có file đã hoàn thành có thể phát trong khoảng này.',404)
        # Mixed codec playlists are not portable; stop at a change.
        first=items[0]['codec']; sig=items[0]['audio']; cut=next((i for i,x in enumerate(items) if x['codec']!=first or x['audio']!=sig),len(items)); truncated=cut<len(items); items=items[:cut]
        token=secrets.token_urlsafe(18)
        with self.lock:
            self.sessions={k:v for k,v in self.sessions.items() if v['expires']>time.time()}
            while len(self.sessions)>=24: self.sessions.pop(next(iter(self.sessions)))
            self.sessions[token]={'expires':time.time()+3600,'items':items}
        return {'url':f'/nvr/vod/{token}/index.m3u8','segments':items,'seek':max(0,min(items[0]['duration']-0.1,start-items[0]['start'])),'videoOnly':sig==('none',),'codec':first,'truncated':truncated}
    def manifest(self,token):
        with self.lock: s=self.sessions.get(token)
        if not s or s['expires']<time.time(): raise Problem('Phiên playback đã hết hạn.',404)
        items=s['items']; out=['#EXTM3U','#EXT-X-VERSION:7','#EXT-X-PLAYLIST-TYPE:VOD','#EXT-X-MEDIA-SEQUENCE:0',f'#EXT-X-TARGETDURATION:{math.ceil(max(i["duration"] for i in items))}']
        for i,x in enumerate(items):
            if i: out.append('#EXT-X-DISCONTINUITY')
            out.extend([f'#EXT-X-MAP:URI="/nvr/vod/{token}/{x["id"]}/init.mp4"',f'#EXT-X-PROGRAM-DATE-TIME:{iso(x["start"])}',f'#EXTINF:{x["duration"]:.6f},',f'/nvr/vod/{token}/{x["id"]}/media.m4s'])
        return ('\n'.join(out+['#EXT-X-ENDLIST',''])).encode()
    @staticmethod
    def split_mp4(f):
        f.seek(0,2); end=f.tell(); f.seek(0); pos=0; found=False
        while pos+8<=end:
            f.seek(pos); size,typ=struct.unpack('>I4s',f.read(8)); header=8
            if size==1: size=struct.unpack('>Q',f.read(8))[0]; header=16
            if size==0: size=end-pos
            if size<header or pos+size>end: break
            if typ==b'moov': found=True
            if typ==b'moof' and found and pos>0: return pos,end
            pos+=size
        raise Problem('Không tạo được fMP4 HLS hợp lệ.',422)
    def vod_file(self,token,key,part):
        with self.lock: s=self.sessions.get(token)
        if not s or s['expires']<time.time() or not any(i['id']==key for i in s['items']): raise Problem('Phiên playback không hợp lệ.',404)
        r=self.find(key)
        f=self.remux_record(r,'hls')
        try: init,end=self.split_mp4(f)
        except Exception: f.close(); raise
        return f, (0,init) if part=='init.mp4' else (init,end-init)
    def remux_record(self,r,kind):
        # Cache namespace prevents v2.5 video-only entries from being reused.
        if kind not in ('hls','compatible'): raise Problem('Định dạng không hợp lệ.')
        dur,codec,audio=self.probe(r); dest=self.cache/(r['id']+'-v26-'+kind+'.mp4')
        with self.remux_lock:
            if not dest.exists():
                if r['size']>48*MIB: raise Problem('Segment lớn hơn 48 MiB; tải file gốc.',413)
                files=sorted(self.cache.glob('*.mp4'),key=lambda p:p.stat().st_mtime)
                total=sum(p.stat().st_size for p in files)
                for p in files:
                    if total+48*MIB<=96*MIB: break
                    total-=p.stat().st_size; p.unlink(missing_ok=True)
                tmp=dest.with_suffix('.tmp')
                try:
                    with self.open_record(r) as f:
                        flags=['-movflags','+frag_keyframe+empty_moov+default_base_moof+skip_trailer','-frag_duration','1000000'] if kind=='hls' else ['-movflags','+faststart']
                        cmd=['ffmpeg','-nostdin','-v','error','-y','-i',f'/proc/self/fd/{f.fileno()}','-map','0:v:0','-c:v','copy',*audio_args(audio),'-sn','-dn','-tag:v','hvc1' if codec=='hevc' else 'avc1','-threads','1',*flags,'-fs',str(48*MIB),'-f','mp4',str(tmp)]
                        subprocess.run(cmd,pass_fds=(f.fileno(),),stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True,timeout=35)
                    if tmp.stat().st_size>=47*MIB: raise Problem('Segment remux quá lớn.',413)
                    if kind=='hls':
                        with tmp.open('rb') as f: self.split_mp4(f)
                    os.replace(tmp,dest)
                except Problem: raise
                except Exception as e:
                    print('Playback remux failed:',type(e).__name__,flush=True)
                    raise Problem('Không remux được video/audio; thử file gốc.',422)
                finally: tmp.unlink(missing_ok=True)
            os.utime(dest,None); return dest.open('rb')
    def delete_plan(self,data):
        scope=data.get('camera','all'); quality=data.get('quality','all'); method=data.get('method')
        if scope not in ['all']+self.cams or quality not in ('all','sd','hd'): raise Problem('Camera/stream không hợp lệ.')
        rows=[r for r in self.scan(True) if not r['protected'] and (scope=='all' or r['path'] in (scope,scope+'hd')) and (quality=='all' or r['path'].endswith('hd')==(quality=='hd'))]
        if method=='range':
            start,end=epoch(data.get('start')),epoch(data.get('end'))
            if end<=start: raise Problem('Khoảng xóa không hợp lệ.')
            # Only wholly contained segments, approximate end conservatively with mtime.
            rows=[r for r in rows if r['start']>=start and max(r['start']+r['duration'],r['mtime'])<=end]
        elif method=='oldest':
            target=number(data.get('gib'),0.001,100000,'Dung lượng xóa')*GIB; picked=[]; total=0
            for r in rows:
                if total>=target: break
                picked.append(r); total+=r['allocated']
            rows=picked
        else: raise Problem('Chọn phương thức xóa.')
        token=secrets.token_urlsafe(18)
        with self.lock:
            self.plans={k:v for k,v in self.plans.items() if v['expires']>time.time()}
            while len(self.plans)>=20: self.plans.pop(next(iter(self.plans)))
            self.plans[token]={'expires':time.time()+120,'ids':{r['id'] for r in rows}}
        return {'token':token,'count':len(rows),'bytes':sum(r['allocated'] for r in rows),'first':rows[0]['start'] if rows else None,'last':rows[-1]['start'] if rows else None,'expiresIn':120}
    def remove(self,rows):
        count=0; freed=0
        for r in rows:
            if r['protected']: continue
            try:
                with self.open_record(r):
                    p=self.root/r['path']/r['file']; s=p.lstat()
                    if time.time()-s.st_mtime<180 or (s.st_ino,s.st_mtime_ns)!=(r['inode'],r['mtime_ns']): continue
                    p.unlink(); count+=1; freed+=r['allocated']
            except (OSError,Problem): continue
        self.scan_at=0
        return {'count':count,'bytes':freed}
    def delete_commit(self,data):
        if data.get('confirm')!='DELETE': raise Problem('Cần xác nhận DELETE.')
        with self.cleanup_lock():
            with self.lock: plan=self.plans.pop(str(data.get('token')),None)
            if not plan or plan['expires']<time.time(): raise Problem('Bản xem trước hết hạn. Tạo lại.',409)
            result=self.remove([r for r in self.scan(True) if r['id'] in plan['ids']]); print(f'Manual deletion: {result}',flush=True); return result
    def quotas(self,data):
        self.guard(); total=number(data.get('totalGiB'),0.05,self.hard,'Giới hạn tổng GiB'); q=data.get('cameraGiB')
        if not isinstance(q,dict) or set(q)!=set(self.cams): raise Problem('Thiếu quota camera.')
        cam={c:number(q[c],0,self.hard,c) for c in self.cams}
        if any(v>total for v in cam.values()): raise Problem('Quota camera không được vượt giới hạn tổng.')
        if data.get('confirm')!='APPLY': raise Problem('Cần xác nhận APPLY.')
        with self.lock:
            self.settings.update(totalGiB=total,cameraGiB=cam); atomic_json(self.settings_file,self.settings)
        return {'ok':True}
    def quota_cycle(self):
        with self.lock: settings=json.loads(json.dumps(self.settings))
        rows=self.scan(True); total=sum(r['allocated'] for r in rows)
        if total<=settings['totalGiB']*GIB and all(not q or sum(r['allocated'] for r in rows if r['path'] in (c,c+'hd'))<=q*GIB for c,q in settings['cameraGiB'].items()): self.last_quota='OK — trong giới hạn'; return
        with self.cleanup_lock():
            rows=self.scan(True); chosen={}; total=sum(r['allocated'] for r in rows)
            for c,q in settings['cameraGiB'].items():
                if not q: continue
                used=sum(r['allocated'] for r in rows if r['path'] in (c,c+'hd'))
                for r in rows:
                    if used<=q*GIB: break
                    if not r['protected'] and r['path'] in (c,c+'hd'): chosen[r['id']]=r; used-=r['allocated']; total-=r['allocated']
            for r in rows:
                if total<=settings['totalGiB']*GIB: break
                if not r['protected'] and r['id'] not in chosen: chosen[r['id']]=r; total-=r['allocated']
            result=self.remove(chosen.values()); remaining=self.scan(True); over=sum(r['allocated'] for r in remaining)>settings['totalGiB']*GIB or any(q and sum(r['allocated'] for r in remaining if r['path'] in (c,c+'hd'))>q*GIB for c,q in settings['cameraGiB'].items())
            self.last_quota=('CẢNH BÁO: vẫn vượt quota (file được bảo vệ). ' if over else 'OK. ')+f'Đã xóa {result["count"]} file.'
            if result['count']: print('Quota cleanup:',result,flush=True)
    def apply_mode(self,c,mode):
        actual={p['name']:p for p in (mtx('/config/paths/list?itemsPerPage=100').get('items') or [])}; pair=MODES[mode]; targets=[(p,v) for p,v in zip((c,c+'hd'),pair) if p in self.paths]; previous={}
        if pair[1] and not self.has_hd(c): raise Problem('Camera chưa có Main-stream.',409)
        for p,v in targets:
            if p not in actual: raise Problem('Thiếu path '+p,409)
            previous[p]={'record':bool(actual[p]['record']),'sourceOnDemand':bool(actual[p]['sourceOnDemand'])}
        if all(previous[p]=={'record':v,'sourceOnDemand':not v} for p,v in targets): return
        if any(pair):
            self.guard()
            if disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB: raise Problem('Không đủ dung lượng an toàn để bật ghi hình.',409)
        changed=[]
        try:
            for p,v in sorted(targets,key=lambda x:not x[1]):
                patch={'record':v,'sourceOnDemand':not v}
                if previous[p]!=patch:
                    changed.append(p); mtx('/config/paths/patch/'+p,patch)
        except Problem:
            for p in reversed(changed):
                try: mtx('/config/paths/patch/'+p,previous[p])
                except Problem: pass
            raise Problem('Apply thất bại; đã thử rollback. Kiểm tra trạng thái thực tế.',503)
    def mode(self,data):
        c=data.get('camera'); mode=data.get('mode')
        if c not in self.cams or mode not in ALL_MODES|{'YAML'} or data.get('confirm')!='APPLY': raise Problem('Mode hoặc xác nhận không hợp lệ.')
        if self.registry.get(c,{}).get('archived'): raise Problem('Camera đã lưu trữ; khôi phục trước khi đổi mode.',409)
        if c in self.registry and mode=='YAML': raise Problem('Camera thêm qua Web phải chọn mode cụ thể.')
        if mode in HD_MODES and data.get('acceptHD') is not True: raise Problem('Cần xác nhận băng thông và dung lượng HD.')
        with self.mode_lock:
            if self.registry.get(c,{}).get('archived'): raise Problem('Camera đã lưu trữ.',409)
            if mode in EVENT_MODES and not self.events.mapped(c): raise Problem('Cấu hình mapping ISAPI cho camera trước.',409)
            if mode in HD_MODES and not self.has_hd(c): raise Problem('Camera chưa có Main-stream.',409)
            if mode!='YAML': self.apply_mode(c,self.events.desired(c,mode))
            with self.lock:
                if mode=='YAML': self.settings['modes'].pop(c,None)
                else: self.settings['modes'][c]=mode
                atomic_json(self.settings_file,self.settings)
            self.last_mode=f'{c}: {mode}'; print('Recording mode:',c,mode,flush=True)
        return {'ok':True}
    AUDIO_PATH='mini_nvr_audio'
    def _audio_close(self):
        r=self.audio_relay
        if r:
            p=r['process']
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=3)
                except subprocess.TimeoutExpired: p.kill(); p.wait(timeout=3)
            self.audio_relay=None
        # Dedicated reserved path, not any camera recording path.
        try:
            actual={p['name']:p for p in (mtx('/config/paths/list?itemsPerPage=100').get('items') or [])}
            if self.AUDIO_PATH in actual:
                a=actual[self.AUDIO_PATH]
                if a.get('source')=='publisher' and a.get('record') is False: mtx('/config/paths/delete/'+self.AUDIO_PATH)
        except Problem: pass
    def live_audio_codec(self,path):
        try:
            probe=subprocess.run(['ffprobe','-v','error','-rtsp_transport','tcp','-show_entries','stream=codec_type,codec_name','-of','json','rtsp://127.0.0.1:8554/'+path],capture_output=True,timeout=25,check=True)
            tracks=json.loads(probe.stdout).get('streams',[])
            return next((t.get('codec_name') for t in tracks if t.get('codec_type')=='audio'),None)
        except Exception: raise Problem('Không đọc được RTSP '+path+' trong 25 giây.',422)
    def audio_start(self,data):
        c=data.get('camera'); quality=data.get('quality')
        if not isinstance(c,str) or c not in self.cams or quality not in ('sd','hd') or self.registry.get(c,{}).get('archived') or (quality=='hd' and not self.has_hd(c)): raise Problem('Stream không khả dụng.',409)
        path=c+('hd' if quality=='hd' else '')
        with self.audio_lock:
            audio=self.live_audio_codec(path)
            if not audio: raise Problem(path+' không có audio track. Bật Video & Audio tại nguồn.',422)
            if audio=='aac': return {'ok':True,'native':True,'codec':audio,'path':path}
            if self.audio_relay and self.audio_relay['until']>time.monotonic() and self.audio_relay['process'].poll() is None: raise Problem('Một phiên AAC đang hoạt động. Dừng phiên đó hoặc chờ hết hạn.',409)
            self._audio_close()
            actual={p['name'] for p in (mtx('/config/paths/list?itemsPerPage=100').get('items') or [])}
            if self.AUDIO_PATH in actual: raise Problem('Path AAC đã tồn tại; kiểm tra cấu hình MediaMTX.',409)
            mtx('/config/paths/add/'+self.AUDIO_PATH,{'source':'publisher','sourceOnDemand':False,'record':False,'overridePublisher':False})
            token=secrets.token_urlsafe(24)
            cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-rtsp_transport','tcp','-timeout','15000000','-i','rtsp://127.0.0.1:8554/'+path,'-map','0:v:0','-map','0:a:0','-c:v','copy','-c:a','aac','-b:a','64k','-ar','48000','-ac','1','-threads','1','-f','rtsp','-rtsp_transport','tcp','rtsp://127.0.0.1:8554/'+self.AUDIO_PATH]
            try:
                p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                # Drain stderr continuously; only retain bounded local RTSP diagnostics.
                errors=collections.deque(maxlen=12)
                def drain():
                    if p.stderr is not None:
                        for line in iter(p.stderr.readline,b''):
                            msg=re.sub(r'(?i)rtsps?://[^\s]+', '[RTSP URL]',line.decode('utf-8','replace')).strip()[:500]
                            errors.append(msg)
                            print('AAC relay:',msg,flush=True)
                log_thread=threading.Thread(target=drain,daemon=True); log_thread.start()
                self.audio_relay={'process':p,'token':token,'until':time.monotonic()+60,'path':path}
                # Wait for actual publish, not just ffmpeg spawn.
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    if p.poll() is not None: break
                    try:
                        if path_online(mtx('/paths/get/'+self.AUDIO_PATH)):
                            self.audio_relay['until']=time.monotonic()+60
                            return {'ok':True,'token':token,'path':self.AUDIO_PATH,'leaseSeconds':60,'codec':audio,'native':False}
                    except Problem: pass
                    time.sleep(.5)
                if p.poll() is not None: log_thread.join(timeout=.5)
                reason=' | '.join(list(errors))[-500:] or 'Publisher chưa online trong 30 giây.'
                raise Problem('AAC relay '+path+': '+reason,422)
            except Exception:
                self._audio_close(); raise
    def audio_action(self,data,stop=False):
        token=data.get('token')
        with self.audio_lock:
            r=self.audio_relay
            if not r or not isinstance(token,str) or not hmac.compare_digest(token,r['token']): raise Problem('Phiên AAC đã hết hạn.',409)
            if stop:
                self._audio_close(); return {'ok':True}
            if r['process'].poll() is not None or r['until']<=time.monotonic():
                self._audio_close(); raise Problem('AAC relay đã dừng.',409)
            r['until']=time.monotonic()+60
            return {'ok':True}
    def audio_worker(self):
        # Clear an orphaned reserved publisher after backend restart.
        with self.audio_lock:
            if not self.audio_relay: self._audio_close()
        while True:
            time.sleep(5)
            with self.audio_lock:
                r=self.audio_relay
                if r and (r['until']<=time.monotonic() or r['process'].poll() is not None): self._audio_close()
    def event_worker(self):
        previous={}; checked=0.
        while True:
            try:
                self.events.expire()
                with self.mode_lock:
                    modes={c:self.events.desired(c,m) for c,m in self.settings['modes'].items() if m in EVENT_MODES and not self.registry.get(c,{}).get('archived')}
                    now=time.monotonic()
                    if modes!=previous or (modes and now-checked>=10):
                        errors=[]
                        for c,m in modes.items():
                            try:
                                if m!='OFF' and (not self.storage_ok() or disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB): m='OFF'
                                self.apply_mode(c,m)
                            except Exception as e: errors.append(c+': '+(str(e) if isinstance(e,Problem) else type(e).__name__))
                        previous=modes; checked=now
                        if errors: self.last_mode='Event reconcile: '+', '.join(errors); checked=now-8
            except Exception as e: self.last_mode='Event reconcile: '+(str(e) if isinstance(e,Problem) else type(e).__name__)
            time.sleep(1)
    def worker(self):
        while True:
            try: self.quota_cycle()
            except Exception as e: self.last_quota=str(e) if isinstance(e,Problem) else 'Cleanup error; xem journal.'
            try:
                with self.mode_lock:
                    self.reconcile_cameras()
                    with self.lock: modes=dict(self.settings['modes'])
                    for c,m in modes.items():
                        if c not in self.registry: self.apply_mode(c,self.events.desired(c,m))
                if modes: self.last_mode='OK — managed modes synchronized'
            except Exception as e: self.last_mode=str(e) if isinstance(e,Problem) else 'Mode reconcile error'
            time.sleep(30)

class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    server_version='MiniNVR/2.7.1'
    def log_message(self,fmt,*args): pass  # Never log URLs/credentials.
    @property
    def n(self): return self.server.nvr
    def send_data(self,data,ctype='application/json',status=200,headers=()):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        for k,v in headers: self.send_header(k,v)
        self.end_headers()
        if self.command!='HEAD': self.wfile.write(data)
    def serve_file(self,f,base,size,ctype,download=None):
        with f:
            if size<=0: raise Problem('File rỗng.',404)
            start=0; end=size-1; code=200; ran=self.headers.get('Range')
            if ran:
                m=re.fullmatch(r'bytes=(\d*)-(\d*)',ran.strip())
                try:
                    if not m or not (m[1] or m[2]): raise ValueError()
                    if m[1]: start=int(m[1]); end=min(end,int(m[2])) if m[2] else end
                    else: start=max(0,size-int(m[2]))
                    if start>=size or end<start: raise ValueError()
                except ValueError:
                    self.send_response(416); self.send_header('Content-Range',f'bytes */{size}'); self.send_header('Content-Length','0'); self.end_headers(); return
                code=206
            self.send_response(code); self.send_header('Content-Type',ctype); self.send_header('Accept-Ranges','bytes'); self.send_header('Content-Length',str(end-start+1)); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
            if code==206: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
            if download: self.send_header('Content-Disposition',f'attachment; filename="{download}"')
            self.end_headers()
            if self.command=='HEAD': return
            f.seek(base+start); left=end-start+1
            while left:
                buf=f.read(min(left,256*1024))
                if not buf: break
                self.wfile.write(buf); left-=len(buf)
    def request_body(self):
        if self.headers.get('X-NVR-Action')!='1' or self.headers.get('Content-Type','').split(';')[0]!='application/json': raise Problem('Thiếu CSRF header.',403)
        origin=self.headers.get('Origin')
        if origin and urlsplit(origin).netloc.lower()!=self.headers.get('Host','').lower(): raise Problem('Origin không hợp lệ.',403)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=512*1024: raise ValueError()
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict): raise ValueError()
            return data
        except (ValueError,TypeError): raise Problem('JSON không hợp lệ.')
    def admin_cookie(self):
        try:
            c=SimpleCookie(self.headers.get('Cookie','')); return c['nvr_admin'].value if 'nvr_admin' in c else None
        except CookieError: return None
    def cookie_header(self,token,clear=False):
        secure='; Secure' if self.headers.get('X-Forwarded-Proto')=='https' else ''
        return ('Set-Cookie',f'nvr_admin={token}; Path=/nvr/; HttpOnly; SameSite=Strict'+secure+('; Max-Age=0' if clear else ''))
    def run_route(self):
        u=urlsplit(self.path); p=u.path; q=parse_qs(u.query); val=lambda k,d=None:q.get(k,[d])[0]
        if self.command in ('GET','HEAD'):
            if p=='/nvr/status': return self.send_data(self.n.status())
            if p=='/nvr/events/history':
                path=val('path'); a=epoch(val('start')); b=epoch(val('end'))
                if path not in self.n.paths or not 0<b-a<=86401: raise Problem('Camera hoặc khoảng thời gian không hợp lệ.')
                return self.send_data(self.n.events.intervals(path.removesuffix('hd'),a,b))
            if p=='/nvr/calendar': return self.send_data(self.n.recording_calendar(val('path'),val('month')))
            if p=='/nvr/timeline': return self.send_data(self.n.timeline(val('path'),epoch(val('start')),epoch(val('end'))))
            if p=='/nvr/health': return self.send_data({'ok':True,'storageOK':self.n.storage_ok()})
            m=re.fullmatch(r'/nvr/file/([0-9a-f]{32})',p)
            if m:
                r=self.n.find(m[1]);
                if not r['playable']: raise Problem('File chưa hoàn thành.',409)
                if val('compatible')=='1':
                    f=self.n.remux_record(r,'compatible'); return self.serve_file(f,0,os.fstat(f.fileno()).st_size,'video/mp4',r['path']+'_'+r['file'].rsplit('.',1)[0]+'_compatible.mp4')
                return self.serve_file(self.n.open_record(r),0,r['size'],'video/mp4' if r['file'].endswith('.mp4') else 'video/mp2t',r['path']+'_'+r['file'] if val('download')=='1' else None)
            m=re.fullmatch(r'/nvr/vod/([A-Za-z0-9_-]{24})/index\.m3u8',p)
            if m: return self.send_data(self.n.manifest(m[1]),'application/vnd.apple.mpegurl')
            m=re.fullmatch(r'/nvr/vod/([A-Za-z0-9_-]{24})/([0-9a-f]{32})/(init\.mp4|media\.m4s)',p)
            if m:
                f,(base,size)=self.n.vod_file(*m.groups()); return self.serve_file(f,base,size,'video/mp4')
        elif self.command=='POST':
            data=self.request_body()
            if p=='/nvr/auth/login': return self.send_data({'ok':True},headers=[self.cookie_header(self.n.admin_login(data))])
            if p=='/nvr/auth/status': return self.send_data({'active':self.n.admin_session(self.admin_cookie())})
            if p=='/nvr/auth/logout':
                self.n.admin_logout(self.admin_cookie()); return self.send_data({'ok':True},headers=[self.cookie_header('',True)])
            if p=='/nvr/audio/start': return self.send_data(self.n.audio_start(data))
            if p=='/nvr/audio/keepalive': return self.send_data(self.n.audio_action(data))
            if p=='/nvr/audio/stop': return self.send_data(self.n.audio_action(data,True))
            if p=='/nvr/playlist': return self.send_data(self.n.playlist(data.get('path'),epoch(data.get('start')),data.get('minutes')))
            if p=='/nvr/delete/preview': return self.send_data(self.n.delete_plan(data))
            if p in ('/nvr/events/config','/nvr/events/details','/nvr/delete/commit','/nvr/quotas','/nvr/mode','/nvr/cameras/add','/nvr/cameras/bulk','/nvr/config/display','/nvr/cameras/edit','/nvr/cameras/archive','/nvr/cameras/delete','/nvr/cameras/test','/nvr/config/export','/nvr/config/import','/nvr/config/password'):
                if not self.n.admin_session(self.admin_cookie(),True): self.n.check_admin(data)
            if p=='/nvr/delete/commit': return self.send_data(self.n.delete_commit(data))
            if p=='/nvr/quotas': return self.send_data(self.n.quotas(data))
            if p=='/nvr/events/details': return self.send_data(self.n.events.details(data))
            if p=='/nvr/events/config':
                with self.n.mode_lock: return self.send_data(self.n.events.save(data))
            if p=='/nvr/mode': return self.send_data(self.n.mode(data))
            if p=='/nvr/cameras/add': return self.send_data(self.n.add_camera(data))
            if p=='/nvr/cameras/bulk': return self.send_data(self.n.bulk_camera(data))
            if p=='/nvr/config/display': return self.send_data(self.n.set_display(data))
            if p=='/nvr/cameras/edit': return self.send_data(self.n.edit_camera(data))
            if p=='/nvr/cameras/archive': return self.send_data(self.n.archive_camera(data))
            if p=='/nvr/cameras/delete': return self.send_data(self.n.delete_camera(data))
            if p=='/nvr/cameras/test': return self.send_data(self.n.test_camera(data))
            if p=='/nvr/config/export': return self.send_data(self.n.export_config(data))
            if p=='/nvr/config/import': return self.send_data(self.n.import_config(data))
            if p=='/nvr/config/password': return self.send_data(self.n.change_password(data))
        raise Problem('Endpoint không tồn tại.',404)
    def dispatch(self):
        try: self.run_route()
        except (BrokenPipeError,ConnectionResetError,TimeoutError): pass
        except Problem as e:
            self.close_connection=True
            self.send_data({'error':str(e)},status=e.code)
        except Exception as e:
            print('Request failed:',type(e).__name__,flush=True); self.send_data({'error':'Lỗi backend; xem journal.'},status=500)
    do_GET=do_HEAD=do_POST=dispatch

class Server(ThreadingHTTPServer):
    daemon_threads=True; request_queue_size=32
    def __init__(self,*a,**kw): self.slots=threading.BoundedSemaphore(12); super().__init__(*a,**kw)
    def process_request(self,request,client_address):
        if not self.slots.acquire(False):
            try: request.sendall(b'HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nContent-Length: 0\r\n\r\n')
            finally: self.shutdown_request(request)
            return
        super().process_request(request,client_address)
    def process_request_thread(self,*a):
        try: super().process_request_thread(*a)
        finally: self.slots.release()
    def get_request(self):
        s,a=super().get_request(); s.settimeout(40); return s,a

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--config',default=str(Path(__file__).resolve().parent.parent/'config/mini-nvr.json')); parser.add_argument('--no-worker',action='store_true'); args=parser.parse_args()
    cfg=json.loads(Path(args.config).read_text()); cfg['_configFile']=args.config; app=NVR(cfg); server=Server(('127.0.0.1',int(cfg.get('port',8091))),Handler); server.nvr=app
    if not args.no_worker:
        threading.Thread(target=app.worker,daemon=True).start()
        threading.Thread(target=app.audio_worker,daemon=True).start()
        threading.Thread(target=app.events.listener,daemon=True).start()
        threading.Thread(target=app.event_worker,daemon=True).start()
    print('Mini NVR listening on loopback',flush=True); server.serve_forever()
