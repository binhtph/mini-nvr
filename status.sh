#!/usr/bin/env bash
# Mini NVR Diagnostics 1.2
set -u
BASE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit 2
exec python3 -u - "$BASE" "$@" <<'PY'
import argparse, collections, contextlib, datetime as dt, json, os, re, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError

G=2**30; M=2**20
EVENT_MODES={'EVENT_SD','EVENT_HD','SD_EVENT_HD'}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
OPENER=build_opener(ProxyHandler({}),NoRedirect())

def redact(s):
    s=str(s)
    # Do not include raw API responses, config secrets, env or full process arguments.
    s=re.sub(r'(?i)\b(?:https?|rtsps?|wss?|mqtts?)://[^\s<>\"\']+', '[URL REDACTED]', s)
    s=re.sub(r'(?i)(\b(?:authorization|proxy-authorization|x-nvr-event-token|cookie|set-cookie)\s*[:=]\s*)[^\r\n]+',r'\1[REDACTED]',s)
    s=re.sub(r'(?i)([\"\']?\b(?:password|passwd|token|secret|api[_-]?key|adminhash|credential|access[_-]?key)\b[\"\']?\s*[:=]\s*)(?:\"[^\"]*\"|\'[^\']*\'|[^\s,;]+)',r'\1[REDACTED]',s)
    s=re.sub(r'(?i)\b(?:bearer|basic)\s+[A-Za-z0-9+/=._-]{8,}', '[AUTH REDACTED]', s)
    return re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', '?', s)

def timestamp(x):
    try: return dt.datetime.fromtimestamp(float(x)).astimezone().strftime('%Y-%m-%d %H:%M:%S %z') if x else '-'
    except (ValueError,OverflowError,OSError,TypeError): return '-'

def num(v,div=1):
    return f'{v/div:.2f}' if isinstance(v,(float,int)) and not isinstance(v,bool) else '-'

def duration(v):
    if not isinstance(v,(float,int)) or v<0: return '-'
    return f'{int(v)//3600}h {(int(v)%3600)//60}m {int(v)%60}s'

def cmd(args,timeout=12):
    try:
        p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',timeout=timeout,env={**os.environ,'LC_ALL':'C','SYSTEMD_COLORS':'0','SYSTEMD_PAGER':'cat'})
        return p.returncode,p.stdout.strip()
    except FileNotFoundError: return 127,f'{args[0]} not installed'
    except subprocess.TimeoutExpired: return 124,f'{args[0]} timed out after {timeout}s'
    except OSError as e: return 1,f'{args[0]}: {e.strerror}'

def get_json(port,path,timeout=12):
    with OPENER.open(f'http://127.0.0.1:{port}{path}',timeout=timeout) as r:
        return json.load(r)

def http_code(port,path='/'):
    try:
        with OPENER.open(f'http://127.0.0.1:{port}{path}',timeout=5) as r: return r.status
    except HTTPError as e: return e.code
    except Exception: return None

class Report:
    def __init__(self,fp): self.fp=fp; self.count=collections.Counter(); self.issues=[]
    def say(self,s=''):
        s=redact(s)
        print(s,flush=True)
        if self.fp is not None:
            self.fp.write(s+'\n')
            self.fp.flush()
    def section(self,s): self.say('\n===== '+s+' =====')
    def result(self,level,name,detail=''):
        self.count[level]+=1; self.say(f'[{level:5}] {name}'+(f' | {detail}' if detail else ''))
        if level in ('WARN','FAIL'): self.issues.append((level,name,detail))
    def command(self,title,args,timeout=12):
        self.say('-- '+title+' --'); rc,out=cmd(args,timeout)
        if out: self.say(out)
        if rc: self.result('WARN',title,f'command exit={rc}; unavailable or failed')
        return rc,out
    def check(self,ok,name,detail='',bad='FAIL'):
        self.result('PASS' if ok else bad,name,detail)
    def summary(self):
        self.section('SUMMARY')
        self.say(' | '.join(f'{x}={self.count[x]}' for x in ('PASS','WARN','FAIL','SKIP','INFO')))
        for level,name,detail in self.issues: self.say(f'[{level}] {name}: {detail}')
        self.say('OVERALL: '+('FAIL' if self.count['FAIL'] else 'WARN' if self.count['WARN'] else 'PASS'))
        return 2 if self.count['FAIL'] else 1 if self.count['WARN'] else 0

