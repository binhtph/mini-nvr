"""Private container runtime adapter, installed beside the shared engine."""
import os
import stat
import datetime
import time
from pathlib import Path

def writable_mount_id(mount, visible_id, table='/proc/self/mountinfo'):
    for line in Path(table).read_text().splitlines():
        fields, filesystem = line.split(' - ', 1)
        parts = fields.split()
        if parts[0] == visible_id and parts[4] == str(mount) and 'rw' in parts[5].split(','):
            fs_type, _, options = filesystem.split()[:3]
            if 'rw' in options.split(',') and fs_type not in {'autofs', 'overlay', 'tmpfs', 'ramfs', 'squashfs'}:
                return parts[0]
    return None


def fd_mount_id(fd):
    for line in Path(f'/proc/self/fdinfo/{fd}').read_text().splitlines():
        if line.startswith('mnt_id:'):
            return line.split()[-1]
    return None


def mount_identity(mount):
    try:
        # The visible mount can be stacked on a Supervisor autofs mount at the same path.
        fd = os.open(mount, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            return writable_mount_id(mount, fd_mount_id(fd))
        finally:
            os.close(fd)
    except OSError:
        return None

def log_sample(source, minutes, lines, limit, folder=Path('/run/mini-nvr')):
    names={'mediamtx':'mediamtx','backend':'backend','webui':'webui','cron':'cleanup','maintenance':'maintenance'}
    if source not in names:
        return {'ok':False,'text':'N/A in this container profile','truncated':False}
    cutoff=time.time()-60*minutes
    try:
        with (folder/(names[source]+'.log')).open('rb') as stream:
            size=stream.seek(0,2)
            stream.seek(max(0,size-limit))
            if size>limit: stream.readline(limit)
            sample=stream.read(limit).decode('utf-8','replace').splitlines()
    except OSError:
        return {'ok':False,'text':'Log not available','truncated':False}
    kept=[]
    for line in sample:
        try: stamp=datetime.datetime.fromisoformat(line.split(' ',1)[0]).timestamp()
        except (ValueError,OverflowError,OSError): continue
        if stamp>=cutoff: kept.append(line)
    return {'ok':True,'text':'\n'.join(kept[-lines:]),'truncated':size>limit or len(kept)>lines}

def storage_safe(cfg):
    try:
        root, mount = Path(cfg['recordings']), Path(cfg['mount'])
        return (mount != Path('/') and bool(cfg['mountID'])
                and cfg['mountID'] == mount_identity(mount)
                and root.resolve(strict=True) == root
                and root.is_dir() and (root == mount or mount in root.parents)
                and root.stat().st_dev == mount.stat().st_dev
                and root.stat().st_ino == cfg['recordingInode']
                and os.access(root, os.W_OK | os.X_OK))
    except (KeyError, OSError, RuntimeError):
        return False


def open_recording_root(cfg):
    if not storage_safe(cfg):
        raise OSError('Unsafe recording root')
    fd = os.open(cfg['recordings'], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if os.fstat(fd).st_ino != cfg['recordingInode'] or fd_mount_id(fd) != cfg['mountID']:
            raise OSError('Recording mount changed')
        return fd
    except (OSError, KeyError):
        os.close(fd)
        raise

def unlink_record(cfg, path, scanned):
    """Anchor deletion to the verified root and camera directory descriptors."""
    root=Path(cfg['recordings'])
    if path.parent.parent!=root or not storage_safe(cfg):
        return False
    flags=os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        root_fd = open_recording_root(cfg) if cfg.get('haDedicatedMedia') else os.open(root, flags)
    except OSError:
        return False
    try:
        if os.fstat(root_fd).st_ino!=cfg['recordingInode']:
            return False
        directory=os.open(path.parent.name,flags,dir_fd=root_fd)
        try:
            current=os.stat(path.name,dir_fd=directory,follow_symlinks=False)
            if current.st_dev!=os.fstat(root_fd).st_dev or not stat.S_ISREG(current.st_mode):
                return False
            def identity(s):
                return s.st_dev,s.st_ino,s.st_mtime_ns,s.st_size
            if identity(current)!=identity(scanned) or not storage_safe(cfg):
                return False
            os.unlink(path.name,dir_fd=directory)
            return True
        finally:
            os.close(directory)
    finally:
        os.close(root_fd)
