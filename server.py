#!/usr/bin/env python3
"""Mini NVR: loopback-only, no Docker socket, no RTSP credentials exposed."""
import calendar, base64, argparse, collections, contextlib, datetime as dt, fcntl, hashlib, hmac, json, math, os, re, secrets, shutil, socket, sqlite3, stat, struct, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie, CookieError
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode, quote
from urllib.request import Request, urlopen

from nvr_features.archive_catalog import recording_key
from nvr_features.recording_demand import RecordingDemand
from nvr_features.archive_manager import ArchiveBusy, DRIVE_INGRESS_ERROR
from nvr_features.config_transfer import export_settings, prepare_settings
from nvr_features.local_archive import native_deletion_disabled, recording_age, removal_policy

GIB=1024**3; MIB=1024**2
TZ=dt.timezone(dt.timedelta(hours=7))
RUNTIME=os.environ.get('MINI_NVR_RUNTIME','standalone')
ADMIN_IDLE_OPTIONS=(0,30,60,90)
ADMIN_IDLE_DEFAULT=60
ADMIN_SESSION_SECONDS=8*60*60
if RUNTIME not in {'standalone','docker','homeassistant'}:
    raise RuntimeError('Unknown MINI_NVR_RUNTIME')
if RUNTIME!='standalone':
    from zoneinfo import ZoneInfo
    from platform_runtime import log_sample, storage_safe, unlink_record
    TZ=ZoneInfo(os.environ.get('TZ','Etc/UTC'))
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

def mtx(endpoint, payload=None, *, timeout=5):
    try:
        req=Request(MTX+endpoint, data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='DELETE' if '/paths/delete/' in endpoint else ('GET' if payload is None else ('POST' if '/paths/add/' in endpoint else 'PATCH')))
        with urlopen(req,timeout=timeout) as res:
            raw=res.read(); return json.loads(raw) if raw else {}
    except Exception: raise Problem('MediaMTX Control API không phản hồi hoặc từ chối yêu cầu.',503)

def disk(p):
    d=shutil.disk_usage(p); return {'total':d.total,'used':d.used,'free':d.free}

def cpu_temperature(thermal_root=Path('/sys/class/thermal'),hwmon_root=Path('/sys/class/hwmon')):
    """Linux sysfs millidegree Celsius; only identified CPU/SoC sensors.
    Missing/invalid sensors are unavailable, not 0 C. No subprocess or writes.
    """
    readings=[]
    def read(p):
        try: return p.read_text().strip()
        except (OSError,UnicodeError): return ''
    def add(p,label,kind):
        try: value=float(read(p))/1000
        except ValueError: return
        if math.isfinite(value) and -20<=value<=150:
            readings.append({'celsius':round(value,1),'sensor':label[:100],'kind':kind})
    for zone in sorted(thermal_root.glob('thermal_zone*')):
        label=read(zone/'type'); name=label.lower()
        if re.search(r'cpu|coretemp|x86_pkg_temp|k10temp|zenpower',name):
            add(zone/'temp',label,'cpu')
        elif re.search(r'(^|[-_])soc($|[-_])',name):
            add(zone/'temp',label,'soc')
    for hw in sorted(hwmon_root.glob('hwmon*')):
        name=read(hw/'name').lower()
        for inp in sorted(hw.glob('temp[0-9]*_input')):
            label=read(inp.with_name(inp.name.replace('_input','_label')))
            if name in ('coretemp','k10temp','zenpower','cpu_thermal','cpu-thermal') or re.search(r'cpu|^package id|^core [0-9]+$',label.lower()):
                add(inp,name+(' / '+label if label else ''),'cpu')
    cpu=[r for r in readings if r['kind']=='cpu']
    selected=cpu or readings
    return max(selected,key=lambda r:r['celsius']) if selected else None

def atomic_json(path,value):
    tmp=path.with_suffix('.tmp'); fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f: json.dump(value,f,indent=2); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)

# Web maintenance is deliberately separate from recording/event policy. Only two
# fixed targets; systemd owns the transient job so backend self-restart cannot kill it.
SERVICE_TARGETS={'backend':'mini-nvr.service','mediamtx':'mediamtx'}
SERVICE_JOB_MAX=240
SERVICE_JOB_COOLDOWN=15
SERVICE_MAINT_LOCK='/run/mini-nvr-maintenance.lock'
_service_job_lock=threading.Lock()

def service_job_path(cfg):
    return Path(cfg['state'])/'web-service-job.json'

def service_job(cfg):
    path=service_job_path(cfg)
    try: j=json.loads(path.read_text())
    except FileNotFoundError: return {'state':'idle'}
    # Whitelist output; never return commands, paths or credentials.
    j={k:j[k] for k in ('id','target','state','created','updated','message') if k in j}
    if j.get('state') in ('queued','running') and time.time()-j.get('created',0)>SERVICE_JOB_MAX:
        j.update(state='unknown',message='Hết thời gian theo dõi; kiểm tra trạng thái và log dịch vụ trước khi thử lại.')
    return j

def service_cooldown(job):
    return max(0, math.ceil(job.get('updated', 0) + SERVICE_JOB_COOLDOWN - time.time()))


def service_cmd(args,timeout=8):
    # Do not use a shell or expose command output to the browser.
    return subprocess.run(args,capture_output=True,text=True,timeout=timeout,check=True).stdout.strip()

def queue_service_restart(cfg,data):
    target=data.get('target')
    if not isinstance(target,str) or target not in SERVICE_TARGETS or data.get('confirm')!='RESTART '+target.upper():
        raise Problem('Chỉ hỗ trợ restart backend hoặc mediamtx; cần xác nhận chính xác.')
    with _service_job_lock:
        old=service_job(cfg)
        if old.get('state') in ('queued','running') or service_cooldown(old):
            raise Problem('Đang có tác vụ bảo trì hoặc đang trong thời gian chờ; kiểm tra trạng thái trước.',409)
        # A timed-out job must not be silently superseded while it could still run.
        if old.get('state')=='unknown':
            raise Problem('Kết quả tác vụ cũ chưa rõ; kiểm tra qua SSH và xử lý log trạng thái trước.',409)
        now=time.time(); ident=secrets.token_hex(12)
        j={'id':ident,'target':target,'state':'queued','created':now,'updated':now,'message':'Đã tiếp nhận yêu cầu bảo trì.'}
        atomic_json(service_job_path(cfg),j)
        unit='mini-nvr-web-maintenance-'+ident
        try:
            if RUNTIME!='standalone':
                service_cmd(APP_SUPERVISOR_CTL + ['start', 'maintenance'])
                return j
            service_cmd(['/usr/bin/systemd-run','--unit='+unit,'--collect','--on-active=2s','--timer-property=AccuracySec=1s','--property=Type=oneshot','--property=TimeoutStartSec=150s','--property=UMask=0077','/usr/bin/python3',str(Path(__file__).resolve()),'--config',str(Path(cfg['_configFile']).resolve()),'--service-action',ident],8)
        except Exception as e:
            # Scheduling could have succeeded even if the response was lost. Leave
            # queued, not failed/retryable; helper or timeout will resolve it.
            print('Web maintenance scheduling uncertain:',target,ident,type(e).__name__,flush=True)
            raise Problem('Chưa xác nhận được systemd đã nhận yêu cầu; xem trạng thái tác vụ, không gửi lại ngay.',503)
        print('Web maintenance queued:',target,ident,flush=True)
        return j

APP_SUPERVISOR_CTL = ['/usr/bin/supervisorctl', '-c', '/opt/mini-nvr/supervisord.conf']


def app_service_pid(target):
    try:
        pid = service_cmd(APP_SUPERVISOR_CTL + ['pid', target])
    except subprocess.CalledProcessError as error:
        # Supervisor's pid command returns LSBInitExitStatuses.NOT_RUNNING
        # and prints 0 for a known program with no process.
        if error.returncode == 7 and (error.stdout or '').strip() == '0':
            return 0
        raise
    if not pid.isdigit():
        raise OSError('Invalid service PID')
    return int(pid)


def maintenance_worker_idle(job):
    if RUNTIME != 'standalone':
        return app_service_pid('maintenance') == 0
    ident = job.get('id')
    if not isinstance(ident, str) or not re.fullmatch(r'[a-f0-9]{24}', ident):
        return False
    names = ['mini-nvr-web-maintenance-' + ident + suffix for suffix in ('.timer', '.service')]
    # Collected transient units may no longer exist. Listing loaded units
    # distinguishes that case from a failed D-Bus/systemctl request.
    units = service_cmd(['/usr/bin/systemctl', 'list-units', '--all', '--plain',
                         '--no-legend', '--no-pager', *names])
    for line in units.splitlines():
        fields = line.split()
        if len(fields) < 4 or fields[0] not in names or fields[2] not in ('inactive', 'failed'):
            return False
    return True


def acknowledge_app_maintenance(cfg, data, *, automatic=False):
    if data.get('confirm') != 'ACKNOWLEDGE MAINTENANCE':
        raise Problem('Cần xác nhận kiểm tra lại tác vụ bảo trì.')
    with _service_job_lock, open(SERVICE_MAINT_LOCK, 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem('Đang có tác vụ bảo trì.', 409) from None
        job = service_job(cfg)
        target = job.get('target')
        if job.get('state') != 'unknown' or not job.get('id') or job['id'] != data.get('id') or target not in SERVICE_TARGETS:
            raise Problem('Tác vụ bảo trì đã thay đổi; tải lại trạng thái.', 409)
        try:
            if not maintenance_worker_idle(job):
                raise Problem('Đang có tác vụ bảo trì.', 409)
            if RUNTIME == 'standalone':
                if not service_unit_identity(cfg) or service_cmd(['/usr/bin/systemctl','is-active','mini-nvr.service']) != 'active':
                    raise Problem('Dịch vụ chưa sẵn sàng. Kiểm tra Storage Guard và log dịch vụ.', 409)
                # The sandboxed backend cannot reliably read /proc/PID/root.
                # Like reconnect_stream, closing a job never changes a bind.
                # The independent root Storage Guard verifies the live bind.
                inspected = service_inspect_mtx(cfg, verify_bound=False)
                writable = not (os.statvfs(cfg['recordings']).f_flag & os.ST_RDONLY)
                if inspected['State']['Running']:
                    ready = writable and service_health(cfg, 'mediamtx')
                else:
                    ready = (not automatic and target == 'mediamtx' and writable
                             and inspected['State'].get('Status') in ('exited', 'created')
                             and inspected['State'].get('Pid') == 0 and service_health(cfg, 'backend'))
            else:
                target_pid = app_service_pid(target)
                if automatic:
                    ready = bool(target_pid and app_service_pid('mediamtx') and service_health(cfg, 'mediamtx'))
                elif target_pid:
                    ready = service_health(cfg, target)
                else:
                    # An operator can close the old job before starting a stopped
                    # MediaMTX if the backend and recording mount are safe.
                    ready = target == 'mediamtx' and storage_safe(cfg) and service_health(cfg, 'backend')
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            raise Problem('Chưa đọc được trạng thái dịch vụ.', 503) from None
        if not ready:
            raise Problem('Dịch vụ chưa sẵn sàng. Kiểm tra Storage Guard và log dịch vụ.', 409)
        job.update(state='acknowledged', updated=time.time(),
                   message='Đã kiểm tra dịch vụ hiện tại và đóng tác vụ chưa xác định.')
        atomic_json(service_job_path(cfg), job)
        return job


def recover_maintenance_after_boot(cfg):
    """Close a verified stale job after host reboot, without restarting anything."""
    try:
        job = service_job(cfg)
        if job.get('state') != 'unknown':
            return
        boot = next(int(line.split()[1]) for line in Path('/proc/stat').read_text().splitlines()
                    if line.startswith('btime '))
        if not (0 < job.get('created', 0) < boot and 0 < job.get('updated', 0) < boot):
            return
        acknowledge_app_maintenance(cfg, {'id': job['id'], 'confirm': 'ACKNOWLEDGE MAINTENANCE'},
                                    automatic=True)
        print('Closed stale maintenance job after host reboot.', flush=True)
    except (Problem, OSError, ValueError, TypeError, KeyError, StopIteration, subprocess.SubprocessError):
        # Startup may still be reconciling paths. The next worker cycle retries.
        pass


def service_inspect_mtx(cfg,verify_bound=True):
    base=Path(cfg['state']).parent; root=Path(cfg['recordings']); mount=Path(cfg['mount'])
    # Validate the original project/storage, not merely a container name. Fail
    # closed if the SD card or bind has vanished. No repair or data deletion.
    if not (root.is_dir() and root.resolve()==root and (mount==Path('/') or mount.is_mount()) and (root==mount or mount in root.parents) and root.stat().st_dev==mount.stat().st_dev):
        raise Problem('Storage mount không an toàn; từ chối restart MediaMTX.',409)
    d=json.loads(service_cmd(['/usr/bin/docker','inspect','--type','container','mediamtx']))[0]
    m={x['Destination']:x['Source'] for x in d['Mounts']}
    if m.get('/recordings')!=str(root) or m.get('/mediamtx.yml')!=str(base/'mediamtx.yml'):
        raise Problem('MediaMTX không thuộc project hoặc bind mount không khớp.',409)
    if verify_bound and d['State']['Running']:
        bound=Path('/proc')/str(d['State']['Pid'])/'root/recordings'
        a,b=root.stat(),bound.stat()
        if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino): raise Problem('MediaMTX đang dùng bind cũ; từ chối restart.',409)
    return d

def service_unit_identity(cfg):
    # Verify the installed unit points to this exact backend/config.
    unit=service_cmd(['/usr/bin/systemctl','show','mini-nvr.service','-p','ExecStart','--value'])
    if str(Path(__file__).resolve()) not in unit or str(Path(cfg['_configFile']).resolve()) not in unit:
        raise Problem('Backend service không thuộc project này.',409)
    return service_cmd(['/usr/bin/systemctl','show','mini-nvr.service','-p','InvocationID','--value'])

def service_health(cfg,target):
    try:
        with urlopen(f"http://127.0.0.1:{int(cfg.get('port',8091))}/nvr/health",timeout=3) as r: h=json.load(r)
        if not h.get('ok'): return False
        if target=='mediamtx':
            if not h.get('storageOK'): return False
            # Require all configured active camera paths to be reconciled after
            # MediaMTX loses its in-memory API configuration on restart.
            registry=json.loads((Path(cfg['state'])/'cameras.json').read_text())
            expected={p for c,e in registry.items() if not e.get('archived') for p in ([c,c+'hd'] if e.get('hd') else [c])}
            if not cfg.get('fresh'): expected.update(PATHS)
            actual={x['name'] for x in mtx('/config/paths/list?itemsPerPage=100').get('items',[])}
            return expected<=actual
        return True
    except Exception: return False

