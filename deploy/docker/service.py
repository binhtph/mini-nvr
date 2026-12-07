"""Forward sanitized service output and bound crash retries inside the container."""
import json
import os
import subprocess
import sys
import threading
import time
import datetime
from collections import deque
from pathlib import Path

from platform_runtime import open_recording_root, storage_safe
from server import redact_log

commands = {
    'backend': ['/usr/bin/python3','-u','server.py','--config','/data/config/mini-nvr.json'],
    'mediamtx': ['/usr/local/bin/mediamtx','/run/mini-nvr/mediamtx.yml'],
    'webui': ['/usr/sbin/nginx','-g','daemon off;'],
    'cleanup': ['/usr/bin/python3','-u','scheduler.py'],
}
service = sys.argv[1]
failures = deque()

def watch_recording_mount(process, cfg, done):
    while not done.wait(1):
        if not storage_safe(cfg):
            print('Storage Guard stopped MediaMTX after the selected Media mount became unsafe', flush=True)
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            return

while True:
    cfg = json.loads(Path('/data/config/mini-nvr.json').read_text()) if service == 'mediamtx' else None
    if cfg is not None and not storage_safe(cfg):
        raise SystemExit('Storage Guard blocked MediaMTX startup')
    fd = None
    options = {}
    if cfg is not None:
        env = {key:value for key,value in os.environ.items()
               if not (key.startswith('MTX_') and 'RECORDDELETEAFTER' in key)}
        env['MTX_PATHDEFAULTS_RECORDDELETEAFTER'] = '0s'
        options['env'] = env
    if cfg and cfg.get('haDedicatedMedia'):
        try:
            fd = open_recording_root(cfg)
        except OSError:
            raise SystemExit('Storage Guard blocked MediaMTX startup') from None
        # Retain the recording directory if the named mount disappears during a write.
        env['MTX_PATHDEFAULTS_RECORDPATH'] = f'/proc/self/fd/{fd}/%path/%Y-%m-%d_%H-%M-%S-%f_%z'
        options['pass_fds'] = (fd,)
    try:
        process = subprocess.Popen(commands[service], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **options)
    finally:
        if fd is not None:
            os.close(fd)
    with process:
        done = threading.Event()
        watcher = None
        if cfg and cfg.get('haDedicatedMedia'):
            watcher = threading.Thread(target=watch_recording_mount, args=(process, cfg, done), daemon=True)
            watcher.start()
        for raw in iter(lambda: process.stdout.readline(65537), b''):
            stamp=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
            if len(raw)>65536 or not raw.endswith(b'\n'):
                while raw and not raw.endswith(b'\n'):
                    raw=process.stdout.readline(65537)
                print(stamp,'[Long or incomplete log line omitted]',flush=True)
            else:
                print(stamp,redact_log(raw.decode('utf-8','replace').rstrip()),flush=True)
        code=process.wait()
        done.set()
        if watcher:
            watcher.join()
    if code==0: break
    now=time.monotonic()
    while failures and now-failures[0]>300:
        failures.popleft()
    failures.append(now)
    if len(failures)>=3:
        if service=='cleanup':
            subprocess.run(['supervisorctl','-c','/opt/mini-nvr/supervisord.conf','stop','mediamtx'],timeout=30)
        raise SystemExit('Crash retry budget exhausted')
    time.sleep(2**len(failures))
