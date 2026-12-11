"""Update the Viewer Basic Auth file without persisting a plaintext password."""
import grp
import json
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile


PROTECTED = '    auth_basic "Camera Backup";'
OPEN = '    auth_basic off; # mini-nvr: open-viewer'
CONTAINER_AUTH = Path('/etc/nginx/.htpasswd')
VIEWER_OVERRIDE = 'viewer.htpasswd'


def viewer_hash(password):
    result = subprocess.run(
        ['htpasswd', '-niB', 'viewer'], input=password + '\n', text=True,
        capture_output=True, check=True, timeout=8,
    )
    return result.stdout.encode()


def write_hash(path, data, *, live=False):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            if live:
                os.fchown(stream.fileno(), -1, grp.getgrnam('www-data').gr_gid)
                os.fchmod(stream.fileno(), 0o640)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)


def update_container(state, entry):
    override = state / VIEWER_OVERRIDE
    previous = override.read_bytes() if override.exists() else None
    write_hash(override, entry)
    try:
        write_hash(CONTAINER_AUTH, entry, live=True)
    except OSError:
        if previous is None:
            override.unlink(missing_ok=True)
        else:
            write_hash(override, previous)
        raise


def write_bind(path, data):
    # Existing Standalone installs bind the file inode into the Nginx container.
    with path.open('r+b') as stream:
        stream.write(data)
        stream.truncate()
        stream.flush()
        os.fsync(stream.fileno())


def update_standalone(web, entry, open_viewer, run):
    auth, config = web / '.htpasswd', web / 'nginx.conf'
    docker = ['/usr/bin/docker']
    mounts = json.loads(run(docker + ['inspect', '--format', '{{json .Mounts}}', 'camera-webui']))
    mounted = {(row['Source'], row['Destination']) for row in mounts if row.get('Type') == 'bind'}
    required = {(str(auth), '/etc/nginx/.htpasswd'), (str(config), '/etc/nginx/conf.d/default.conf')}
    if not required <= mounted or any(path.is_symlink() for path in (auth, config)):
        raise ValueError('Unexpected Web UI mounts')
    original_config = config.read_bytes()
    lines = original_config.decode().splitlines(keepends=True)
    index, = [i for i, line in enumerate(lines) if line.rstrip('\r\n') in (PROTECTED, OPEN)]
    current = lines[index].rstrip('\r\n')
    desired = OPEN if open_viewer else PROTECTED
    original_auth = auth.read_bytes()
    nginx = docker + ['exec', 'camera-webui', 'nginx']
    try:
        write_bind(auth, entry)
        if desired != current:
            lines[index] = lines[index].replace(current, desired, 1)
            write_bind(config, ''.join(lines).encode())
            run(nginx + ['-t'])
            run(nginx + ['-s', 'reload'])
    except (OSError, subprocess.SubprocessError):
        write_bind(auth, original_auth)
        if desired != current:
            write_bind(config, original_config)
            run(nginx + ['-s', 'reload'])
        raise
