"""Exercise harmful paths with a disposable mount, isolated by unshare --mount."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from nvr_features.retention import bind_volume, run
from server import NVR, atomic_json, Problem


def expect_denied(action):
    try:
        action()
    except (ValueError,OSError,Problem):
        return
    raise AssertionError('Unsafe retention accepted')


def exercise(folder):
    mount=folder/'media'
    mount.mkdir()
    lock=folder/'cleanup.lock'
    lock.touch()
    n=SimpleNamespace(root=mount,mount=mount,state=folder,cams=['cam01'],cfg={'lock':str(lock)},
                      events=SimpleNamespace(intervals=lambda *a:[]))
    n.storage_ok=lambda:mount.is_mount()
    n.guard=NVR.guard.__get__(n)
    n.cleanup_lock=NVR.cleanup_lock.__get__(n)
    rules=[{'camera':'cam01','type':'sd','days':1}]
    def populate():
        cam=mount/'cam01'
        cam.mkdir(exist_ok=True)
        for name in ('closed','active'):
            f=cam/name
            f.write_bytes(b'synthetic')
            os.utime(f,(time.time()-200000,time.time()-200000))
    def scan(force):
        records=[]
        for file in (mount/'cam01').iterdir():
            s=file.stat()
            records.append(dict(id=file.name,path='cam01',file=file.name,dev=s.st_dev,inode=s.st_ino,
                mtime=s.st_mtime,mtime_ns=s.st_mtime_ns,start=s.st_mtime,duration=1,allocated=s.st_size,
                size=s.st_size,protected=file.name=='active',playable=True))
        return records
    n.scan=scan
    def overlay():
        subprocess.run(['mount','-t','tmpfs','-o','size=8M','tmpfs',mount],check=True)
    def unmount():
        subprocess.run(['umount',mount],check=True)
    overlay()
    try:
        populate()
        bind_volume(n,atomic_json)
        preview=run(n,rules)
        assert preview['selected']==1 and preview['protected']==1 and preview['removed']==0
        with n.cleanup_lock():
            expect_denied(lambda:run(n,rules,True))
        overlay()
        try:
            populate()
            expect_denied(lambda:run(n,rules,True))
            assert (mount/'cam01/closed').exists()
        finally:
            unmount()
        subprocess.run(['mount','-o','remount,ro',mount],check=True)
        expect_denied(lambda:run(n,rules,True))
        subprocess.run(['mount','-o','remount,rw',mount],check=True)
        assert run(n,rules,True)['removed']==1
        assert (mount/'cam01/active').exists() and not (mount/'cam01/closed').exists()
    finally:
        unmount()
    populate()
    expect_denied(lambda:run(n,rules,True))
    assert (mount/'cam01/closed').exists()
    print('PASS retention dry-run, shared lock, protected clip, replaced/read-only/missing mount')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        exercise(Path(temp))