def execute_service_job(cfg,ident):
    if not re.fullmatch(r'[a-f0-9]{24}',ident): return 2
    # Serialize with installer, rollback and other host maintenance. Independent
    # transient unit survives backend stop and uses no new privileged web socket.
    with open(SERVICE_MAINT_LOCK,'a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            j=service_job(cfg)
            if j.get('id')==ident and j.get('state')=='queued':
                j.update(state='failed',updated=time.time(),message='Đang có bảo trì khác; không restart.'); atomic_json(service_job_path(cfg),j)
            return 1
        j=service_job(cfg)
        if j.get('id')!=ident or j.get('state')!='queued' or j.get('target') not in SERVICE_TARGETS: return 2
        target=j['target']; j.update(state='running',updated=time.time(),message='Đang restart và kiểm tra phục hồi.'); atomic_json(service_job_path(cfg),j)
        stage = 'read service state'
        try:
            if RUNTIME!='standalone':
                if target=='mediamtx' and not storage_safe(cfg): raise Problem('Storage Guard: unsafe mount',409)
                old = app_service_pid(target)
                command = 'restart' if old else 'start'
                stage = command + ' through supervisord'
                service_cmd(APP_SUPERVISOR_CTL + [command, target], 45)
            elif target=='backend':
                old=service_unit_identity(cfg)
                stage = 'restart through systemd'
                service_cmd(['/usr/bin/systemctl','restart','mini-nvr.service'],45)
            else:
                d=service_inspect_mtx(cfg); old=d['State']['StartedAt']; container=d['Id']
                if not re.fullmatch(r'[a-f0-9]{64}',container): raise Problem('Container ID không hợp lệ.',409)
                stage = 'restart through Docker'
                service_cmd(['/usr/bin/docker','restart','--time','10',container],45)
            deadline=time.monotonic()+75
            while time.monotonic()<deadline:
                try:
                    if RUNTIME!='standalone':
                        new = app_service_pid(target)
                        changed = new > 0 and new != old
                    elif target=='backend':
                        new=service_unit_identity(cfg)
                        changed=bool(new and new!=old and service_cmd(['/usr/bin/systemctl','is-active','mini-nvr.service'])=='active')
                    else:
                        d=service_inspect_mtx(cfg); changed=d['Id']==container and d['State']['Running'] and d['State']['StartedAt']!=old
                    if changed and service_health(cfg,target):
                        j.update(state='succeeded',message='Restart thành công; dịch vụ và API đã phục hồi. Kiểm tra camera/recording riêng.'); break
                except Exception: pass
                time.sleep(2)
            else: j.update(state='unknown',message='Chưa xác nhận dịch vụ/API phục hồi trong thời gian kiểm tra; xem log bảo trì và trạng thái dịch vụ.')
        except Problem as e: j.update(state='failed',message=str(e))
        except Exception as e:
            j.update(state='unknown',message='Restart không được xác nhận; xem log bảo trì và trạng thái dịch vụ.')
            stamp = dt.datetime.now().astimezone().isoformat(timespec='seconds')
            print(stamp,'Web maintenance error:',target,ident,stage,type(e).__name__,flush=True)
        j['updated']=time.time(); atomic_json(service_job_path(cfg),j)
        stamp = dt.datetime.now().astimezone().isoformat(timespec='seconds')
        print(stamp,'Web maintenance result:',target,ident,j['state'],flush=True)
        return 0 if j['state']=='succeeded' else 1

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

# v2.7.2: external providers use the same recording/history interface as ISAPI.
import selectors, ssl, urllib.parse, xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

EXTERNAL_PROVIDERS={'software','onvif','webhook','mqtt','homeassistant','manual'}
SOFTWARE_WORKER_LIMIT=2
SOFTWARE_SLOTS=threading.BoundedSemaphore(SOFTWARE_WORKER_LIMIT)
ONVIF_RENEW_INTERVAL=45

def safe_endpoint(value,schemes):
    try:
        u=urlsplit(value)
        if not isinstance(value,str) or len(value)>500 or u.scheme not in schemes or not u.hostname or u.username or u.password or u.fragment or u.port==0 or any(ord(x)<33 for x in value):raise ValueError()
        return u
    except (ValueError,TypeError,AttributeError):raise Problem('Endpoint không hợp lệ.')

def short_text(v,limit=256,empty=False):
    if not isinstance(v,str) or len(v)>limit or (not empty and not v) or any(ord(x)<32 or ord(x)==127 for x in v):raise Problem('Giá trị cấu hình không hợp lệ.')
    return v

def motion_score(a,b,pixel_delta=20):
    return sum(abs(x-y)>=pixel_delta for x,y in zip(a,b))/len(a)

class ExternalFeed(EventFeed):
    def __init__(self,n,source_id,provider):
        super().__init__(n,source_id);self.provider=provider;self.levels={};self.score=None;self.worker_rss=None;self.worker_cpu=None;self.rate={};self.seen={};self.last_state={};self.proc=None;self.entities=[]
    def build(self,data,registry=None,enabled=True):
        registry=self.n.registry if registry is None else registry
        p=self.provider; m=data.get('mapping'); out={}
        if not isinstance(m,dict) or len(m)>32 or (p=='software' and len(m)!=1 and (enabled or len(m)!=0)):raise Problem('Mapping không hợp lệ; software cần đúng một camera.')
        for c,key in m.items():
            if (c not in registry and c not in self.n.legacy) or registry.get(c,{}).get('archived'):raise Problem('Camera không hợp lệ.')
            if not isinstance(key,(str,int)) or isinstance(key,bool):raise Problem('Mapping key không hợp lệ.')
            key=short_text(str(key),180)
            if p=='software' and key.upper()!='SD':raise Problem('Software Motion mapping phải là camXX=SD.')
            if p=='homeassistant' and not re.fullmatch(r'[a-z0-9_]+\.[a-z0-9_]+',key):raise Problem('Entity ID không hợp lệ.')
            if p=='mqtt' and ('+' in key or '#' in key):raise Problem('MQTT dùng topic chính xác, không wildcard.')
            out[c]={'channel':key,'identity':self.identity_for(c,registry)}
        cfg=dict(provider=p,name=short_text(data.get('name',p),64),enabled=enabled,mapping=out,post=number(data.get('post',30),15,120,'Post'),heartbeat=number(data.get('heartbeat',45),20,180,'Heartbeat'),retry=number(data.get('retry',5),2,60,'Retry'))
        if p=='software':
            cfg.update(fps=int(number(data.get('fps',2),1,3,'FPS')),threshold=number(data.get('threshold',.03),.005,.5,'Changed pixel fraction'),pixelDelta=int(number(data.get('pixelDelta',20),5,100,'Pixel delta')))
            roi=data.get('roi',[0,0,100,100]);
            if not isinstance(roi,list) or len(roi)!=4:raise Problem('ROI: [x,y,w,h] percent.')
            x,y,w,h=[number(v,0,100,'ROI') for v in roi]
            if w<5 or h<5 or x+w>100 or y+h>100:raise Problem('ROI không hợp lệ.')
            cfg['roi']=[x,y,w,h]
        elif p=='manual':pass
        elif p=='webhook':
            token=short_text(data.get('password',''),256)
            if len(token)<32:raise Problem('Webhook token tối thiểu 32 ký tự ngẫu nhiên.')
            cfg['password']=token
        else:
            schemes={'onvif':('http','https'),'mqtt':('mqtt','mqtts'),'homeassistant':('ws','wss','http','https')}[p]
            url=short_text(data.get('url',''),500);u=safe_endpoint(url,schemes)
            if u.query:raise Problem('Endpoint không được có query.')
            if p in ('mqtt','homeassistant') and u.path not in ('','/','/api/websocket'):raise Problem('Chỉ nhập origin.')
            cfg.update(url=url,username=short_text(data.get('username',''),128,True),password=short_text(data.get('password',''),1024,p=='mqtt'))
            if p=='onvif':
                if not cfg['username'] or ':' in cfg['username']:raise Problem('ONVIF username required')
                cfg.update(nat=data.get('nat') is True,topic=short_text(data.get('topic','CellMotionDetector/Motion'),180),item=short_text(data.get('item','IsMotion'),80),sourceItem=short_text(data.get('sourceItem','VideoSourceConfigurationToken'),80),tls=data.get('tls','verify'),pin=data.get('pin',''))
                if cfg['tls'] not in ('verify','pin') or cfg['tls']=='pin' and (u.scheme!='https' or not isinstance(cfg['pin'],str) or not re.fullmatch(r'sha256//[A-Za-z0-9+/]{43}=',cfg['pin'])):raise Problem('ONVIF TLS pin không hợp lệ.')
            if p in ('mqtt','homeassistant'):
                cfg.update(on=short_text(data.get('on','on' if p=='homeassistant' else 'ON'),128),off=short_text(data.get('off','off' if p=='homeassistant' else 'OFF'),128))
                if cfg['on']==cfg['off']:raise Problem('ON/OFF phải khác nhau.')
        return cfg
    def reset(self):
        self.levels.clear();self.last_state.clear();self.score=None;self.worker_cpu=None;self.worker_rss=None;self.rate.clear();self.seen.clear();self.entities=[]
    def touch(self,g):
        with self.lock:
            if self.retired or self.generation!=g or not self.cfg or not self.cfg.get('enabled',True):return False
            self.last=time.monotonic();self.last_wall=time.time();self.error='Connected';return True
    def signal(self,c,state,g,lease=None):
        with self.lock:
            if self.retired or g!=self.generation or not self.cfg or not self.cfg.get('enabled',True) or not self.mapped(c):return
            now=time.monotonic();wall=time.time();post=self.cfg['post']
            # State None = unknown, never equivalent to OFF.
            if state is None:
                self.levels.pop(c,None);self.last_state.pop(c,None);self.finish(c);return
            self.last_state[c]=(now,lease)
            if state:
                self.levels[c]=True
                e=self.active.setdefault(c,{'camera':c,'identity':self.identity(c),'start':wall,'end':wall,'until':now})
                e.update(end=wall,until=now+post)
            else:
                if self.levels.get(c) and c in self.active:self.active[c].update(end=wall,until=now+post)
                self.levels[c]=False
    def expire(self,now=None):
        now=time.monotonic() if now is None else now
        with self.lock:
            for c in list(self.levels):
                if not self.ready(c,now) or not self.connected(now) or not self.mapped(c):self.levels.pop(c,None);self.last_state.pop(c,None);self.finish(c)
                elif self.levels[c] and c in self.active:self.active[c].update(end=time.time(),until=now+self.cfg['post'])
            super().expire(now)
    def health(self,c,now=None):
        now=time.monotonic() if now is None else now
        ok=self.connected(now) and self.ready(c,now)
        return {'state':'READY' if ok else 'UNKNOWN','motion':None,'center':None,'schedule':'N/A','checkedAt':self.last_wall,'reason':('Waiting for a valid state / lease expired' if self.connected(now) else self.error) if not ok else 'Provider connected; state known'}
    def connected(self,now=None):
        if self.provider=='manual':return bool(self.cfg and self.cfg.get('enabled',True))
        return super().connected(now)
    def desired(self,c,mode,now=None):
        self.expire(now);return super().desired(c,mode,now)
    def ready(self,c,now):
        if self.provider=='manual':return self.mapped(c)
        if c not in self.levels:return False
        t,lease=self.last_state.get(c,(0,0))
        return lease is None or now-t<=lease
    def status(self):
        with self.lock:
            self.expire();s=super().status();s['recentVMD']=[c for c in s['active'] if self.levels.get(c)];s.update(provider=self.provider,score=self.score,workerRSS=self.worker_rss,workerCPU=self.worker_cpu);return s
    def check_worker(self):return
    def listener(self):
        while not self.retired:
            with self.lock:cfg=self.cfg;g=self.generation
            if not cfg or not cfg.get('enabled',True) or self.provider in ('webhook','manual'):time.sleep(1);continue
            if self.provider=='software' and not any(self.mapped(c) and self.n.settings['modes'].get(c) in EVENT_MODES for c in cfg['mapping']):
                with self.lock:self.error='Waiting for Event Mode'
                time.sleep(1);continue
            try:
                {'software':self.software,'homeassistant':self.ha,'mqtt':self.mqtt,'onvif':self.onvif}[self.provider](cfg,g)
            except Exception as e:
                with self.lock:
                    if g==self.generation:self.error='Provider error: '+(str(e) if isinstance(e,Problem) else type(e).__name__)
            finally:
                with self.lock:
                    if g==self.generation:self.last=0.;self.finish_all();self.reset()
            deadline=time.monotonic()+cfg.get('retry',5)
            while not self.retired and g==self.generation and time.monotonic()<deadline:time.sleep(.5)
    def running(self,g):return not self.retired and self.generation==g
    def software(self,cfg,g):
        c=next(iter(cfg['mapping']))
        if not self.mapped(c) or self.n.settings['modes'].get(c) not in EVENT_MODES:raise Problem('Waiting for Event Mode')
        if int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))<160*1024:raise Problem('Low available memory')
        if not SOFTWARE_SLOTS.acquire(False):raise Problem(f'Software worker limit: {SOFTWARE_WORKER_LIMIT}')
        p=None
        try:
            p=subprocess.Popen(['nice','-n','10','ffmpeg','-nostdin','-hide_banner','-loglevel','error','-rtsp_transport','tcp','-threads','1','-filter_threads','1','-i','rtsp://127.0.0.1:8554/'+c,'-an','-sn','-dn','-vf',f"fps={cfg['fps']},scale=320:180,format=gray",'-threads','1','-c:v','rawvideo','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            buf=bytearray();prev=None;votes=collections.deque(maxlen=3);last=time.monotonic();metric=last;ticks=None;size=320*180;x,y,w,h=cfg['roi'];x0=int(x*3.2);y0=int(y*1.8);x1=int((x+w)*3.2);y1=int((y+h)*1.8)
            with selectors.DefaultSelector() as sel:
                sel.register(p.stdout,selectors.EVENT_READ)
                while self.running(g) and self.mapped(c) and self.n.settings['modes'].get(c) in EVENT_MODES:
                    now=time.monotonic()
                    if now-last>15:raise Problem('No decoded frame')
                    if now-metric>=5:
                        mem=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))
                        rss=int(next(l.split()[1] for l in Path(f'/proc/{p.pid}/status').read_text().splitlines() if l.startswith('VmRSS:')))
                        cpu_ticks=sum(map(int,Path(f'/proc/{p.pid}/stat').read_text().rsplit(')',1)[1].split()[11:13]))
                        with self.lock:
                            self.worker_rss=rss*1024
                            if ticks is not None:self.worker_cpu=round(100*(cpu_ticks-ticks)/os.sysconf('SC_CLK_TCK')/(now-metric),1)
                        ticks=cpu_ticks
                        if mem<160*1024 or rss>128*1024:raise Problem('Low memory / worker RSS limit')
                        metric=now
                    if not sel.select(1):continue
                    chunk=os.read(p.stdout.fileno(),65536)
                    if not chunk:raise Problem('FFmpeg stream ended')
                    buf.extend(chunk)
                    while len(buf)>=size:
                        frame=bytes(buf[:size]);del buf[:size];last=time.monotonic()
                        roi=b''.join(frame[row*320+x0:row*320+x1] for row in range(y0,y1))
                        if prev is not None:
                            score=motion_score(prev,roi,cfg['pixelDelta']);votes.append(score>=cfg['threshold'])
                            with self.lock:self.score=round(score,4)
                            if len(votes)==3 and self.touch(g):self.signal(c,sum(votes)>=2,g)
                        prev=roi
        finally:
            if p:
                p.terminate()
                try:p.wait(timeout=3)
                except subprocess.TimeoutExpired:p.kill();p.wait()
                p.stdout.close()
            SOFTWARE_SLOTS.release()
    def deliver(self,cfg,g,key,value,lease=None):
        state=True if value==cfg.get('on') else False if value==cfg.get('off') else None
        for c,e in cfg['mapping'].items():
            if e['channel']==key:self.signal(c,state,g,lease)
    def ha(self,cfg,g):
        try:import websocket
        except ImportError:raise Problem('Install python3-websocket')
        u=safe_endpoint(cfg['url'],('ws','wss','http','https'));scheme='wss' if u.scheme in ('https','wss') else 'ws'
        ws=websocket.create_connection(urllib.parse.urlunsplit((scheme,u.netloc,'/api/websocket','','')),timeout=8,http_no_proxy=[u.hostname],redirect_limit=0,suppress_origin=True)
        try:
            def send(x):ws.send(json.dumps(x))
            def recv():
                raw=ws.recv()
                if len(raw)>2*1024*1024:raise Problem('HA response too large')
                return json.loads(raw)
            if recv().get('type')!='auth_required':raise Problem('HA authentication protocol')
            send({'type':'auth','access_token':cfg['password']})
            if recv().get('type')!='auth_ok':raise Problem('HA auth failed')
            send({'id':1,'type':'subscribe_events','event_type':'state_changed'});send({'id':2,'type':'get_states'});pending={};ready=False;sub=False;last_ping=time.monotonic();last_rx=last_ping;ws.settimeout(2)
            while self.running(g):
                now=time.monotonic()
                if now-last_ping>=10:send({'id':3,'type':'ping'});last_ping=now
                try:m=recv()
                except websocket.WebSocketTimeoutException:
                    if now-last_rx>cfg['heartbeat']:raise Problem('HA heartbeat timeout')
                    continue
                last_rx=time.monotonic()
                if m.get('type')=='result' and m.get('id')==1:
                    if not m.get('success'):raise Problem('HA subscribe failed')
                    sub=True
                elif m.get('type')=='result' and m.get('id')==2:
                    if not m.get('success') or not sub:raise Problem('HA get_states / subscription failed')
                    if not self.touch(g):return
                    with self.lock:
                        if self.running(g):self.entities=sorted({s.get('entity_id') for s in m.get('result',[]) if isinstance(s,dict) and isinstance(s.get('entity_id'),str) and re.fullmatch(r'[a-z0-9_]+\.[a-z0-9_]+',s['entity_id'])})[:2000]
                    for s in m.get('result',[]):self.deliver(cfg,g,s.get('entity_id'),s.get('state'))
                    for k,v in pending.items():self.deliver(cfg,g,k,v)
                    pending.clear();ready=True
                elif m.get('type')=='event' and m.get('id')==1:
                    d=m.get('event',{}).get('data',{});key=d.get('entity_id');v=(d.get('new_state') or {}).get('state')
                    if key in {e['channel'] for e in cfg['mapping'].values()}:
                        if ready:self.touch(g);self.deliver(cfg,g,key,v)
                        else:pending[key]=v
                if ready and sub:self.touch(g)
        finally:ws.close()
    def mqtt(self,cfg,g):
        try:import paho.mqtt.client as mqtt
        except ImportError:raise Problem('Install python3-paho-mqtt')
        u=safe_endpoint(cfg['url'],('mqtt','mqtts'));cl=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2) if hasattr(mqtt,'CallbackAPIVersion') else mqtt.Client();sub=[False];failed=[False]
        if cfg['username']:cl.username_pw_set(cfg['username'],cfg['password'])
        if u.scheme=='mqtts':cl.tls_set_context(ssl.create_default_context())
        topics=sorted({e['channel'] for e in cfg['mapping'].values()})
        def connect(client,userdata,flags,rc,*extra):
            if rc!=0:failed[0]=True;return
            client.subscribe([(x,1) for x in topics])
        def subscribed(client,userdata,mid,codes,*extra):
            if any(getattr(x,'is_failure',False) or isinstance(x,int) and x>=128 for x in codes):failed[0]=True
            else:sub[0]=True
        def message(client,userdata,m):
            if m.retain or len(m.payload)>256:return
            try:v=m.payload.decode('utf8')
            except UnicodeError:return
            if sub[0] and self.touch(g):self.deliver(cfg,g,m.topic,v,cfg['heartbeat'])
        cl.on_connect=connect;cl.on_subscribe=subscribed;cl.on_message=message
        try:
            cl.connect(u.hostname,u.port or (8883 if u.scheme=='mqtts' else 1883),keepalive=20)
            while self.running(g):
                if cl.loop(timeout=1)!=0 or failed[0]:raise Problem('MQTT disconnected / rejected')
                if sub[0]:self.touch(g)
        finally:cl.disconnect()
    def onvif(self,cfg,g):
        self.onvif_loop(cfg,g)
    @staticmethod
    def onvif_target(base,returned,nat):
        a=safe_endpoint(base,('http','https'));b=safe_endpoint(returned,('http','https'))
        if a.scheme==b.scheme and a.netloc.lower()==b.netloc.lower():return returned
        if not nat:raise Problem('ONVIF returned different origin; configure NAT override explicitly')
        return urllib.parse.urlunsplit((a.scheme,a.netloc,b.path,b.query,''))
    @staticmethod
    def soap(cfg,url,action,body,refs=()):
        # SOAP 1.2, WS-Addressing, WSSE UsernameToken PasswordDigest; no secrets in argv.
        from uuid import uuid4
        s='http://www.w3.org/2003/05/soap-envelope';a='http://www.w3.org/2005/08/addressing';w='http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd';u='http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd';profile='http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0'
        created=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ');nonce=secrets.token_bytes(16);digest=base64.b64encode(hashlib.sha1(nonce+created.encode()+cfg['password'].encode()).digest()).decode()
        security=f'<wsse:Security><wsse:UsernameToken><wsse:Username>{xml_escape(cfg["username"])}</wsse:Username><wsse:Password Type="{profile}#PasswordDigest">{digest}</wsse:Password><wsse:Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">{base64.b64encode(nonce).decode()}</wsse:Nonce><wsu:Created>{created}</wsu:Created></wsse:UsernameToken></wsse:Security>'
        extra=''
        for r in refs:
            r.set('{'+a+'}IsReferenceParameter','true');extra+=ET.tostring(r,encoding='unicode')
        envelope=f'<s:Envelope xmlns:s="{s}" xmlns:a="{a}" xmlns:wsse="{w}" xmlns:wsu="{u}" xmlns:tev="http://www.onvif.org/ver10/events/wsdl" xmlns:tds="http://www.onvif.org/ver10/device/wsdl" xmlns:wsnt="http://docs.oasis-open.org/wsn/b-2"><s:Header><a:Action>{xml_escape(action)}</a:Action><a:MessageID>urn:uuid:{uuid4()}</a:MessageID><a:To>{xml_escape(url)}</a:To><a:ReplyTo><a:Address>{a}/anonymous</a:Address></a:ReplyTo>{security}{extra}</s:Header><s:Body>{body}</s:Body></s:Envelope>'
        def q(v):return '"'+v.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n').replace('\r','\\r')+'"'
        options='url = '+q(url)+'\nuser = '+q(cfg['username']+':'+cfg['password'])+'\nheader = '+q('Content-Type: application/soap+xml; charset=utf-8; action="'+action+'"')+'\ndata-binary = '+q(envelope)+'\n'
        if cfg['tls']=='pin':options+='insecure\npinnedpubkey = '+q(cfg['pin'])+'\n'
        args=['curl','-q','--config','-','--silent','--connect-timeout','4','--max-time','18','--max-filesize','524288','--noproxy','*','--globoff','--proto','=http,https','--write-out','\n%{http_code}']
        # WSSE-only devices must receive the full SOAP body on the first request.
        # If HTTP Digest is also required, retry on HTTP 401 only, never redirect.
        for digest in (False,True):
            opt=options if digest else '\n'.join(line for line in options.splitlines() if not line.startswith('user = '))+'\n'
            result=subprocess.run(args+(['--digest'] if digest else []),input=opt.encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20)
            if result.returncode:raise Problem('ONVIF curl exit '+str(result.returncode))
            raw,sep,status=result.stdout.rpartition(b'\n')
            if status!=b'401' or digest:break
        if not sep or status!=b'200':raise Problem('ONVIF HTTP '+status.decode('ascii','replace')[:3])
        if len(raw)>524288 or b'<!' in raw:raise Problem('ONVIF XML invalid')
        root=ET.fromstring(raw)
        if any(x.tag.rsplit('}',1)[-1]=='Fault' for x in root.iter()):raise Problem('ONVIF SOAP fault')
        return root
    def onvif_messages(self,root,cfg,g):
        for note in root.iter():
            if note.tag.rsplit('}',1)[-1]!='NotificationMessage':continue
            topic=next((x.text or '' for x in note if x.tag.rsplit('}',1)[-1]=='Topic'),'')
            # Match explicit suffix, e.g. RuleEngine/CellMotionDetector/Motion (prefix ignored).
            if not (topic==cfg['topic'] or topic.endswith('/'+cfg['topic']) or topic.endswith(':'+cfg['topic'])):continue
            source={};data={}
            for x in note.iter():
                kind=x.tag.rsplit('}',1)[-1]
                if kind in ('Source','Data'):
                    target=source if kind=='Source' else data
                    for v in x:
                        if v.tag.rsplit('}',1)[-1]=='SimpleItem':target[v.get('Name')]=v.get('Value')
            val=data.get(cfg['item'],'').lower()
            if val not in ('true','false','1','0'):continue
            for c,e in cfg['mapping'].items():
                if e['channel']==source.get(cfg['sourceItem']) or (e['channel']=='*' and len(cfg['mapping'])==1):self.signal(c,val in ('true','1'),g)
    def onvif_loop(self,cfg,g):
        url=cfg['url'];ev='http://www.onvif.org/ver10/events/wsdl';sub='http://docs.oasis-open.org/wsn/bw-2/SubscriptionManager';device='http://www.onvif.org/ver10/device/wsdl'
        if urlsplit(url).path.rstrip('/').endswith('device_service') or urlsplit(url).path in ('','/'):
            if urlsplit(url).path in ('','/'):url=url.rstrip('/')+'/onvif/device_service'
            r=self.soap(cfg,url,device+'/GetCapabilities','<tds:GetCapabilities><tds:Category>Events</tds:Category></tds:GetCapabilities>')
            addr=next((x.text for node in r.iter() if node.tag.rsplit('}',1)[-1]=='Events' for x in node if x.tag.rsplit('}',1)[-1]=='XAddr'),None)
            if not addr:raise Problem('ONVIF Events capability missing')
            url=self.onvif_target(cfg['url'],addr,cfg['nat'])
        self.soap(cfg,url,ev+'/EventPortType/GetEventPropertiesRequest','<tev:GetEventProperties/>')
        r=self.soap(cfg,url,ev+'/EventPortType/CreatePullPointSubscriptionRequest','<tev:CreatePullPointSubscription><tev:InitialTerminationTime>PT120S</tev:InitialTerminationTime></tev:CreatePullPointSubscription>')
        node=next((x for x in r.iter() if x.tag.rsplit('}',1)[-1]=='SubscriptionReference'),None)
        if node is None:raise Problem('ONVIF subscription missing')
        addr=next((x.text for x in node if x.tag.rsplit('}',1)[-1]=='Address'),None)
        if not addr:raise Problem('ONVIF subscription address missing')
        target=self.onvif_target(cfg['url'],addr,cfg['nat']);refs=[x for el in node if el.tag.rsplit('}',1)[-1]=='ReferenceParameters' for x in el];renew=time.monotonic()+ONVIF_RENEW_INTERVAL
        try:
            self.soap(cfg,target,ev+'/PullPointSubscription/SetSynchronizationPointRequest','<tev:SetSynchronizationPoint/>',refs)
            while self.running(g):
                if time.monotonic()>=renew:
                    self.soap(cfg,target,sub+'/RenewRequest','<wsnt:Renew><wsnt:TerminationTime>PT120S</wsnt:TerminationTime></wsnt:Renew>',refs);renew=time.monotonic()+ONVIF_RENEW_INTERVAL
                r=self.soap(cfg,target,ev+'/PullPointSubscription/PullMessagesRequest','<tev:PullMessages><tev:Timeout>PT8S</tev:Timeout><tev:MessageLimit>32</tev:MessageLimit></tev:PullMessages>',refs)
                if self.touch(g):self.onvif_messages(r,cfg,g)
                time.sleep(.2)
        finally:
            try:self.soap(cfg,target,sub+'/UnsubscribeRequest','<wsnt:Unsubscribe/>',refs)
            except Exception:pass