def services(r,base):
    r.section('SERVICES / CONTAINERS / PORTS')
    for unit in ('mini-nvr','cron','docker'):
        rc,out=cmd(['systemctl','is-active',unit]); r.check(rc==0 and out=='active',unit,out)
    props=['ActiveState','SubState','Result','NRestarts','MemoryCurrent','MemoryMax','TasksCurrent','TasksMax','CPUQuotaPerSecUSec','OOMPolicy']
    rc,out=cmd(['systemctl','show','mini-nvr',*sum((['-p',p] for p in props),[])])
    if rc: r.result('WARN','Backend limits',out)
    else:
        r.say(out); d=dict(x.split('=',1) for x in out.splitlines() if '=' in x)
        for cur,limit in [('MemoryCurrent','MemoryMax'),('TasksCurrent','TasksMax')]:
            if d.get(cur,'').isdigit() and d.get(limit,'').isdigit() and int(d[limit])>0 and int(d[cur])>=.85*int(d[limit]): r.result('WARN',cur,'>=85% of limit')
        if d.get('NRestarts','0').isdigit() and int(d['NRestarts'])>0: r.result('WARN','Backend restarts',d['NRestarts']+' since unit start/reset')
    rc,out=r.command('All Docker containers',['docker','ps','-a','--format','{{.Names}}\t{{.Image}}\t{{.Status}}'])
    if rc==0:
        for name in ('mediamtx','camera-webui'):
            rc2,st=cmd(['docker','inspect','-f','{{.State.Status}}|{{.RestartCount}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}',name]); fields=st.split('|')
            r.check(rc2==0 and fields[0]=='running' and fields[-1]!='unhealthy',name,st)
        for line in out.splitlines():
            fields=line.split('\t'); name=fields[0]
            if name in ('unifi-network-application','unifi-db') and len(fields)>2: r.check(fields[2].startswith('Up') and 'unhealthy' not in fields[2],name,fields[2],bad='WARN')
    rc,out=r.command('Failed systemd units (host-wide)',['systemctl','--failed','--no-legend','--plain'])
    if rc==0 and out: r.result('WARN','Failed systemd units','host has failed units; inspect list above')
    r.command('Running systemd services (inventory)',['systemctl','list-units','--type=service','--state=running','--no-legend','--plain'])
    r.command('Docker resource snapshot',['docker','stats','--no-stream','--format','{{.Name}}\tCPU={{.CPUPerc}}\tRAM={{.MemUsage}}\tPIDS={{.PIDs}}'],20)
    for port,name in [(8091,'Backend HTTP'),(8088,'Web UI'),(8554,'RTSP'),(8888,'HLS'),(9996,'Playback'),(9997,'Control API')]:
        try:
            with socket.create_connection(('127.0.0.1',port),timeout=2): pass
            r.result('PASS',f'{name} TCP {port}','listening')
        except OSError: r.result('FAIL',f'{name} TCP {port}','not reachable locally')
    expected=401
    if base:
        try:
            if '    auth_basic off; # mini-nvr: open-viewer' in (base/'webui/nginx.conf').read_text().splitlines():
                expected=200
        except OSError:
            pass
    code=http_code(8088); r.check(code==expected,'Web UI authentication',f'HTTP {code}; expected {expected} without credentials')
    # No request to an actual HLS camera: it could activate a stream.
    try:
        d=get_json(9997,'/v3/paths/list?itemsPerPage=100'); r.result('PASS','MediaMTX runtime API',f"paths={len(d.get('items') or [])}")
    except Exception as e: r.result('FAIL','MediaMTX runtime API',type(e).__name__)
    try:
        d=get_json(8091,'/nvr/health'); r.check(d.get('ok') is True,'Backend health',f"ok={d.get('ok')}"); r.check(d.get('storageOK') is True,'Backend storage health',f"storageOK={d.get('storageOK')}")
    except Exception as e: r.result('FAIL','Backend health',type(e).__name__)

