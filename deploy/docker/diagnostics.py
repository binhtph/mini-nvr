"""One-shot container diagnostics. Never dump process arguments or environment."""
import os
import platform
import shutil
import time
from pathlib import Path

from platform_runtime import log_sample, storage_safe

def value(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return 'N/A'

def report(nvr, get_paths, temperature, redact):
    cfg=nvr.cfg
    safe=storage_safe(cfg)
    version=value(Path(__file__).with_name('VERSION'))
    lines=[f'Mini NVR {version} | Diagnostics 1.2 | {os.environ["MINI_NVR_RUNTIME"]}',
           f'Container hostname: {platform.node()} | Architecture: {platform.machine()} | Kernel: {platform.release()}',
           'Backend: responding', f'Storage Guard: {"OK" if safe else "UNSAFE"}',
           f'Quota: {nvr.settings["totalGiB"]} GiB | Hard cap: {nvr.hard} GiB']
    try:
        raw=Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()
        age=float(Path('/proc/uptime').read_text().split()[0])-int(raw[19])/os.sysconf('SC_CLK_TCK')
        lines.append(f'Backend uptime: {age:.0f}s')
    except (OSError,ValueError,IndexError):
        lines.append('Backend uptime: N/A')
    workers=sum(1 for path in Path('/proc').glob('[0-9]*/comm') if value(path)=='ffmpeg')
    lines.append(f'FFmpeg processes in container PID namespace: {workers}')
    lines.append(f'Host load average: {os.getloadavg()} | Backend CPU seconds: {time.process_time():.2f}')
    lines.append('Container cgroup v2 CPU counters: '+value('/sys/fs/cgroup/cpu.stat').replace('\n',', '))
    lines.append('Container cgroup v2 memory bytes: '+value('/sys/fs/cgroup/memory.current')+' / '+value('/sys/fs/cgroup/memory.max'))
    lines.append('Host memory: '+', '.join(x for x in value('/proc/meminfo').splitlines() if x.startswith(('MemTotal:','MemAvailable:'))))
    lines.append(f'CPU/SoC sensor: {temperature() or "N/A"}')
    if safe:
        try: lines.append(f'Recording filesystem free: {shutil.disk_usage(nvr.root).free/2**30:.2f} GiB')
        except OSError: lines.append('Recording filesystem free: unavailable')
    else:
        lines.append(f'Recording storage blocked: {nvr.root} is missing, read-only, or failed mount verification. Recording and cleanup require the configured mount.')
    try:
        online={item['name']:bool(item.get('online',item.get('ready',False))) for item in get_paths('/paths/list?itemsPerPage=100').get('items',[])}
        configs={item['name']:item for item in get_paths('/config/paths/list?itemsPerPage=100').get('items',[])}
        lines.append('MediaMTX Control API: OK')
        for name in nvr.paths:
            conf=configs.get(name)
            state='ONLINE' if online.get(name) else 'UNKNOWN' if conf is None else 'ONDEMAND' if conf.get('sourceOnDemand') and not conf.get('record') else 'OFFLINE'
            lines.append(f'{name}: {state}')
    except Exception:
        lines.append('MediaMTX Control API: unavailable | Camera state: UNKNOWN')
    for source in nvr.events.status().get('sources',[]):
        lines.append(f'Event provider {source.get("provider")}: enabled={source.get("enabled")} connected={source.get("connected")}')
    for source in ('mediamtx','backend','cron'):
        sample=log_sample(source,10,100,32768)
        lines.append(f'Recent {source}, last 10 min: '+('bounded sample' if sample['ok'] else 'N/A'))
        if not sample['ok']: continue
        entries=sample['text'].splitlines()
        if source=='mediamtx':
            for label,pattern in [('HLS timestamp','sample timestamp is impossible'),('recorder late','received too late'),('DTS/PTS','dts is greater than pts')]:
                lines.append(f'{label}: {sum(pattern in line.lower() for line in entries)}')
        lines.extend(entries[-10:])
    return {'ok':True,'text':redact('\n'.join(lines)),'truncated':False}