class EventManager:
    """Up to eight independent ISAPI feeds. Each source owns its channel namespace."""
    def __init__(self,n):
        self.n=n; self.lock=threading.RLock(); self.feeds={}; self.threads={}; self.check_threads={}
        ids=set()
        if (n.state/'event-source.json').exists() or (n.state/'event-history.json').exists(): ids.add('legacy')
        for p in n.state.glob('event-source-*.json'):
            i=p.stem.removeprefix('event-source-')
            if re.fullmatch(r'[a-f0-9]{12}',i): ids.add(i)
        for i in sorted(ids): self.feeds[i]=self.make_feed(i)
        self.manual=EventFeed(n,'manual-runtime')
    def make_feed(self,i,provider=None):
        if provider is None:
            path=self.n.state/('event-source.json' if i=='legacy' else 'event-source-'+i+'.json')
            try:provider=json.loads(path.read_text()).get('provider','isapi')
            except Exception:provider='isapi'
        if provider=='isapi':return EventFeed(self.n,i)
        if provider in EXTERNAL_PROVIDERS:return ExternalFeed(self.n,i,provider)
        raise Problem('Unknown event provider')
    def trigger_manual(self,data):
        c=data.get('camera');action=data.get('action','start')
        if not isinstance(c,str) or c not in self.n.cams or self.n.registry.get(c,{}).get('archived') or self.n.settings['modes'].get(c) not in EVENT_MODES or not self.mapped(c):raise Problem('Manual trigger requires mapped camera in Event Mode.')
        if action not in ('start','stop'):raise Problem('Invalid manual action')
        with self.lock,self.manual.lock:
            if action=='stop':self.manual.finish(c);return {'ok':True}
            seconds=number(data.get('seconds',60),15,600,'Manual duration');now=time.monotonic();wall=time.time()
            e=self.manual.active.setdefault(c,{'camera':c,'identity':self.manual.identity(c),'start':wall,'end':wall,'until':now})
            e.update(end=wall,until=now+seconds);return {'ok':True}
    def webhook(self,i,token,data):
        with self.lock:
            f=self.feeds.get(i)
            if not isinstance(f,ExternalFeed) or f.provider!='webhook' or not f.cfg or not f.cfg.get('enabled') or not hmac.compare_digest(f.cfg['password'].encode(),token.encode()):raise Problem('Invalid event token/source',403)
            with f.lock:
                c=data.get('camera');state=data.get('state');now=time.monotonic();stamp=data.get('timestamp');nonce=data.get('id')
                if not isinstance(c,str) or not f.mapped(c) or state not in ('active','inactive','pulse') or not isinstance(nonce,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,100}',nonce) or not isinstance(stamp,(int,float)) or not math.isfinite(stamp) or abs(time.time()-stamp)>60:raise Problem('Invalid event camera/state/timestamp/id')
                f.seen={k:v for k,v in f.seen.items() if now-v<120}
                if nonce in f.seen:return {'ok':True,'duplicate':True}
                if now-f.rate.get(c,0)<.2 or len(f.seen)>=512:raise Problem('Event rate limit',429)
                f.seen[nonce]=now;f.rate[c]=now;f.touch(f.generation)
                f.signal(c,state!='inactive',f.generation,f.cfg['heartbeat'])
                if state=='pulse':f.signal(c,False,f.generation,f.cfg['heartbeat'])
                return {'ok':True}

    def owner(self,c):
        matches=[f for f in self.feeds.values() if f.mapped(c)]
        return matches[0] if len(matches)==1 else None
    def mapped(self,c):
        with self.lock: return self.owner(c) is not None
    def software_input_required(self,c,mode):
        # Detector demand is a configured intent, not a result of current health.
        # Keep SD attached even during initial connection, fallback and post-recording.
        if mode not in EVENT_MODES:return False
        with self.lock:
            f=self.owner(c)
            return bool(f and getattr(f,'provider','isapi')=='software' and f.cfg and f.cfg.get('enabled',True))
    def desired(self,c,mode,now=None):
        if mode not in EVENT_MODES:return mode
        with self.lock:
            f=self.owner(c);base=f.desired(c,mode,now) if f else 'SD'
            t=time.monotonic() if now is None else now
            e=self.manual.active.get(c)
            if e and not self.n.registry.get(c,{}).get('archived') and e['identity']==self.manual.identity(c) and t<e['until']:
                return 'SD' if mode=='EVENT_SD' else 'BOTH' if mode=='SD_EVENT_HD' else 'HD'
            return base
    def save(self,data):
        if data.get('confirm')!='SAVE EVENT': raise Problem('Cần xác nhận SAVE EVENT.')
        action=data.get('action','save'); i=data.get('id')
        with self.lock:
            f=self.feeds.get(i) if isinstance(i,str) else None
            if i and not f: raise Problem('Nguồn không tồn tại.',404)
            if action=='check':
                targets=[x for x in ([f] if f else list(self.feeds.values())) if not isinstance(x,ExternalFeed)]
                for target in targets:
                    with target.lock:target.check_revision+=1
                return {'ok':True,'queued':len(targets)}
            if action=='test':
                if not f or not f.cfg or not f.cfg.get('enabled',True):raise Problem('Bật nguồn trước khi test.')
                with f.lock:
                    f.finish_all();f.generation+=1;f.last=0.;f.last_wall=None;f.error='Reconnecting'
                    if isinstance(f,ExternalFeed):f.reset()
                return {'ok':True}
            if action=='delete':
                if not f:raise Problem('Chọn nguồn.')
                with f.lock:
                    f.path.unlink(missing_ok=True); f.retired=True; f.generation+=1; f.cfg=None; f.history_path.unlink(missing_ok=True); f.active.clear(); f.history.clear()
                self.feeds.pop(i); return {'ok':True}
            if action in ('enable','disable') or (action=='save' and data.get('enabled') is False):
                if not f or not f.cfg:raise Problem('Chọn nguồn.')
                with f.lock:
                    enabled=action=='enable'
                    if bool(f.cfg.get('enabled',True))==enabled:return {'ok':True}
                    cfg={**f.cfg,'enabled':enabled}; atomic_json(f.path,cfg); f.finish_all(); f.cfg=cfg
                    f.generation+=1; f.last=0.; f.last_wall=None; f.error='Connecting' if enabled else 'Disabled'
                    if isinstance(f,ExternalFeed):f.reset()
                return {'ok':True}
            if action!='save':raise Problem('Action không hợp lệ.')
            if not f:
                if sum(bool(x.cfg) for x in self.feeds.values())>=8:raise Problem('Tối đa 8 nguồn event.')
                i=secrets.token_hex(6); f=self.make_feed(i,data.get('provider','isapi'))
            if data.get('provider',getattr(f,'provider','isapi'))!=getattr(f,'provider','isapi'):raise Problem('Create a new source to change provider.')
            data=dict(data)
            if not data.get('password') and f.cfg:
                if f.cfg.get('url') and (data.get('url','').rstrip('/')!=f.cfg.get('url','').rstrip('/') or data.get('username','')!=f.cfg.get('username','')):raise Problem('Đổi URL/tài khoản cần nhập lại mật khẩu.')
                data['password']=f.cfg.get('password','')
            cfg=f.build(data)
            for other in self.feeds.values():
                if other is not f and set(cfg['mapping']) & set((other.cfg or {}).get('mapping',{})):raise Problem('Camera đã map nguồn khác. Gỡ mapping cũ trước.',409)
            with f.lock:
                atomic_json(f.path,cfg); f.finish_all(); f.cfg=cfg; f.generation+=1; f.last=0.; f.last_wall=None; f.error='Connecting'
                if isinstance(f,ExternalFeed):f.reset()
            self.feeds[i]=f; return {'ok':True,'id':i}
    def details(self,data):
        with self.lock:
            f=self.feeds.get(data.get('id'))
            if not f or not f.cfg:raise Problem('Nguồn không tồn tại.',404)
            with f.lock:
                cfg=f.cfg
                if isinstance(f,ExternalFeed):return {**{k:v for k,v in cfg.items() if k not in ('password','mapping')},'id':f.id,'passwordSet':bool(cfg.get('password')),'mapping':{c:e['channel'] for c,e in cfg['mapping'].items()},**({'entities':list(f.entities)} if f.provider=='homeassistant' else {})}
                return {**{k:cfg.get(k) for k in ('name','url','username','tls','pin','post')},'name':cfg.get('name','Hikvision DVR'),'heartbeat':cfg.get('heartbeat',35),'retry':cfg.get('retry',3),'id':f.id,'enabled':cfg.get('enabled',True),'passwordSet':bool(cfg.get('password')),'mapping':{c:e['channel'] for c,e in cfg['mapping'].items()}}
    def status(self):
        with self.lock:
            sources=[]; mapping={}; active={}; cameras={}
            for i,f in self.feeds.items():
                if not f.cfg:continue
                s=f.status(); cfg=f.cfg; name=cfg.get('name','Hikvision DVR'); enabled=cfg.get('enabled',True)
                sources.append({'id':i,'name':name,'enabled':enabled,'provider':getattr(f,'provider','isapi'),**s})
                for c,e in cfg['mapping'].items():
                    valid=self.owner(c) is f
                    if valid: mapping[c]=e['channel']
                    if valid and c in s['active'] and s['connected']:active[c]=s['active'][c]
                    health=f.health(c); connected=valid and s['connected']; receiving=active.get(c,0)>0
                    cameras[c]={'sourceId':i,'sourceName':name,'provider':getattr(f,'provider','isapi'),'channel':e['channel'],'mapped':valid,'connected':connected,'active':active.get(c,0),'phase':('VMD' if c in s.get('recentVMD',[]) else 'POST') if receiving else 'IDLE','health':health,'fallback':not connected or (not receiving and health['state']!='READY'),'lastMotion':f.last_motion(c) if valid else None}
            for c,e in self.manual.active.items():
                if c in cameras and self.n.settings['modes'].get(c) in EVENT_MODES and e['identity']==self.manual.identity(c) and e['until']>time.monotonic():
                    remaining=round(e['until']-time.monotonic(),1);active[c]=max(active.get(c,0),remaining);cameras[c].update(active=active[c],manual=True,fallback=False)
            return {'configured':bool(sources),'connected':any(s['connected'] for s in sources),'sources':sources,'mapping':mapping,'active':active,'cameras':cameras}
    def remove_camera(self,c):
        with self.lock:
            for f in self.feeds.values():f.remove_camera(c)
            self.manual.remove_camera(c)
    def expire(self):
        with self.lock:
            for f in self.feeds.values():f.expire()
            with self.manual.lock:
                now=time.monotonic()
                for c,e in list(self.manual.active.items()):
                    if e['until']<=now or e['identity']!=self.manual.identity(c) or self.n.settings['modes'].get(c) not in EVENT_MODES:self.manual.finish(c)
                    else:e['end']=time.time()
    def intervals(self,c,start,end):
        with self.lock:return sorted(({**e,'provider':getattr(f,'provider','isapi') if f is not self.manual else 'manual'} for f in list(self.feeds.values())+[self.manual] for e in f.intervals(c,start,end)),key=lambda e:e['start'])
    def listener(self):
        while True:
            with self.lock:
                for i,f in self.feeds.items():
                    if f.cfg and getattr(f,'provider','isapi') not in ('webhook','manual') and (i not in self.threads or not self.threads[i].is_alive()):
                        t=threading.Thread(target=f.listener,daemon=True);self.threads[i]=t;t.start()
                    if not isinstance(f,ExternalFeed) and f.cfg and (i not in self.check_threads or not self.check_threads[i].is_alive()):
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
            f=self.make_feed(i,item.get('provider','isapi')); clean={c:e.get('channel') for c,e in m.items() if e.get('identity')==f.identity_for(c,registry) and c in registry and not registry[c].get('archived')}
            cfg=f.build({**item,'mapping':clean},registry,enabled=False); prepared.append((i,cfg));seen.update(m);ids.add(i)
        return prepared
    def restore(self,prepared):
        with self.lock:
            if any(f.cfg for f in self.feeds.values()):return {'eventSourcesRestored':0,'eventSourcesSkipped':len(prepared)}
            for i,cfg in prepared:
                f=self.feeds.get(i) or self.make_feed(i,cfg.get('provider','isapi'))
                with f.lock:atomic_json(f.path,cfg);f.cfg=cfg;f.last=0.;f.error='Disabled (restored)';f.generation+=1
                self.feeds[i]=f
            return {'eventSourcesRestored':len(prepared),'eventSourcesSkipped':0}