def host(r):
    r.section('HOST / RESOURCE HEALTH')
    for title,args in [('Uptime/load',['uptime']),('Memory',['free','-m']),('CPU / I/O / swap (first vmstat row is since boot)',['vmstat','1','4']),('FFmpeg workers (no command arguments)',['ps','-C','ffmpeg','-o','pid,%cpu,%mem,rss,etime']),('Disk usage',['df','-h','/']),('Block devices',['lsblk','-o','NAME,SIZE,FSTYPE,MOUNTPOINT'])]:
        if title.startswith('FFmpeg'):
            rc,out=cmd(args); r.say('-- '+title+' --'); r.say(out or 'No FFmpeg process'); continue
        r.command(title,args)
    try:
        mem=dict((x.split(':')[0],int(x.split()[1])) for x in Path('/proc/meminfo').read_text().splitlines() if len(x.split())>=2 and x.split()[1].isdigit())
        a=mem['MemAvailable']/1024; r.check(a>=160,'Host available RAM',f'{a:.0f} MiB (warning below 160 MiB)',bad='WARN')
    except (OSError,KeyError,ValueError): r.result('SKIP','Host available RAM','not readable')
    for p in sorted(Path('/sys/class/thermal').glob('thermal_zone*/temp')):
        try:
            t=float(p.read_text().strip())/1000
            if -20<=t<=150: r.result('WARN' if t>=80 else 'INFO',p.parent.name,f'{t:.1f} C (generic warning >=80 C, not board limit)')
        except (OSError,ValueError): pass

def storage(r,base,s):
    r.section('STORAGE / CLEANUP GUARD')
    try:
        d=json.loads((base/'config/storage.json').read_text()); root=Path(d['recordings']); mount=Path(d['mount']); hard=float(d['hardGiB'])
        valid=root.is_dir() and not root.is_symlink() and root.resolve()==root and (mount==Path('/') or mount.is_mount()) and (root==mount or mount in root.parents) and root.stat().st_dev==mount.stat().st_dev
        r.check(valid,'Configured recording mount',f'{root} | mount={mount} | hard quota={hard:g} GiB')
        r.command('Recording filesystem',['findmnt','-T',str(root),'-o','TARGET,SOURCE,FSTYPE,OPTIONS'])
        r.command('Recording disk capacity',['df','-h',str(root)])
        for p,reserve in [(Path('/'),3),(root,2)]:
            free=shutil.disk_usage(p).free/G; r.check(free>=reserve,'Free space '+str(p),f'{free:.2f} GiB; reserve {reserve} GiB')
        rc,pid=cmd(['docker','inspect','-f','{{.State.Pid}}','mediamtx'])
        if rc==0 and pid.isdigit() and int(pid)>0:
            try:
                a,b=root.stat(),Path(f'/proc/{pid}/root/recordings').stat(); r.check((a.st_dev,a.st_ino)==(b.st_dev,b.st_ino),'Actual MediaMTX recording bind','device/inode comparison')
            except PermissionError: r.result('WARN','Actual recording bind','permission denied; run with sudo')
            except OSError: r.result('FAIL','Actual recording bind','path missing/inaccessible')
        else: r.result('FAIL','Actual recording bind','MediaMTX PID unavailable')
    except (OSError,ValueError,KeyError,TypeError) as e: r.result('FAIL','Storage configuration',type(e).__name__)
    cron=Path('/etc/cron.d/camera-backup')
    try:
        lines=[x for x in cron.read_text().splitlines() if x.strip() and not x.lstrip().startswith('#')]
        r.check(any(str(base/'config/storage.json') in x and 'cleanup.py' in x and 'flock' in x for x in lines),'Cleanup cron configuration','expected project + shared lock')
    except OSError: r.result('FAIL','Cleanup cron configuration','not readable/missing')
    rc,out=cmd(['journalctl','-t','camera-backup','--since','5 minutes ago','-n','12','--no-pager','-o','short-iso'])
    if rc: r.result('WARN','Cleanup journal','unavailable')
    else:
        relevant=[x for x in out.splitlines() if re.search(r'Safety guard OK|SAFETY STOP|Removed',x)]
        for x in relevant[-8:]: r.say(x)
        if any('SAFETY STOP' in x for x in relevant): r.result('FAIL','Cleanup guard history','SAFETY STOP in last 5m')
        elif any('Safety guard OK' in x for x in relevant): r.result('PASS','Cleanup guard recent execution','Safety guard OK in last 5m')
        else: r.result('WARN','Cleanup guard recent execution','no confirmation in journal; inspect cron logging')
    if s:
        f=s.get('forecast') or {}; quota=s.get('settings',{}).get('totalGiB'); used=s.get('totalBytes')
        r.say(f'Quota: {num(used,G)} / {num(quota)} GiB | hard={num(s.get("hardGiB"))} GiB | files={s.get("fileCount")} | protected={s.get("protectedCount")}')
        if isinstance(quota,(int,float)) and quota>0 and isinstance(used,(int,float)):
            r.check(used<=quota*G,'Configured recording quota',f'{100*used/(quota*G):.1f}% used (cleanup may be pending)',bad='WARN')
        r.say(f'Write rate={num(f.get("bytesPerSecond"),1024)} KiB/s | retention estimate={duration(f.get("estimatedRetentionSeconds"))} | until quota={duration(f.get("untilQuotaSeconds"))} | history={duration(f.get("historySeconds"))} | sampleMissing={f.get("sampleMissing")}')
        r.say(f'Last quota result: {s.get("lastQuota")} | Last mode result: {s.get("lastMode")}')
        for k in ('lastQuota','lastMode'):
            v=str(s.get(k,''));
            if re.search(r'error|lỗi|cảnh báo|failed|Event reconcile:',v,re.I): r.result('WARN',k,v)

