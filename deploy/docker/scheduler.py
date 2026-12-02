import fcntl
import subprocess
import time

while True:
    with open('/run/camera-backup.lock', 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            subprocess.run(['python3', 'cleanup.py', '--config', '/data/config/mini-nvr.json'])
    time.sleep(60)