class NVR:
    def __init__(self, cfg):
        self.cfg=cfg; self.tz=TZ; self.root=Path(cfg['recordings']); self.mount=Path(cfg['mount']); self.hard=float(cfg['hardGiB'])
        self.state=Path(cfg['state']); self.state.mkdir(parents=True,exist_ok=True)
        self.cache=Path(cfg['cache']); self.cache.mkdir(parents=True,exist_ok=True)
        self.settings_file=self.state/'settings.json'; self.lock=threading.RLock(); self.scan_lock=threading.Lock(); self.smart_lock=threading.Lock(); self.remux_lock=threading.Lock(); self.mode_lock=threading.RLock()
        self.snapshot=[]; self.scan_at=0; self.probes=collections.OrderedDict(); self.sessions={}; self.plans={}; self.last_quota='Chưa chạy'; self.last_mode=''; self.cpu_prev=None; self.admin_failures=[]; self.admin_sessions={}; self.audio_lock=threading.Lock(); self.audio_relay=None
        self.recording_sources={}
        self.registry_file=self.state/'cameras.json'; self.registry=json.loads(self.registry_file.read_text()) if self.registry_file.exists() else {}
        self.legacy=[] if cfg.get('fresh') else list(CAMS)
        self.settings={'totalGiB':self.hard,'cameraGiB':{c:0 for c in self.cams},'modes':{},'defaultAspectRatio':'auto','keepHDConnected':{},'adminIdleMinutes':ADMIN_IDLE_DEFAULT}
        if self.settings_file.exists():
            saved=json.loads(self.settings_file.read_text()); self.settings.update(saved)
        idle=self.settings['adminIdleMinutes']
        if type(idle) is not int or idle not in ADMIN_IDLE_OPTIONS:
            self.settings['adminIdleMinutes']=ADMIN_IDLE_DEFAULT
        self.settings['totalGiB']=min(self.hard,max(0.05,float(self.settings['totalGiB'])))
        self.settings['cameraGiB']={c:min(self.hard,max(0,float(self.settings['cameraGiB'].get(c,0)))) for c in self.cams}
        self.settings['modes']={c:m for c,m in self.settings['modes'].items() if c in self.cams and m in ALL_MODES}
        saved_hd=self.settings['keepHDConnected']
        self.settings['keepHDConnected']={c:True for c in self.cams
            if isinstance(saved_hd,dict) and saved_hd.get(c) is True and self.has_hd(c)}
        for c,e in self.registry.items(): self.settings['modes'].setdefault(c,'OFF' if e.get('archived') else e.get('mode','SD'))
        if not self.registry_file.exists(): atomic_json(self.registry_file,self.registry)
        if not self.settings_file.exists(): atomic_json(self.settings_file,self.settings)
        for f in self.cache.glob('*.tmp'): f.unlink(missing_ok=True)
        self.events=EventManager(self)
        from nvr_features.gallery import Gallery
        from nvr_features.wizard import Wizard
        self.gallery = Gallery(self, camera_snapshot, atomic_json)
        self.wizard = Wizard()
        from nvr_features.advanced import Advanced
        self.advanced = Advanced(self,mtx,atomic_json)
        from nvr_features.discovery import Discovery
        from nvr_features.update_check import UpdateChecker, read_current_version
        self.discovery = Discovery(self, mtx, atomic_json)
        version_dir = Path(__file__).resolve().parent
        self.backend_version = read_current_version(version_dir)
        self.updater = UpdateChecker(self.backend_version, RUNTIME, version_dir=version_dir)
        self.segment_evidence = ({}, 0)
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
    def recording_path_config(self,c,p,rec,configured_mode):
        keep_detector=p==c and self.events.software_input_required(c,configured_mode)
        event_controlled=configured_mode in EVENT_MODES and not (p==c and configured_mode=='SD_EVENT_HD')
        # Event transitions change the recorder only. MediaMTX keeps the input
        # OnDemand for viewers, with a control-only demand when recording alone.
        return {'record':rec,'sourceOnDemand':not (keep_detector or (rec and not event_controlled))}

    def sync_recording_source(self,path,config):
        if config['record'] and config['sourceOnDemand']:
            if path not in self.recording_sources:
                self.recording_sources[path]=RecordingDemand(path)
        else:
            source=self.recording_sources.pop(path,None)
            if source:
                source.close()

    def reconcile_cameras(self):
        for path in tuple(self.recording_sources):
            c=path.removesuffix('hd')
            if (path not in self.paths or self.settings['modes'].get(c) not in EVENT_MODES
                    or self.registry.get(c,{}).get('archived')):
                self.sync_recording_source(path,{'record':False,'sourceOnDemand':True})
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
                # Storage protection prevents recording independently of source demand.
                if rec and (not self.storage_ok() or disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB): rec=False
                desired={'source':src,**self.recording_path_config(c,p,rec,mode),'rtspTransport':'tcp','sourceOnDemandStartTimeout':'20s','sourceOnDemandCloseAfter':'10s'}
                if p not in actual: mtx('/config/paths/add/'+p,desired)
                else:
                    patch={k:v for k,v in desired.items() if k not in ('sourceOnDemandStartTimeout','sourceOnDemandCloseAfter') and actual[p].get(k)!=v}
                    if patch: mtx('/config/paths/patch/'+p,patch)
                self.sync_recording_source(p,desired)
    def reconnect_stream(self,data):
        # Only existing named RTSP camera paths; never accept a URL or command.
        path=data.get('path')
        if not isinstance(path,str) or not re.fullmatch(r'cam[0-9]{2}(?:hd)?',path) or data.get('confirm')!='RECONNECT '+path:
            raise Problem('Path hoặc xác nhận reconnect không hợp lệ.')
        camera=path.removesuffix('hd')
        with open(SERVICE_MAINT_LOCK,'r') as lock:
            try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: raise Problem('Đang có bảo trì khác.',409)
            if service_job(self.cfg).get('state') in ('queued','running','unknown'):
                raise Problem('Đang có tác vụ bảo trì hoặc chưa rõ kết quả.',409)
            if not self.mode_lock.acquire(blocking=False): raise Problem('Đang đồng bộ chế độ ghi; thử lại sau.',409)
            try:
                if path not in self.paths or self.registry.get(camera,{}).get('archived'):
                    raise Problem('Camera hoặc stream không tồn tại / đã archive.',404)
                if time.monotonic()-getattr(self,'last_reconnect_at',-1000)<20:
                    raise Problem('Chờ ít nhất 20 giây giữa các lần reconnect.',409)
                endpoint='/config/paths/get/'+path
                patch='/config/paths/patch/'+path
                old=mtx(endpoint)
                if old.get('name')!=path or not str(old.get('source','')).startswith(('rtsp://','rtsps://')):
                    raise Problem('Chỉ hỗ trợ path RTSP tĩnh, tên chính xác.',409)
                if type(old.get('record')) is not bool or type(old.get('sourceOnDemand')) is not bool:
                    raise Problem('Không xác định được cấu hình ghi hình.',409)
                if old['record']:
                    self.guard()
                    if disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB:
                        raise Problem('Storage không đủ dung lượng an toàn.',409)
                    # The sandboxed backend cannot reliably inspect /proc/PID/root.
                    # No container restart or new bind occurs in this operation.
                    if RUNTIME=='standalone' and not service_inspect_mtx(self.cfg,verify_bound=False)['State']['Running']:
                        raise Problem('MediaMTX không chạy.',409)
                key='sourceOnDemandCloseAfter'; original=old.get(key)
                if not isinstance(original,str) or not original:
                    raise Problem('MediaMTX không trả về thời gian đóng nguồn.',409)
                # v1.21.4 pathConfCanBeUpdated excludes this field: changing it
                # recreates ONLY this path. Keep source, record, sourceOnDemand
                # intact even if process exits before restoration. Two reloads.
                alternate='11s' if original in ('10s','10.0s') else '10s'
                self.last_reconnect_at=time.monotonic()
                print('Web stream reconnect requested:',path,flush=True)
                first_ok=False; restored=False
                try:
                    mtx(patch,{key:alternate})
                    first_ok=mtx(endpoint).get(key)==alternate
                    if first_ok: time.sleep(1.0)
                except Problem: pass
                finally:
                    restore_at=time.time()
                    try:
                        mtx(patch,{key:original})
                        after=mtx(endpoint)
                        restored=all(after.get(k)==old.get(k) for k in (key,'source','record','sourceOnDemand','name'))
                    except Problem: pass
                if not restored:
                    print('Web stream reconnect result:',path,'restore-unverified',flush=True)
                    raise Problem('Chưa xác nhận cấu hình đã phục hồi; kiểm tra MediaMTX qua SSH. Không tự retry.',503)
                if not first_ok:
                    print('Web stream reconnect result:',path,'reset-unverified',flush=True)
                    raise Problem('Cấu hình đã khôi phục nhưng chưa xác nhận lần reset; kiểm tra log, không tự retry.',503)
            finally: self.mode_lock.release()
            # Do not hold the recording policy lock during camera network wait.
            # On-demand paths may legitimately stay idle until a reader returns.
            deadline=time.monotonic()+(3 if old['sourceOnDemand'] else 15)
            while time.monotonic()<deadline:
                try:
                    st=mtx('/paths/get/'+path)
                    if path_online(st) and epoch(st.get('onlineTime') or st.get('readyTime'))>=restore_at:
                        print('Web stream reconnect result:',path,'online',flush=True)
                        return {'path':path,'state':'online','message':'Đã khôi phục cấu hình và xác nhận phiên RTSP mới online. Kiểm tra HLS/Recording riêng.'}
                except Problem: pass
                time.sleep(.5)
            state='ondemand' if old['sourceOnDemand'] else 'unverified'
            print('Web stream reconnect result:',path,state,flush=True)
            return {'path':path,'state':state,'message':('Cấu hình đã khôi phục; mở Live View để kết nối OnDemand.' if state=='ondemand' else 'Cấu hình đã khôi phục nhưng chưa xác nhận RTSP online; xem log, không tự retry.')}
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
    def camera_details(self,data):
        c=data.get('camera')
        if not isinstance(c,str) or not re.fullmatch(r'cam[0-9]{2}',c): raise Problem('Camera không hợp lệ.')
        with self.lock:
            settings=json.loads(json.dumps(self.settings))
            if c in self.registry:
                e=dict(self.registry[c])
                return {'name':c,'dynamic':True,'label':e.get('label',c.upper()),'channel':e.get('channel','—'),'sd':e.get('sd',''),'hd':e.get('hd',''),'hasHD':bool(e.get('hd')),'archived':bool(e.get('archived')),'managed':settings['modes'].get(c,e.get('mode','OFF')),'keepHDConnected':bool(settings['keepHDConnected'].get(c)),'aspectRatioSD':e.get('aspectRatioSD','inherit'),'aspectRatioHD':e.get('aspectRatioHD','inherit')}
            if c in self.legacy:
                return {'name':c,'dynamic':False,'label':c.upper(),'channel':'—','sd':'','hd':'','hasHD':self.has_hd(c),'archived':False,'managed':settings['modes'].get(c,'YAML'),'keepHDConnected':bool(settings['keepHDConnected'].get(c)),'aspectRatioSD':'inherit','aspectRatioHD':'inherit'}
            raise Problem('Không tìm thấy camera.',404)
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
            with removal_policy(self.state) as eligible:
                if any(not eligible(recording_key(f.parent.name,f.name,info),f.parent.name) for f,info in files):
                    raise Problem('Camera còn clip đang được bảo vệ hoặc chưa đủ bản sao xác minh.',409)
            # No stream is configured, shared cleanup lock held; verify every inode before unlink.
            for f,info in files:
                self.guard(); now=f.lstat()
                if (now.st_dev,now.st_ino,now.st_size,now.st_mtime_ns)!=(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns): raise Problem('File đã thay đổi; dừng xóa, kiểm tra lại.',409)
                f.unlink()
            for folder in folders: folder.rmdir()
            settings=json.loads(json.dumps(self.settings)); settings['modes'].pop(c,None); settings['cameraGiB'].pop(c,None)
            settings['keepHDConnected'].pop(c,None)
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
        with self.mode_lock, self.advanced.archive.lock, self.discovery.lock, self.lock:
            raw=json.dumps({'version':2,'cameras':self.registry,'settings':self.settings,
                            'eventSources':self.events.export(),'portableSettings':export_settings(self)},
                           ensure_ascii=False).encode()
        if len(raw)+44>350000: raise Problem('Cấu hình vượt giới hạn dung lượng gói backup.')
        password=data.get('backupPassword')
        if password in (None,'') and data.get('confirm')=='EXPORT UNENCRYPTED':
            return {'format':'mini-nvr-unencrypted-v1','data':json.loads(raw)}
        encrypted=AESGCM(self.backup_key(password,salt)).encrypt(nonce,raw,b'MiniNVR-config-v1')
        return {'format':'mini-nvr-encrypted-v1','data':base64.b64encode(salt+nonce+encrypted).decode()}
    def import_config(self,data):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        if data.get('confirm')!='RESTORE' or self.legacy: raise Problem('Chỉ restore registry động; cần xác nhận RESTORE.')
        pack=data.get('backup'); password=data.get('backupPassword')
        if not isinstance(pack,dict): raise Problem('Định dạng backup không hợp lệ.')
        kind=pack.get('format')
        payload=pack.get('data')
        if kind=='mini-nvr-unencrypted-v1' and isinstance(payload,dict):
            obj=payload
            if len(json.dumps(obj,ensure_ascii=False).encode())+44>350000:
                raise Problem('Cấu hình vượt giới hạn dung lượng gói backup.')
        elif kind=='mini-nvr-encrypted-v1' and isinstance(payload,str):
            try:
                blob=base64.b64decode(payload,validate=True)
                if not 44<=len(blob)<=350000: raise ValueError()
                obj=json.loads(AESGCM(self.backup_key(password,blob[:16])).decrypt(blob[16:28],blob[28:],b'MiniNVR-config-v1'))
            except Exception: raise Problem('Không giải mã được backup; sai mật khẩu hoặc file bị thay đổi.') from None
        else:
            raise Problem('Định dạng backup không hợp lệ.')
        if not isinstance(obj,dict) or obj.get('version') not in (1,2) or not isinstance(obj.get('cameras'),dict) or not isinstance(obj.get('settings'),dict): raise Problem('Nội dung backup không hợp lệ.')
        imported=obj['cameras']; cfg=obj['settings']; clean={}; modes={}; quotas={}
        if not isinstance(cfg.get('modes'),dict) or not isinstance(cfg.get('cameraGiB'),dict): raise Problem('Thiếu recording mode hoặc quota.')
        keep_hd=cfg.get('keepHDConnected',{})
        if not isinstance(keep_hd,dict) or any(c not in imported or type(value) is not bool for c,value in keep_hd.items()):
            raise Problem('Invalid HD connection preference.')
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
        with self.mode_lock, self.advanced.archive.lock, self.discovery.lock, self.lock:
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
            if 'keepHDConnected' in cfg:
                for c,e in clean.items():
                    settings['keepHDConnected'].pop(c,None)
                    if e['hd'] and keep_hd.get(c) is True: settings['keepHDConnected'][c]=True
            registry={**self.registry,**clean}
            prepared=self.events.prepare_import(obj.get('eventSources',[]),registry)
            files, portable_result = {}, {}
            if obj['version']==2:
                try:
                    files, portable_result=prepare_settings(self,obj.get('portableSettings'),registry)
                except (KeyError,TypeError,ValueError) as error:
                    raise Problem('Cấu hình tích hợp trong backup không hợp lệ.') from error
            restored_archives=files.get(self.advanced.path,{}).get('archives',{}) if portable_result.get('archiveDestinationsRestored') else {}
            required=any(target.get('required') for target in restored_archives.values())
            with self.cleanup_lock() if required else contextlib.nullcontext():
                if required:
                    try:
                        self.require_native_deletion_disabled()
                    except ValueError as error:
                        raise Problem('Chuẩn bị retention MediaMTX trên host đích trước khi restore đích sao lưu bắt buộc.',409) from error
                self.persist_registry(registry,settings)
                event_result=self.events.restore(prepared)
                for path, value in files.items():
                    atomic_json(path,value)
        with self.mode_lock: return {**self.sync_result(),'count':len(clean),**event_result,**portable_result}
    def viewer_password_editable(self):
        return bool(self.cfg.get('_configFile')) if RUNTIME == 'standalone' else self.cfg.get('directWeb') is True

    def change_viewer_password(self,data):
        from nvr_features.viewer_auth import update_container, update_standalone, viewer_hash
        if not self.viewer_password_editable():
            raise Problem('Viewer riêng chỉ dùng khi bật truy cập trực tiếp.',409)
        password = data.get('newPassword')
        if not isinstance(password,str) or any(char in password for char in '\r\n\0') or len(password.encode())>72:
            raise Problem('Mật khẩu Viewer phải nằm trên một dòng và không quá 72 byte.')
        if RUNTIME == 'homeassistant' and not password:
            raise Problem('Cần mật khẩu Viewer khi bật truy cập trực tiếp trên Home Assistant.')
        try:
            with open(SERVICE_MAINT_LOCK,'a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                if service_job(self.cfg).get('state') in ('queued','running','unknown'):
                    raise Problem('Đang có tác vụ bảo trì. Thử lại sau.',409)
                entry = viewer_hash(password)
                if RUNTIME == 'standalone':
                    web = Path(self.cfg['_configFile']).resolve().parent.parent / 'webui'
                    update_standalone(web,entry,not password,service_cmd)
                else:
                    update_container(Path(self.cfg['state']),entry)
        except BlockingIOError:
            raise Problem('Đang có tác vụ bảo trì. Thử lại sau.',409) from None
        except (OSError,ValueError,subprocess.SubprocessError):
            raise Problem('Không lưu được mật khẩu Viewer.',503) from None
        return {'ok':True}

    def change_password(self,data):
        new=data.get('newPassword'); path=self.cfg.get('_configFile')
        if data.get('confirm')!='CHANGE' or not isinstance(new,str) or not 1<=len(new)<=256 or not path: raise Problem('Cần mật khẩu mới từ 1 đến 256 ký tự và xác nhận CHANGE.')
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
    @staticmethod
    def _stream_rate(rows,path,now):
        stream_rows=[r for r in rows if r['path']==path and r['playable'] and r['duration']>0]
        if not stream_rows: return None
        for window,min_count,min_sec in ((1800,2,60),(21600,2,60),(86400,1,30)):
            sample=[r for r in stream_rows if r['start']>=now-window]
            seconds=sum(r['duration'] for r in sample)
            if len(sample)>=min_count and seconds>=min_sec:
                return sum(r['allocated'] for r in sample)/seconds
        seconds=sum(r['duration'] for r in stream_rows)
        if seconds>=10:
            return sum(r['allocated'] for r in stream_rows)/seconds
        return None
    def forecast(self,rows,conf,cameras,settings,valid):
        now=time.time(); total_rate=0; missing=False; limits=[]; enabled=0
        try: managed_age=recording_age(self.state)
        except (OSError,ValueError,KeyError,TypeError): managed_age=None
        for c in cameras:
            rate=0; unknown=False; caps=[]; active=0; measured=0
            for st in c['streams']:
                if not st['record']: continue
                active+=1; enabled+=1
                sr=self._stream_rate(rows,st['path'],now)
                if sr is None: unknown=True
                else: rate+=sr; measured+=1
                retention=managed_age if managed_age is not None else self.duration_seconds(conf.get(st['path'],{}).get('recordDeleteAfter'))
                if retention: caps.append(retention); limits.append(retention)
            c['bytesPerSecond']=rate if active and measured>0 else (0 if not active else None)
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
        common=budget/total_rate if total_rate>0 else None
        for c in cameras:
            r=c['bytesPerSecond']; q=c['quotaGiB']*GIB; caps=[x for x in (common,c['retentionCapSeconds'],q/r if q and r else None) if x is not None]
            c['estimatedRetentionSeconds']=min(caps) if r and caps else None
            c['untilQuotaSeconds']=max(0,q-c['bytes'])/r if q and r else None
        caps=[x for x in (common,min(limits) if limits else None,*(c['estimatedRetentionSeconds'] for c in cameras)) if x is not None]
        return {'bytesPerSecond':total_rate if enabled and total_rate>0 else (0 if not enabled else None),'estimatedRetentionSeconds':min(caps) if common is not None and caps else None,'untilQuotaSeconds':extra/total_rate if total_rate>0 else None,'historySeconds':max(0,now-min((r['start'] for r in rows),default=now)),'sampleMissing':missing,'enabledStreams':enabled,'safeExtraBytes':extra}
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
    def admin_idle_minutes(self):
        return self.settings['adminIdleMinutes']

    @staticmethod
    def admin_session_valid(deadlines,minutes,now):
        idle,absolute=deadlines
        return absolute>now and (minutes==0 or idle>now)

    def set_admin_idle_minutes(self,data):
        minutes=data.get('minutes')
        if type(minutes) is not int or minutes not in ADMIN_IDLE_OPTIONS:
            raise Problem('Chọn thời gian khóa phiên Admin hợp lệ.')
        with self.lock:
            old_minutes=self.admin_idle_minutes()
            if minutes!=old_minutes:
                settings={**self.settings,'adminIdleMinutes':minutes}
                atomic_json(self.settings_file,settings)
                now=time.monotonic()
                # Keep last activity for surviving sessions when the idle policy changes.
                self.admin_sessions={key:(idle+(minutes-old_minutes)*60,absolute)
                    for key,(idle,absolute) in self.admin_sessions.items()
                    if self.admin_session_valid((idle,absolute),old_minutes,now)}
                self.settings=settings
        return {'idleMinutes':minutes}

    def admin_login(self,data):
        self.check_admin(data)
        token=secrets.token_urlsafe(32); now=time.monotonic(); key=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            minutes=self.admin_idle_minutes()
            self.admin_sessions={k:v for k,v in self.admin_sessions.items() if self.admin_session_valid(v,minutes,now)}
            while len(self.admin_sessions)>=32: self.admin_sessions.pop(next(iter(self.admin_sessions)))
            self.admin_sessions[key]=(now+minutes*60,now+ADMIN_SESSION_SECONDS)
        return token

    def admin_session(self,token,touch=False):
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',token): return False
        key=hashlib.sha256(token.encode()).hexdigest(); now=time.monotonic()
        with self.lock:
            minutes=self.admin_idle_minutes()
            v=self.admin_sessions.get(key)
            if not v or not self.admin_session_valid(v,minutes,now):
                self.admin_sessions.pop(key,None); return False
            if touch: self.admin_sessions[key]=(now+minutes*60,v[1])
            return True
    def admin_logout(self,token):
        if isinstance(token,str):
            with self.lock: self.admin_sessions.pop(hashlib.sha256(token.encode()).hexdigest(),None)
    def storage_ok(self):
        if RUNTIME!='standalone':
            return storage_safe(self.cfg)
        return self.root.is_dir() and not self.root.is_symlink() and self.root.resolve()==self.root and (self.mount==Path('/') or self.mount.is_mount()) and (self.root==self.mount or self.mount in self.root.parents) and self.root.stat().st_dev==self.mount.stat().st_dev
    def guard(self):
        if not self.storage_ok(): raise Problem('Storage không được mount đúng; đã khóa ghi/xóa qua Web UI.',503)
    def require_native_deletion_disabled(self):
        if RUNTIME=='standalone' and recording_age(self.state,check_config=True) is None:
            raise ValueError('Prepare Standalone retention before enabling required backups')
        if not native_deletion_disabled(mtx):
            raise ValueError('Required backup needs MediaMTX native deletion disabled on every path')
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
                    key=recording_key(path,p.name,s)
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
            newest = {}
            for row in rows:
                if row['size'] > 0:
                    newest[row['path']] = max(newest.get(row['path'], 0), row['mtime'])
            self.segment_evidence = (newest, time.monotonic())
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
        valid=self.storage_ok()
        # The quota worker refreshes the same immutable inventory every 30 seconds.
        # A cold start, an explicit invalidation or a stalled worker needs a new sample.
        rows = []
        if valid:
            rows = self.snapshot if self.scan_at and time.monotonic()-self.scan_at < 35 else self.scan()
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
            cameras.append({'name':c,'channel':self.registry.get(c,{}).get('channel',9 if i==7 else i+1),'label':self.registry.get(c,{}).get('label',c.upper()),'dynamic':c in self.registry,'archived':bool(self.registry.get(c,{}).get('archived')),'hasHD':self.has_hd(c),'keepHDConnected':settings['keepHDConnected'].get(c) is True,**display_fields(self.registry.get(c,{})),'streams':streams,'mode':mode,'managed':settings['modes'].get(c),'bytes':sum(x['bytes'] for x in streams),'quotaGiB':settings['cameraGiB'].get(c,0)})
        forecast=self.forecast(rows,conf,cameras,settings,valid) if api and valid else {}
        return {'forecast':forecast,'time':time.time(),'host':socket.gethostname(),'cpu':cpu,'cpuTemperature':cpu_temperature(),'cores':os.cpu_count(),'ram':{'total':mem['MemTotal'],'available':mem['MemAvailable'],'used':mem['MemTotal']-mem['MemAvailable']},'swap':{'total':mem['SwapTotal'],'used':mem['SwapTotal']-mem['SwapFree']},'load':os.getloadavg(),'uptime':float(Path('/proc/uptime').read_text().split()[0]),'rootDisk':disk('/'),'storageDisk':disk(self.root) if valid else None,'storageOK':valid,'storagePath':str(self.root),'hardGiB':self.hard,'settings':settings,'totalBytes':sum(r['allocated'] for r in rows),'fileCount':len(rows),'protectedCount':sum(r['protected'] for r in rows),'api':api,'cameras':cameras,'lastQuota':self.last_quota,'lastMode':self.last_mode,'events':self.events.status(),'archiveStorage':self.advanced.archive.summary,'mqttDiscovery':self.discovery.viewer_status(),'update':self.updater.snapshot()}
    def timeline(self,path,start,end,source='auto'):
        if path not in self.paths or not 0<end-start<=86401: raise Problem('Khoảng thời gian hoặc camera không hợp lệ.')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}',source): raise Problem('Invalid recording source')
        records={}
        if source in ('auto','local') and (self.storage_ok() or source=='local'):
            records={r['id']:{'id':r['id'],'start':r['start'],'duration':r['duration'],'bytes':r['size'],
                               'playable':r['playable'],'protected':r['protected']}
                     for r in self.scan() if r['path']==path and r['start']<end and r['start']+max(r['duration'],1)>start}
        for r in self.advanced.archive.rows(path,start,end,source):
            if r['id'] in records and records[r['id']]['playable']:
                records[r['id']]['copies']=r['copies']
            else:
                records[r['id']]=r
        return sorted(records.values(),key=lambda r:r['start'])
    def recording_calendar(self,path,month,source='auto'):
        if path not in self.paths or not isinstance(month,str) or not re.fullmatch(r'\d{4}-\d{2}',month): raise Problem('Camera hoặc tháng không hợp lệ.')
        try:
            year,mon=map(int,month.split('-')); days=calendar.monthrange(year,mon)[1]
            start=dt.datetime(year,mon,1,tzinfo=TZ).timestamp(); end=start+days*86400
        except (ValueError,OverflowError): raise Problem('Tháng không hợp lệ.')
        result={}
        local=[r for r in self.scan() if r['path']==path] if source in ('auto','local') and (self.storage_ok() or source=='local') else []
        ids={r['id'] for r in local}
        remote=[dict(r,path=path,size=r['bytes']) for r in self.advanced.archive.rows(path,start,end,source) if r['id'] not in ids]
        for r in local+remote:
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
        return self.vod_session(items,min(start,items[0]['start']+max(0,items[0]['duration']-.1)),truncated)
    def vod_session(self,items,start,truncated=False):
        token=secrets.token_urlsafe(18)
        with self.lock:
            self.sessions={k:v for k,v in self.sessions.items() if v['expires']>time.time()}
            while len(self.sessions)>=24: self.sessions.pop(next(iter(self.sessions)))
            self.sessions[token]={'expires':time.time()+3600,'items':items}
        return {'url':f'/nvr/vod/{token}/index.m3u8','segments':items,'seek':max(0,start-items[0]['start']),'videoOnly':items[0]['audio']==('none',),'codec':items[0]['codec'],'truncated':truncated}
    def smart_step(self,data):
        # Read-only. One independently playable segment per step; never mix formats.
        camera=data.get('camera'); start=epoch(data.get('start')); end=epoch(data.get('end')); skip=data.get('skip',True)
        if camera not in self.cams or type(skip) is not bool or not 0<end-start<=3600.001: raise Problem('Camera, khoảng phát hoặc skip không hợp lệ.')
        if not self.smart_lock.acquire(blocking=False): raise Problem('Đang lập phiên Auto khác; thử lại.',409)
        try:
            paths={camera,camera+'hd'} & set(self.paths)
            rows=[r for r in self.scan() if r['path'] in paths and r['playable'] and start-600<r['start']<end]
            rows.sort(key=lambda r:(r['start'],r['path']!=camera+'hd'))
            checked={}; attempts=0; deadline=time.monotonic()+25
            def info(r):
                nonlocal attempts
                if r['id'] not in checked:
                    if attempts>=24 or time.monotonic()>deadline: raise Problem('Giới hạn kiểm tra file Auto; chọn mốc gần hơn.',503)
                    attempts+=1
                    try:
                        # Revalidate inode/mtime even when duration is cached; cleanup can race.
                        with self.open_record(r): pass
                        checked[r['id']]=self.probe(r)
                    except Problem as ex:
                        if ex.code not in (404,409,422): raise
                        checked[r['id']]=None
                return checked[r['id']]
            def covering(t):
                for path in (camera+'hd',camera):
                    nearest=True
                    for r in reversed(rows):
                        if r['path']!=path or not t-600<r['start']<=t: continue
                        # Probe plausible candidates; cached exact duration wins over the overview estimate.
                        cached=self.probes.get(r['id'])
                        if cached and r['start']+cached[0]<=t:
                            nearest=False; continue
                        if not nearest and not cached and r['start']+max(r['duration'],1)+2<t: continue
                        nearest=False
                        v=info(r)
                        if v and r['start']+v[0]>t: return r,v
                return None
            t=start; chosen=covering(t)
            if not chosen:
                if not skip: return {'gap':True,'done':True}
                for r in rows:
                    if r['start']<=t: continue
                    v=info(r)
                    if v:
                        t=r['start']; chosen=covering(t) or (r,v); break
            if not chosen: return {'done':True,'gap':True}
            r,(dur,codec,audio)=chosen
            stop=min(end,r['start']+dur)
            if r['path']==camera:
                for h in rows:
                    if h['path']==camera+'hd' and t<h['start']<stop and info(h):
                        stop=h['start']; break
            item={'id':r['id'],'start':r['start'],'duration':dur,'codec':codec,'offset':0,'audio':audio_signature(audio),'sourceAudio':audio.get('codec_name') if audio else None}
            p=self.vod_session([item],t)
            return {**p,'done':False,'path':r['path'],'quality':'HD' if r['path']!=camera else 'SD','start':t,'end':stop,'skipped':max(0,t-start),'cut':stop-r['start'],'next':math.ceil(stop*1000)/1000,'fileId':r['id']}
        finally: self.smart_lock.release()
    def manifest(self,token):
        with self.lock: s=self.sessions.get(token)
        if not s or s['expires']<time.time(): raise Problem('Phiên playback đã hết hạn.',404)
        items=s['items']; out=['#EXTM3U','#EXT-X-VERSION:7','#EXT-X-PLAYLIST-TYPE:VOD','#EXT-X-MEDIA-SEQUENCE:0',f'#EXT-X-TARGETDURATION:{math.ceil(max(i["duration"] for i in items))}']
        for i,x in enumerate(items):
            if i: out.append('#EXT-X-DISCONTINUITY')
            out.extend([f'#EXT-X-MAP:URI="/nvr/vod/{token}/{x["id"]}/init.mp4"',f'#EXT-X-PROGRAM-DATE-TIME:{iso(x["start"])}',f'#EXTINF:{x["duration"]:.6f},',f'/nvr/vod/{token}/{x["id"]}/media.m4s'])
        playlist='\n'.join(out+['#EXT-X-ENDLIST',''])
        if RUNTIME=='homeassistant':
            playlist=playlist.replace(f'/nvr/vod/{token}/','')
        return playlist.encode()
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
        with removal_policy(self.state) as eligible:
            rows=[row for row in rows if eligible(row['id'],row['path'])]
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
        with removal_policy(self.state) as eligible:
            for r in rows:
                if r['protected'] or not eligible(r['id'],r['path']): continue
                try:
                    with self.open_record(r) as stream:
                        p=self.root/r['path']/r['file']; s=p.lstat()
                        if time.time()-s.st_mtime<180 or not os.path.samestat(s,os.fstat(stream.fileno())) or recording_key(r['path'],r['file'],s)!=r['id']: continue
                        if RUNTIME!='standalone':
                            if not unlink_record(self.cfg,p,s): continue
                        else: p.unlink()
                        count+=1; freed+=r['allocated']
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
            with removal_policy(self.state) as eligible:
                deletable=[r for r in rows if not r['protected'] and eligible(r['id'],r['path'])]
            for c,q in settings['cameraGiB'].items():
                if not q: continue
                used=sum(r['allocated'] for r in rows if r['path'] in (c,c+'hd'))
                for r in deletable:
                    if used<=q*GIB: break
                    if r['path'] in (c,c+'hd'): chosen[r['id']]=r; used-=r['allocated']; total-=r['allocated']
            for r in deletable:
                if total<=settings['totalGiB']*GIB: break
                if r['id'] not in chosen: chosen[r['id']]=r; total-=r['allocated']
            result=self.remove(chosen.values()); remaining=self.scan(True); over=sum(r['allocated'] for r in remaining)>settings['totalGiB']*GIB or any(q and sum(r['allocated'] for r in remaining if r['path'] in (c,c+'hd'))>q*GIB for c,q in settings['cameraGiB'].items())
            self.last_quota=('CẢNH BÁO: vẫn vượt quota (file được bảo vệ). ' if over else 'OK. ')+f'Đã xóa {result["count"]} file.'
            if result['count']: print('Quota cleanup:',result,flush=True)
    def apply_mode(self,c,mode,configured_mode=None):
        if configured_mode is None: configured_mode=self.settings['modes'].get(c,mode)
        actual={p['name']:p for p in (mtx('/config/paths/list?itemsPerPage=100').get('items') or [])}; pair=MODES[mode]; targets=[(p,v) for p,v in zip((c,c+'hd'),pair) if p in self.paths]; previous={}
        if pair[1] and not self.has_hd(c): raise Problem('Camera chưa có Main-stream.',409)
        for p,v in targets:
            if p not in actual: raise Problem('Thiếu path '+p,409)
            previous[p]={'record':bool(actual[p]['record']),'sourceOnDemand':bool(actual[p]['sourceOnDemand'])}
        desired={p:self.recording_path_config(c,p,v,configured_mode) for p,v in targets}
        if any(pair) and any(previous[p]!=desired[p] for p,v in targets):
            self.guard()
            if disk('/')['free']<3*GIB or disk(self.root)['free']<2*GIB: raise Problem('Không đủ dung lượng an toàn để bật ghi hình.',409)
        changed=[]
        try:
            for p,v in sorted(targets,key=lambda x:not x[1]):
                patch={k:v for k,v in desired[p].items() if previous[p].get(k)!=v}
                if patch:
                    changed.append(p); mtx('/config/paths/patch/'+p,patch)
        except Problem:
            for p in reversed(changed):
                try: mtx('/config/paths/patch/'+p,previous[p])
                except Problem: pass
            raise Problem('Apply thất bại; đã thử rollback. Kiểm tra trạng thái thực tế.',503)
        for p,_ in targets:
            self.sync_recording_source(p,desired[p])
    def mode(self,data):
        c=data.get('camera'); mode=data.get('mode')
        if c not in self.cams or mode not in ALL_MODES|{'YAML'} or data.get('confirm')!='APPLY': raise Problem('Mode hoặc xác nhận không hợp lệ.')
        if self.registry.get(c,{}).get('archived'): raise Problem('Camera đã lưu trữ; khôi phục trước khi đổi mode.',409)
        if c in self.registry and mode=='YAML': raise Problem('Camera thêm qua Web phải chọn mode cụ thể.')
        if mode in HD_MODES and data.get('acceptHD') is not True: raise Problem('Cần xác nhận băng thông và dung lượng HD.')
        with self.mode_lock:
            if self.registry.get(c,{}).get('archived'): raise Problem('Camera đã lưu trữ.',409)
            if mode in EVENT_MODES and not self.events.mapped(c): raise Problem('Cấu hình mapping Event Provider cho camera trước.',409)
            if mode in HD_MODES and not self.has_hd(c): raise Problem('Camera chưa có Main-stream.',409)
            if mode!='YAML': self.apply_mode(c,self.events.desired(c,mode),configured_mode=mode)
            else:
                for p in (c,c+'hd'):
                    self.sync_recording_source(p,{'record':False,'sourceOnDemand':True})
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
        except (OSError, subprocess.SubprocessError, ValueError):
            raise Problem('Nguồn RTSP '+path+' chưa sẵn sàng.',503) from None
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
            if self._expire_audio_relay():
                raise Problem('AAC relay đã dừng.',409)
            r['until']=time.monotonic()+60
            return {'ok':True}
    def _expire_audio_relay(self):
        relay = self.audio_relay
        if not relay:
            return False
        exit_code = relay['process'].poll()
        if exit_code is None and relay['until'] > time.monotonic():
            return False
        reason = f'ffmpeg exit={exit_code}' if exit_code is not None else 'keepalive expired'
        print('AAC relay stopped:', relay['path'], reason, flush=True)
        self._audio_close()
        return True
    def audio_worker(self):
        # Clear an orphaned reserved publisher after backend restart.
        with self.audio_lock:
            if not self.audio_relay: self._audio_close()
        while True:
            time.sleep(5)
            with self.audio_lock:
                self._expire_audio_relay()
    def event_worker(self):
        previous={}; checked=0.
        while True:
            try:
                self.events.expire()
                with self.mode_lock:
                    modes={c:self.events.desired(c,m)
                           for c,m in self.settings['modes'].items()
                           if m in EVENT_MODES and not self.registry.get(c,{}).get('archived')}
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
                recover_maintenance_after_boot(self.cfg)
            except Exception as e: self.last_mode=str(e) if isinstance(e,Problem) else 'Mode reconcile error'
            time.sleep(30)