def cameras(r,s):
    r.section('CAMERAS / EVENT SOURCES / RECORDING')
    if not s: r.result('SKIP','Camera diagnostics','status API unavailable'); return []
    r.check(s.get('api') is True,'Backend MediaMTX API',str(s.get('api')))
    r.say(f'Host CPU={s.get("cpu")} % | RAM used={num(s.get("ram",{}).get("used"),M)} MiB | cores={s.get("cores")}')
    es=s.get('events') or {}; ec=es.get('cameras') or {}; sources=es.get('sources') or []
    for x in sources:
        name=f'Event source {x.get("name")} ({x.get("provider")})'
        detail=f'connected={x.get("connected")} | message={x.get("message")} | last message={timestamp(x.get("lastMessage"))}'
        if not x.get('enabled',True): r.result('SKIP',name,'disabled')
        else: r.check(x.get('connected') is True,name,detail,bad='WARN')
        if x.get('provider')=='software': r.say(f'  score={x.get("score")} | workerRSS={x.get("workerRSS")} | workerCPU={x.get("workerCPU")}')
    sources_by_id={x.get('id'):x for x in sources}; paths=[]; cs=s.get('cameras') or []
    if not cs: r.result('WARN','Camera registry','empty or unavailable')
    for c in cs:
        n=c.get('name','?'); mode=c.get('managed'); e=ec.get(n) or {}; h=e.get('health') or {}; active=bool(e.get('active',0)); fallback=bool(e.get('fallback',True)); event=mode in EVENT_MODES
        r.say(f'\n{n.upper()} {c.get("label","")} | mode={mode or "YAML"} | archived={c.get("archived",False)} | quota={c.get("quotaGiB")} GiB')
        if c.get('archived'): r.result('SKIP',n,'archived; not probed'); continue
        if event:
            detail=f'provider={e.get("provider")} channel={e.get("channel")} health={h.get("state","UNKNOWN")} connected={e.get("connected")} phase={e.get("phase")} fallback={fallback}'
            r.check(h.get('state')=='READY' and e.get('connected') is True and not fallback,n+' event',detail,bad='WARN')
            r.say(f'  motion={h.get("motion")} center={h.get("center")} schedule={h.get("schedule")} | checked={timestamp(h.get("checkedAt"))} | last motion={timestamp(e.get("lastMotion"))} | {h.get("reason","")}')
        else: r.result('INFO',n+' event','not required by current recording mode')
        keep_input=event and e.get('provider')=='software' and e.get('mapped') is True and sources_by_id.get(e.get('sourceId'),{}).get('enabled') is True
        desired={'SD':(True,False),'HD':(False,True),'BOTH':(True,True),'OFF':(False,False),'EVENT_SD':(active or fallback,False),'EVENT_HD':(fallback and not active,active),'SD_EVENT_HD':(True,active)}.get(mode)
        for i,x in enumerate(c.get('streams') or []):
            p=x.get('path'); state=x.get('state'); rec=x.get('record'); on=x.get('onDemand'); recent=x.get('recent'); tracks=x.get('tracks') or []
            label='ONDEMAND' if state=='IDLE' and on is True and rec is False else state
            detail=f'state={label} record={rec} onDemand={on} recent={recent} files={x.get("files")} size={num(x.get("bytes"),M)} MiB last={timestamp(x.get("last"))} tracks={", ".join(map(str,tracks)) or "-"}'
            if state in ('UNAVAILABLE','ARCHIVED'):
                if desired and i<len(desired) and desired[i]: r.result('FAIL',p or n,'required stream unavailable')
                else: r.result('SKIP',p or n,detail)
                continue
            if isinstance(p,str) and re.fullmatch(r'cam\d{2}(?:hd)?',p): paths.append(p)
            if rec is None or state=='UNKNOWN': level='WARN'
            elif rec and (not x.get('online') or not recent): level='WARN' # recent threshold is 180s; new event may still be opening
            elif state=='OFFLINE' and not on: level='FAIL'
            elif state=='IDLE' and on and not rec: level='PASS'
            elif state=='ONLINE': level='PASS'
            else: level='WARN'
            if desired is not None and i<len(desired) and rec is not None and rec!=desired[i]: level='WARN'; detail+=' | expected record='+str(desired[i])+' (snapshot may be transitioning)'
            r.result(level,p or n,detail)
            if i==0 and keep_input: r.check(on is False,(p or n)+' detector keepalive','sourceOnDemand must stay False during Software Motion')
            elif mode in {'SD','HD','BOTH','OFF'}|EVENT_MODES and isinstance(rec,bool) and isinstance(on,bool) and on==rec: r.result('WARN',(p or n)+' OnDemand policy','unexpected relationship to record; check mode reconcile')
    r.say(f'Camera registry: {len(cs)} | available non-archived streams to probe: {len(paths)}')
    return paths

