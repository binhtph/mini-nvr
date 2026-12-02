"""Forward sanitized service output and bound crash retries inside the container."""
import json
import subprocess
import sys
import time
import datetime
from collections import deque
from pathlib import Path

from platform_runtime import storage_safe
from server import redact_log

commands = {
    'backend': ['/usr/bin/python3','-u','server.py','--config','/data/config/mini-nvr.json'],
    'mediamtx': ['/usr/local/bin/mediamtx','/run/mini-nvr/mediamtx.yml'],
    'webui': ['/usr/sbin/nginx','-g','daemon off;'],
    'cleanup': ['/usr/bin/python3','-u','scheduler.py'],
}
service = sys.argv[1]
failures = deque()
while True:
    if service=='mediamtx' and not storage_safe(json.loads(Path('/data/config/mini-nvr.json').read_text())):
        raise SystemExit('Storage Guard blocked MediaMTX startup')
    with subprocess.Popen(commands[service],stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as process:
        for raw in iter(lambda: process.stdout.readline(65537), b''):
            stamp=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
            if len(raw)>65536 or not raw.endswith(b'\n'):
                while raw and not raw.endswith(b'\n'):
                    raw=process.stdout.readline(65537)
                print(stamp,'[Long or incomplete log line omitted]',flush=True)
            else:
                print(stamp,redact_log(raw.decode('utf-8','replace').rstrip()),flush=True)
        code=process.wait()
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