# Read-only administrator diagnostics. Never accept shell commands, paths or unit names.
LOG_SOURCES=('backend','mediamtx','webui','cron','kernel','maintenance')
LOG_LIMIT=96*1024
LOG_LOCK=threading.Lock()
DIAGNOSTICS_LOCK=threading.Lock()
SNAPSHOT_LOCK=threading.Lock()

def camera_snapshot(nvr,path):
    if path not in nvr.paths or nvr.registry.get(path.removesuffix('hd'),{}).get('archived'):
        raise Problem('Camera unavailable',404)
    if not SNAPSHOT_LOCK.acquire(blocking=False): raise Problem('Snapshot busy',429)
    try:
        # A new RTSP reader can join mid-GOP. Accept a clean keyframe after
        # a short preroll instead of encoding a partially concealed startup frame.
        proc=subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-rtsp_transport','tcp',
            '-fflags','+discardcorrupt','-err_detect','explode','-skip_frame','nokey','-threads','1',
            '-i','rtsp://127.0.0.1:8554/'+path,'-ss','1','-map','0:v:0','-frames:v','1',
            '-vf','scale=640:-2','-threads','1','-c:v','mjpeg','-f','image2pipe','-fs','512K','pipe:1'],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10)
        if (proc.returncode or len(proc.stdout)>524288 or
                not proc.stdout.startswith(b'\xff\xd8') or not proc.stdout.endswith(b'\xff\xd9')):
            raise Problem('Snapshot unavailable',503)
        return proc.stdout
    except (OSError,subprocess.TimeoutExpired): raise Problem('Snapshot unavailable',503)
    finally: SNAPSHOT_LOCK.release()