def probe(r,paths):
    r.section('DEEP RTSP PROBE (sequential, no recording changes)')
    if not shutil.which('ffprobe'): r.result('WARN','FFprobe','not installed'); return
    if not paths: r.result('SKIP','RTSP probe','no verified camera paths'); return
    for p in paths:
        start=time.monotonic(); args=['ffprobe','-v','error','-rtsp_transport','tcp','-show_entries','stream=codec_type,codec_name,width,height','-of','json',f'rtsp://127.0.0.1:8554/{p}']
        try:
            result=subprocess.run(args,capture_output=True,text=True,errors='replace',timeout=25)
            rc,out,err=result.returncode,result.stdout,result.stderr.strip()
        except subprocess.TimeoutExpired: rc,out,err=124,'','probe timeout after 25s'
        except OSError: rc,out,err=127,'','ffprobe execution failed'
        try:
            streams=json.loads(out).get('streams',[]); v=next(x for x in streams if x.get('codec_type')=='video'); a=next((x for x in streams if x.get('codec_type')=='audio'),{})
            if rc or not v.get('codec_name') or not v.get('width') or not v.get('height'): raise ValueError()
            r.result('PASS',p,f'{v.get("codec_name")} {v.get("width")}x{v.get("height")} audio={a.get("codec_name","none")} elapsed={time.monotonic()-start:.1f}s')
            if err: r.result('WARN',p+' FFprobe stderr',err[-350:])
        except (ValueError,StopIteration,TypeError,AttributeError,KeyError): r.result('FAIL',p,f'RTSP probe failed, rc={rc}, elapsed={time.monotonic()-start:.1f}s; '+(err[-350:] if err else 'no usable video metadata'))
        time.sleep(.3)

def logs(r,minutes):
    r.section(f'RECENT LOGS ({minutes}m; bounded samples, not full history)')
    rc,out=cmd(['docker','logs','--since',f'{minutes}m','--tail','1500','mediamtx'],15)
    if rc: r.result('WARN','MediaMTX logs',out)
    else:
        resets=collections.Counter(); errors=collections.Counter(); warnings=collections.Counter(); interesting=[]
        timestamps=collections.defaultdict(collections.Counter)
        lines=out.splitlines()
        for line in lines:
            m=re.search(r'\[(?:path|muxer) (cam\d{2}(?:hd)?)\]',line); p=m.group(1) if m else '(global)'
            message=line.lower()
            if 'sample timestamp is impossible to handle' in message:
                timestamps[p]['HLS']+=1
            elif 'received too late, discarding' in message:
                timestamps[p]['late']+=1
            elif re.search(r'dts is greater than pts|non.monotonic|timestamp.*(?:error|invalid)',message):
                timestamps[p]['other']+=1
            if 'stopped: path is closing' in line: resets[p]+=1; interesting.append(line)
            elif ' ERR ' in line: errors[p]+=1; interesting.append(line)
            elif ' WAR ' in line: warnings[p]+=1; interesting.append(line)
        dates=[match.group() for line in lines if (match:=re.match(r'\d{4}[-/]\d{2}[-/]\d{2}[ T]\d{2}:\d{2}:\d{2}',line))]
        if dates:
            r.say(f'Sample timestamps: {dates[0]} to {dates[-1]}')
        r.say(f'Path | closing | ERR | WAR | HLS timestamp | recorder late | other timestamp ({len(lines)} lines, limit 1500)')
        for p in sorted(set(resets)|set(errors)|set(warnings)|set(timestamps)):
            counts=timestamps[p]
            r.say(f'{p:12} {resets[p]:5} {errors[p]:5} {warnings[p]:5} {counts["HLS"]:5} {counts["late"]:5} {counts["other"]:5}')
            if counts['HLS'] or counts['other'] or counts['late']>=10:
                r.result('WARN',p+' timestamp','inspect the stream and recordings')
            if resets[p]>=3: r.result('WARN',p+' repeated path closing',f'{resets[p]} in sample; correlate with event/on-demand transitions or upgrade')
            if errors[p]: r.result('WARN',p+' MediaMTX errors',str(errors[p]))
            if warnings[p]: r.result('WARN',p+' MediaMTX warnings',str(warnings[p]))
        if not interesting: r.result('PASS','MediaMTX recent sample','no closing / ERR / WAR found')
        for line in interesting[-40:]: r.say(line)
    for title,args,pattern in [
        ('Backend journal',['journalctl','-u','mini-nvr','--since',f'{minutes} minutes ago','-n','300','--no-pager','-o','short-iso'],r'error|exception|traceback|failed|timeout|oom|stream ended|recording mode|reconcile|killed'),
        ('Kernel journal',['journalctl','-k','--since',f'{minutes} minutes ago','-n','500','--no-pager','-o','short-iso'],r'out of memory|oom.kill|killed process|I/O error|mmc.*(?:error|timeout)|EXT4-fs error|read-only file system'),
        ('Web UI logs',['docker','logs','--since',f'{minutes}m','--tail','150','camera-webui'],r'\[error\]|\[crit\]|\[emerg\]|upstream.*(?:failed|timed out)|\b50[234]\b')]:
        rc,out=cmd(args,15); r.say('-- '+title+' --')
        if rc: r.result('WARN',title,'unavailable: '+out[-200:]); continue
        matches=[x for x in out.splitlines() if re.search(pattern,x,re.I)]
        suspicious=[x for x in matches if not re.search(r'Recording mode:',x,re.I)]
        if suspicious: r.result('WARN',title,f'{len(suspicious)} matching line(s), review sample')
        else: r.result('PASS',title,'no matching errors in bounded sample')
        for x in matches[-25:]: r.say(x)