def log_command(source,minutes,lines):
    journal=['/usr/bin/journalctl','--no-pager','-o','short-iso','--since',f'{minutes} minutes ago','-n',str(lines)]
    if source in ('mediamtx','webui'):
        return ['/usr/bin/docker','logs','--timestamps','--since',f'{minutes}m','--tail',str(lines),'mediamtx' if source=='mediamtx' else 'camera-webui']
    if source=='kernel': return journal+['-k']
    return journal+['-u',{'backend':'mini-nvr.service','cron':'cron.service','maintenance':'mini-nvr-web-maintenance-*'}[source]]

def redact_log(raw):
    # Omit entire potentially sensitive lines, including config/auth dumps.
    result=[]
    for line in raw.splitlines():
        line=re.sub(r'[\x00-\x1f\x7f-\x9f]', '?', line)
        if re.search(r'(?i)\b(?:password|passwd|passphrase|secret|token|credential|adminhash|authorization|cookie|api[_-]?key|access[_-]?key|bearer|private[_-]?key)\b|\b(?:CAM\d+|RTSP[^= ]*|MQTT[^= ]*)\s*=',line):
            result.append('[Sensitive log line omitted]');continue
        line=re.sub(r'(?i)\b[a-z][a-z0-9+.-]*://[^\s<>\"\']+', '[URL REDACTED]',line)
        # Avoid exposing unlabelled URL userinfo or long opaque tokens.
        line=re.sub(r'[^\s:]+:[^\s@]+@[^\s]+','[USERINFO REDACTED]',line)
        line=re.sub(r'\b[A-Za-z0-9_=-]{40,}\b','[OPAQUE VALUE REDACTED]',line)
        result.append(line[:2000])
    return '\n'.join(result)