def runtime_dir(explicit, script_dir):
    if explicit is not None:
        candidate=Path(explicit).resolve()
        return (candidate if (candidate/'.fresh-nvr').is_file() else None), '--project-dir'
    if (script_dir/'.fresh-nvr').is_file():
        return script_dir, 'installed script'
    rc,pid=cmd(['systemctl','show','mini-nvr.service','--property=MainPID','--value'])
    if rc==0 and pid.isdigit() and int(pid)>0:
        try:
            args=Path('/proc',pid,'cmdline').read_bytes().decode().split('\0')
            config=Path(args[args.index('--config')+1])
            root=config.parent.parent
            if config.is_absolute() and config==root/'config/mini-nvr.json' and (root/'.fresh-nvr').is_file():
                return root.resolve(), 'mini-nvr.service'
        except (OSError,ValueError,IndexError):
            pass
    return None, 'unresolved'

def main():
    parser=argparse.ArgumentParser(description='Mini NVR Diagnostics 1.2; report saved in /tmp by default')
    parser.add_argument('--deep',action='store_true',help='probe every configured SD/HD stream sequentially (can activate on-demand connections)')
    parser.add_argument('--since',type=int,default=10,metavar='MINUTES',help='log lookback, 1..1440 (default 10)')
    parser.add_argument('--project-dir',help='installed runtime directory')
    parser.add_argument('--stdout-only',action='store_true',help='print report without saving a file')
    args=parser.parse_args(sys.argv[2:]);
    if not 1<=args.since<=1440: parser.error('--since must be 1..1440')
    base,origin=runtime_dir(args.project_dir,Path(sys.argv[1]))
    if args.project_dir is not None and base is None:
        parser.error('--project-dir must identify an installed runtime (.fresh-nvr)')
    hostid=re.sub(r'[^a-zA-Z0-9._-]','_',socket.gethostname())[:64] or 'host'
    target=contextlib.nullcontext(None) if args.stdout_only else tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',prefix=f'mini-nvr-status-{hostid}-{dt.datetime.now().strftime("%Y%m%d-%H%M%S")}-',suffix='.log',dir='/tmp',delete=False)
    with target as fp:
        r=Report(fp); start=time.monotonic(); r.say('Mini NVR detailed status | Diagnostics 1.2'); r.say(f'Time: {dt.datetime.now().astimezone().isoformat()} | Project: {base} ({origin}) | Mode: {"DEEP" if args.deep else "QUICK"}')
        try:
            if base:
                try: r.say('Mini NVR VERSION: '+(base/'VERSION').read_text().strip())
                except OSError: r.result('WARN','VERSION','not readable')
            else: r.result('WARN','Runtime unknown','specify --project-dir')
            if os.geteuid()!=0: r.result('WARN','Privileges','run with sudo for journal / Docker / live bind checks')
            services(r,base); host(r)
            try:
                s=get_json(8091,'/nvr/status',20)
                if not isinstance(s,dict): raise ValueError()
                if not isinstance(s.get('cameras'),list): raise ValueError()
                r.result('PASS','Backend status API','JSON received')
            except Exception as e: s={}; r.result('FAIL','Backend status API',type(e).__name__)
            if base: storage(r,base,s)
            else: r.result('SKIP','Storage and cron configuration','runtime unknown')
            paths=cameras(r,s)
            # collect evidence before probing on-demand paths to avoid self-induced log noise
            logs(r,args.since)
            if args.deep: probe(r,paths)
            else: r.result('SKIP','Active RTSP probes','use --deep; quick mode does not activate streams')
            r.result('INFO','Playback','TCP listener only; video playback and motion recording need separate functional test')
        except KeyboardInterrupt: r.result('WARN','Interrupted','partial report saved')
        except Exception as e: r.result('FAIL','Unexpected diagnostic error',type(e).__name__+'; partial report saved')
        rc=r.summary(); r.say(f'Elapsed: {time.monotonic()-start:.1f}s')
        if fp: r.say(f'Log saved: {fp.name} (mode 0600)')
        return rc

if __name__=='__main__': sys.exit(main())
PY