def read_log_command(args,timeout=6,accepted_codes=(0,)):
    import selectors
    out=bytearray(); truncated=False
    try:
        with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env={**os.environ,'LC_ALL':'C','SYSTEMD_COLORS':'0','SYSTEMD_PAGER':'cat'}) as proc:
            deadline=time.monotonic()+timeout
            try:
                with selectors.DefaultSelector() as sel:
                    sel.register(proc.stdout,selectors.EVENT_READ)
                    while True:
                        left=deadline-time.monotonic()
                        if left<=0 or not sel.select(left): raise TimeoutError()
                        chunk=os.read(proc.stdout.fileno(),min(8192,LOG_LIMIT+1-len(out)))
                        if not chunk:break
                        out.extend(chunk)
                        if len(out)>LOG_LIMIT: truncated=True;break
                if truncated:proc.kill()
                code=proc.wait(timeout=max(.1,deadline-time.monotonic()))
            except (TimeoutError,subprocess.TimeoutExpired):
                proc.kill();proc.wait();return {'ok':False,'text':'Log command timed out','truncated':False}
        raw=bytes(out[:LOG_LIMIT]); raw=raw.rpartition(b'\n')[0] if truncated else raw
        return {'ok':code in accepted_codes or truncated,'text':redact_log(raw.decode('utf-8','replace')),'truncated':truncated}
    except OSError:return {'ok':False,'text':'Log command unavailable','truncated':False}

def system_logs(data):
    source=data.get('source','backend');minutes=data.get('minutes',10);lines=data.get('lines',200)
    if not isinstance(source,str) or source not in (*LOG_SOURCES,'all'):raise Problem('Nguồn log không hợp lệ.')
    if type(minutes) is not int or minutes not in (10,60,360,1440) or type(lines) is not int or lines not in (100,200,500):raise Problem('Giới hạn log không hợp lệ.')
    if not LOG_LOCK.acquire(blocking=False):raise Problem('Đang đọc log; thử lại sau.',409)
    try:
        sources=LOG_SOURCES if source=='all' else (source,)
        if RUNTIME!='standalone':
            sections=[]
            for key in sources:
                item=log_sample(key,minutes,lines,LOG_LIMIT)
                sections.append({'source':key,**item,'text':redact_log(item['text'])})
            return {'time':time.time(),'minutes':minutes,'lines':lines,'sections':sections}
        return {'time':time.time(),'minutes':minutes,'lines':lines,'sections':[{'source':key,**read_log_command(log_command(key,minutes,lines))} for key in sources]}
    finally:LOG_LOCK.release()

def quick_diagnostics(cfg, data, nvr=None):
    if data:
        raise Problem('Quick Diagnostics không nhận tham số.')
    if not DIAGNOSTICS_LOCK.acquire(blocking=False):
        raise Problem('Diagnostics đang chạy.',409)
    try:
        if RUNTIME!='standalone':
            from diagnostics import report
            return report(nvr, mtx, cpu_temperature, redact_log)
        base=Path(cfg['_configFile']).resolve().parent.parent
        args=['/bin/bash',str(base/'status.sh'),'--project-dir',str(base),'--stdout-only']
        report=read_log_command(args,timeout=120,accepted_codes=(0,1,2))
        if not report['ok'] or (not report['truncated'] and '===== SUMMARY =====' not in report['text']):
            raise Problem('Quick Diagnostics không hoàn tất. Kiểm tra status.sh từ runtime.',503)
        return report
    finally:
        DIAGNOSTICS_LOCK.release()

class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    server_version='MiniNVR/2.7.3.1'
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
    def serve_archive(self,recording,source,download):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}',source) or source=='local':
            raise Problem('Invalid archive source')
        manager=self.n.advanced.archive
        rows=manager.candidates(recording,source)
        if not rows:
            raise Problem('Archive copy unavailable',404)
        size=rows[0]['size']
        range_header=self.headers.get('Range')
        start,end=0,size-1
        if range_header:
            match=re.fullmatch(r'bytes=(\d{0,18})-(\d{0,18})',range_header)
            if match and (match[1] or match[2]):
                if match[1]:
                    start=int(match[1]); end=min(end,int(match[2])) if match[2] else end
                else:
                    start=max(0,size-int(match[2]))
            else:
                start=size
        if not 0<=start<=end<size:
            self.send_response(416); self.send_header('Content-Range',f'bytes */{size}')
            self.send_header('Content-Length','0'); self.end_headers(); return
        length=end-start+1
        busy=False
        for row in rows:
            if row['size']!=size:
                continue
            with contextlib.ExitStack() as stack:
                try:
                    src=stack.enter_context(manager.media(row,start,min(1,length) if self.command=='HEAD' else length))
                except ArchiveBusy:
                    busy=True
                    continue
                except Exception:
                    # Select another verified copy before committing response headers.
                    continue
                self.send_response(206 if range_header else 200)
                self.send_header('Accept-Ranges','bytes'); self.send_header('Content-Type','video/mp4')
                self.send_header('Content-Length',str(length)); self.send_header('Cache-Control','private, no-store')
                self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-NVR-Source',row['dest'])
                if range_header: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                if download: self.send_header('Content-Disposition',f'attachment; filename="{row["path"]}-{recording}.mp4"')
                if self.command!='HEAD':
                    # A provider may stop mid-stream. Don't let clients reuse this connection.
                    self.send_header('Connection','close')
                self.end_headers()
                if self.command!='HEAD':
                    try:
                        while length:
                            block=src.read(min(256*1024,length))
                            if not block: break
                            self.wfile.write(block); length-=len(block)
                    except Exception:
                        pass  # Provider errors are private and headers were already sent.
                return
        if busy:
            raise Problem('Archive playback is busy; try again shortly.',503)
        raise Problem('Archive copy offline, missing or unreadable',503)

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
    def archive_cookie(self,value='',secure=True):
        age='600' if value else '0'
        return ('Set-Cookie',f'nvr_archive_oauth={value}; Path=/nvr/; HttpOnly; SameSite=Lax; Max-Age={age}'+('; Secure' if secure else ''))
    def finish_drive_oauth(self,state,code,relay_session=None):
        browser=SimpleCookie(self.headers.get('Cookie',''))['nvr_archive_oauth'].value
        self.n.advanced.archive.oauth_finish(state,code,browser,self.n.admin_session,relay_session=relay_session)
    def cookie_header(self,token,clear=False):
        secure='; Secure' if self.headers.get('X-Forwarded-Proto')=='https' else ''
        return ('Set-Cookie',f'nvr_admin={token}; Path=/nvr/; HttpOnly; SameSite=Strict'+secure+('; Max-Age=0' if clear else ''))
    def run_route(self):
        u=urlsplit(self.path); p=u.path; q=parse_qs(u.query); val=lambda k,d=None:q.get(k,[d])[0]
        if self.command in ('GET','HEAD'):
            if p=='/nvr/live-health': return self.send_data({'alive':True})
            if p=='/nvr/live-options':
                try: enabled=mtx('/config/global/get').get('webrtc')
                except Problem: enabled=None
                return self.send_data({'webrtcEnabled':enabled if type(enabled) is bool else None})
            if p=='/nvr/storage-health': return self.send_data({'storageOK':self.n.storage_ok()})
            if p=='/nvr/camera-health':
                online={x['name'] for x in mtx('/paths/list?itemsPerPage=100').get('items',[]) if path_online(x)}
                return self.send_data({'online':{name:name in online for name in self.n.paths}})
            snap=re.fullmatch(r'/nvr/snapshot/(cam[0-9]{2}(?:hd)?)\.jpg',p)
            if snap: return self.send_data(camera_snapshot(self.n,snap[1]),'image/jpeg')
            if p=='/nvr/ready':
                mtx('/paths/list?itemsPerPage=1')
                ready=self.n.storage_ok()
                return self.send_data({'ready':ready,'storageOK':ready},status=200 if ready else 503)
            if p=='/nvr/status': return self.send_data(self.n.status())
            if p=='/nvr/system/version': return self.send_data(self.n.updater.snapshot())
            if p=='/nvr/system/services':
                job = service_job(self.n.cfg)
                try:
                    info = mtx('/info', timeout=1)
                except Problem:
                    info = None
                version = info.get('version') if isinstance(info, dict) else None
                status = job | {
                    'cooldownSeconds': service_cooldown(job),
                    'viewerPasswordEditable': self.n.viewer_password_editable(),
                    'backendVersion': self.n.backend_version if self.n.backend_version != '0.0.0' else None,
                    'mediamtxVersion': version if isinstance(version, str) and re.fullmatch(r'v?[0-9][0-9A-Za-z.+-]{0,63}', version) else None,
                }
                if job.get('state') == 'unknown':
                    status['canAcknowledge'] = True
                return self.send_data(status)
            if p=='/nvr/gallery/settings': return self.send_data(self.n.gallery.settings())
            if p=='/nvr/gallery':
                try:
                    rows=self.n.gallery.rows(val('camera'),epoch(val('start')),epoch(val('end')),val('provider'))
                except ValueError:
                    raise Problem('Select a camera and a time range up to 24 hours')
                return self.send_data({'events':rows,'settings':self.n.gallery.settings()})
            image=re.fullmatch(r'/nvr/gallery/([a-f0-9]{32}\.jpg)',p)
            if image:
                try: return self.send_data(self.n.gallery.image(image[1]),'image/jpeg')
                except OSError: raise Problem('Event snapshot unavailable',404)
            if p=='/nvr/events/history':
                path=val('path'); a=epoch(val('start')); b=epoch(val('end'))
                if path not in self.n.paths or not 0<b-a<=86401: raise Problem('Camera hoặc khoảng thời gian không hợp lệ.')
                cam=path.removesuffix('hd')
                events=self.n.events.intervals(cam,a,b)
                if val('thumbnails')=='1':
                    try: events=self.n.gallery.with_thumbnails(cam,events)
                    except Problem: pass  # A mount change may make thumbnails unavailable.
                return self.send_data(events)
            if p=='/nvr/calendar': return self.send_data(self.n.recording_calendar(val('path'),val('month'),val('source','auto')))
            if p=='/nvr/timeline': return self.send_data(self.n.timeline(val('path'),epoch(val('start')),epoch(val('end')),val('source','auto')))
            if p=='/nvr/archive/storage': return self.send_data({'destinations':self.n.advanced.archive.summary})
            if p=='/nvr/archive/drive-oauth-file' and RUNTIME=='homeassistant':
                relay=Path(__file__).with_name('mini-nvr-drive-oauth.html')
                return self.send_data(relay.read_bytes(),'application/octet-stream',headers=(
                    ('Content-Disposition','attachment; filename="mini-nvr-drive-oauth.html"'),))
            m=re.fullmatch(r'/nvr/archive/file/([0-9a-f]{32})',p)
            if m: return self.serve_archive(m[1],val('source','auto'),val('download')=='1')
            if p=='/nvr/archive/oauth' and self.command=='GET':
                headers=(('Referrer-Policy','no-referrer'),self.archive_cookie())
                try:
                    self.finish_drive_oauth(val('state'),val('code'))
                except Exception:
                    return self.send_data(b'Drive connection failed. Return to Mini NVR and reconnect.','text/plain; charset=utf-8',400,headers)
                return self.send_data(b'Drive connected. Return to Mini NVR and refresh archive settings.','text/plain; charset=utf-8',headers=headers)
            if p=='/nvr/health': return self.send_data({'ok':True,'storageOK':self.n.storage_ok()})
            m=re.fullmatch(r'/nvr/file/([0-9a-f]{32})(/compatible)?',p)
            if m:
                r=self.n.find(m[1]);
                if not r['playable']: raise Problem('File chưa hoàn thành.',409)
                if m[2] or val('compatible')=='1':
                    f=self.n.remux_record(r,'compatible'); return self.serve_file(f,0,os.fstat(f.fileno()).st_size,'video/mp4',r['path']+'_'+r['file'].rsplit('.',1)[0]+'_compatible.mp4')
                return self.serve_file(self.n.open_record(r),0,r['size'],'video/mp4' if r['file'].endswith('.mp4') else 'video/mp2t',r['path']+'_'+r['file'] if val('download')=='1' else None)
            m=re.fullmatch(r'/nvr/vod/([A-Za-z0-9_-]{24})/index\.m3u8',p)
            if m: return self.send_data(self.n.manifest(m[1]),'application/vnd.apple.mpegurl')
            m=re.fullmatch(r'/nvr/vod/([A-Za-z0-9_-]{24})/([0-9a-f]{32})/(init\.mp4|media\.m4s)',p)
            if m:
                f,(base,size)=self.n.vod_file(*m.groups()); return self.serve_file(f,base,size,'video/mp4')
        elif self.command=='POST':
            match=re.fullmatch(r'/nvr/events/webhook/([a-f0-9]{12})',p)
            if match:
                token=self.headers.get('X-NVR-Event-Token','')
                if len(token)>256 or not token:raise Problem('Invalid token',403)
                if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise Problem('JSON required')
                try:
                    size=int(self.headers.get('Content-Length','0'));assert 0<size<=4096
                    data=json.loads(self.rfile.read(size));assert isinstance(data,dict)
                except (ValueError,AssertionError,TypeError):raise Problem('Invalid webhook body')
                return self.send_data(self.n.events.webhook(match[1],token,data))
            data=self.request_body()
            if p=='/nvr/archive/oauth':
                session=self.admin_cookie()
                if not self.headers.get('Origin') or not self.n.admin_session(session):
                    raise Problem('Admin session required',403)
                try:
                    self.finish_drive_oauth(data.get('state'),data.get('code'),session)
                except Exception:
                    raise Problem('Drive connection failed. Return to Mini NVR and reconnect.')
                return self.send_data({'ok':True},headers=(self.archive_cookie(),))
            if p=='/nvr/advanced':
                interactive=data.get('action') not in ('history','archive-settings','archive-estimate')
                if not self.n.admin_session(self.admin_cookie(),interactive):
                    raise Problem('Admin session required',403)
                try:
                    result=self.n.advanced.action(data,self.admin_cookie())
                    cookie=result.pop('_oauthCookie',None)
                    headers=(self.archive_cookie(cookie,result.pop('_oauthSecure')), ) if cookie else ()
                    return self.send_data(result,headers=headers)
                except sqlite3.OperationalError as error:
                    lowered=str(error).lower()
                    if 'locked' in lowered or 'busy' in lowered:
                        print('Advanced SQLite busy:',type(error).__name__,flush=True)
                        raise Problem('Task database is busy (SQLite lock); try again shortly.',503)
                    print('Advanced SQLite query error:',type(error).__name__,flush=True)
                    raise Problem('Task database query failed; check system journal.',500)
                except sqlite3.DatabaseError as error:
                    print('Advanced SQLite error:',type(error).__name__,flush=True)
                    raise Problem('Task database query failed; check system journal.',500)
                except (ValueError,OSError,KeyError) as error:
                    public_errors={
                        DRIVE_INGRESS_ERROR,
                        'Prepare Standalone retention before enabling required backups',
                        'Standalone MediaMTX config changed; verify native deletion before enabling required backup',
                        'Required backup needs MediaMTX native deletion disabled on every path',
                        'Required backup must include both HD and EVENT HD, or neither',
                        'Connect and enable backup before making the destination required',
                        'Cannot remove or narrow an active required backup policy',
                        'Cannot remove a required backup destination',
                        'Preview has expired or destination changed',
                        'Archive destination unavailable',
                        'Destination busy; try again',
                        'Archive playback is active; try again',
                    }
                    message=str(error) if (type(error) is ValueError or isinstance(error,BlockingIOError)) and str(error) in public_errors else 'Operation unavailable. Check destination, mount and private settings.'
                    raise Problem(message,409)
            if p.startswith('/nvr/wizard/') or p=='/nvr/gallery/config':
                if not self.n.admin_session(self.admin_cookie(), True):
                    raise Problem('Admin session required',403)
                try:
                    if p == '/nvr/gallery/config':
                        result = self.n.gallery.configure(data)
                    else:
                        result = self.n.wizard.run(p.rsplit('/', 1)[1], data, self.n, ExternalFeed.soap)
                    return self.send_data(result)
                except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                    raise Problem(str(exc) if type(exc) is ValueError and str(exc) in
                                ('Select a listed LAN interface','Camera profile already registered',
                                 'Preview expired','Camera wizard busy','No usable video profiles') else
                                'Profile or snapshot settings unavailable')
            if p=='/nvr/integration/mqtt':
                if not self.n.admin_session(self.admin_cookie(), 'enabled' in data):
                    raise Problem('Admin session required', 403)
                try:
                    if 'enabled' in data:
                        self.n.discovery.configure(data)
                except ValueError as exc:
                    raise Problem(str(exc))
                return self.send_data(self.n.discovery.public_settings())
            if p=='/nvr/system/diagnostics':
                if not self.n.admin_session(self.admin_cookie(),True): raise Problem('Cần đăng nhập Admin để chạy Diagnostics.',403)
                return self.send_data(quick_diagnostics(self.n.cfg,data,self.n))
            if p=='/nvr/system/logs':
                if not self.n.admin_session(self.admin_cookie()): raise Problem('Cần đăng nhập Admin để xem log.',403)
                return self.send_data(system_logs(data))
            if p=='/nvr/cameras/reconnect':
                if not self.n.admin_session(self.admin_cookie(),True): raise Problem('Cần đăng nhập Admin để reconnect stream.',403)
                return self.send_data(self.n.reconnect_stream(data))
            if p=='/nvr/system/version': return self.send_data(self.n.updater.request_check())
            if p=='/nvr/system/maintenance/acknowledge':
                if not self.n.admin_session(self.admin_cookie(), True):
                    raise Problem('Cần đăng nhập Admin để kiểm tra lại tác vụ bảo trì.', 403)
                return self.send_data(acknowledge_app_maintenance(self.n.cfg, data))
            if p=='/nvr/system/restart':
                if not self.n.admin_session(self.admin_cookie(),True): raise Problem('Cần đăng nhập Admin để restart dịch vụ.',403)
                return self.send_data(queue_service_restart(self.n.cfg,data),status=202)
            if p=='/nvr/auth/login': return self.send_data({'ok':True},headers=[self.cookie_header(self.n.admin_login(data))])
            if p=='/nvr/auth/status':
                return self.send_data({'active':self.n.admin_session(self.admin_cookie()),'idleMinutes':self.n.admin_idle_minutes()})
            if p=='/nvr/auth/activity':
                return self.send_data({'active':self.n.admin_session(self.admin_cookie(),True)})
            if p=='/nvr/auth/idle-timeout':
                if not self.n.admin_session(self.admin_cookie(),True):
                    raise Problem('Cần đăng nhập Admin để đổi thời gian khóa phiên.',403)
                return self.send_data(self.n.set_admin_idle_minutes(data))
            if p=='/nvr/auth/logout':
                self.n.admin_logout(self.admin_cookie()); return self.send_data({'ok':True},headers=[self.cookie_header('',True)])
            if p=='/nvr/audio/start': return self.send_data(self.n.audio_start(data))
            if p=='/nvr/audio/keepalive': return self.send_data(self.n.audio_action(data))
            if p=='/nvr/audio/stop': return self.send_data(self.n.audio_action(data,True))
            if p=='/nvr/smart/step': return self.send_data(self.n.smart_step(data))
            if p=='/nvr/playlist': return self.send_data(self.n.playlist(data.get('path'),epoch(data.get('start')),data.get('minutes')))
            if p=='/nvr/delete/preview': return self.send_data(self.n.delete_plan(data))
            if p in ('/nvr/events/manual','/nvr/events/config','/nvr/events/details','/nvr/delete/commit','/nvr/quotas','/nvr/mode','/nvr/cameras/add','/nvr/cameras/bulk','/nvr/config/display','/nvr/cameras/details','/nvr/cameras/edit','/nvr/cameras/archive','/nvr/cameras/delete','/nvr/cameras/test','/nvr/config/export','/nvr/config/import','/nvr/config/password'):
                if not self.n.admin_session(self.admin_cookie(),True): self.n.check_admin(data)
            if p=='/nvr/delete/commit': return self.send_data(self.n.delete_commit(data))
            if p=='/nvr/quotas': return self.send_data(self.n.quotas(data))
            if p=='/nvr/events/manual':
                with self.n.mode_lock:return self.send_data(self.n.events.trigger_manual(data))
            if p=='/nvr/events/details': return self.send_data(self.n.events.details(data))
            if p=='/nvr/events/config':
                with self.n.mode_lock: return self.send_data(self.n.events.save(data))
            if p=='/nvr/mode': return self.send_data(self.n.mode(data))
            if p=='/nvr/cameras/add': return self.send_data(self.n.add_camera(data))
            if p=='/nvr/cameras/bulk': return self.send_data(self.n.bulk_camera(data))
            if p=='/nvr/config/display': return self.send_data(self.n.set_display(data))
            if p=='/nvr/cameras/details': return self.send_data(self.n.camera_details(data))
            if p=='/nvr/cameras/edit': return self.send_data(self.n.edit_camera(data))
            if p=='/nvr/cameras/archive': return self.send_data(self.n.archive_camera(data))
            if p=='/nvr/cameras/delete': return self.send_data(self.n.delete_camera(data))
            if p=='/nvr/cameras/test': return self.send_data(self.n.test_camera(data))
            if p=='/nvr/config/export': return self.send_data(self.n.export_config(data))
            if p=='/nvr/config/import': return self.send_data(self.n.import_config(data))
            if p=='/nvr/config/viewer-password':
                if not self.n.admin_session(self.admin_cookie(),True):
                    raise Problem('Cần đăng nhập Admin để đổi mật khẩu Viewer.',403)
                return self.send_data(self.n.change_viewer_password(data))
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
    parser=argparse.ArgumentParser(); parser.add_argument('--config',default=str(Path(__file__).resolve().parent.parent/'config/mini-nvr.json')); parser.add_argument('--no-worker',action='store_true'); parser.add_argument('--service-action'); args=parser.parse_args()
    cfg=json.loads(Path(args.config).read_text()); cfg['_configFile']=args.config
    if args.service_action: raise SystemExit(execute_service_job(cfg,args.service_action))
    app=NVR(cfg); server=Server(('127.0.0.1',int(cfg.get('port',8091))),Handler); server.nvr=app
    if not args.no_worker:
        threading.Thread(target=app.advanced.serve,daemon=True).start()
        for kind,lane in (('notify',None),('archive','mounted'),('archive','smb'),('archive','cloud')):
            threading.Thread(target=app.advanced.consumer,args=(kind,lane),daemon=True).start()
        threading.Thread(target=app.gallery.serve,daemon=True).start()
        threading.Thread(target=app.discovery.serve,daemon=True).start()
        threading.Thread(target=app.updater.serve,daemon=True).start()
        threading.Thread(target=app.worker,daemon=True).start()
        threading.Thread(target=app.audio_worker,daemon=True).start()
        threading.Thread(target=app.events.listener,daemon=True).start()
        threading.Thread(target=app.event_worker,daemon=True).start()
    print('Mini NVR listening on loopback',flush=True); server.serve_forever()
