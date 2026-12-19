#!/usr/bin/env python3
"""Move a Standalone runtime's standard MediaMTX age limit into Mini NVR cleanup."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from nvr_features.local_archive import AGE_FILE, age_seconds, native_config_stamp, recording_age


def rewrite_native_age(config):
    text = config.decode('utf-8')
    # Only migrate the supported generated layout. A custom YAML can have independent
    # per-path limits or aliases. Preserve it for manual review if the layout differs.
    match = re.search(r'^pathDefaults:[^\S\n]*\n((?:[ \t][^\n]*\n|\n)*)', text, re.M)
    if not match or text.count('recordDeleteAfter') != 1:
        raise ValueError('Expected one recordDeleteAfter in the standard pathDefaults section')
    age = re.search(r'^  recordDeleteAfter:[ \t]*(\d{1,9}[hms])[ \t]*(?:#.*)?$', match[1], re.M)
    if not age:
        raise ValueError('Unsupported native recording age setting')
    start = match.start(1) + age.start(1)
    end = match.start(1) + age.end(1)
    return (text[:start] + '0s' + text[end:]).encode('utf-8'), age_seconds(age[1])


def docker_args(service, config):
    if (service.get('container_name') != 'mediamtx' or not re.fullmatch(
            r'(?:bluenviron/mediamtx:\d+\.\d+\.\d+|ghcr\.io/binhtph/mini-nvr:mediamtx-\d+\.\d+\.\d+-nvr\.\d+)',
            service.get('image', ''))
            or service.get('entrypoint') or service.get('command')):
        raise ValueError('Expected the standard Mini NVR MediaMTX service')
    mounts = [v for v in service.get('volumes', []) if isinstance(v, dict) and v.get('target') == '/mediamtx.yml']
    if len(mounts) != 1 or mounts[0].get('source') != str(config) or mounts[0].get('read_only') is not True:
        raise ValueError('MediaMTX must use this runtime configuration as a read-only bind')
    if service.get('env_file') or any('RECORDDELETEAFTER' in key.upper() for key in (service.get('environment') or {})):
        raise ValueError('Remove MediaMTX age overrides from the effective Compose configuration')


def save(path, content):
    output = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    name = output.name
    try:
        with output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.replace(name,path)
        parent = os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    finally:
        Path(name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-dir', required=True, type=Path)
    parser.add_argument('--apply', action='store_true', help='Apply while the Standalone MediaMTX container is stopped')
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise ValueError('Run as root on the Standalone host')
    base = args.project_dir.resolve(strict=True)
    state = base / 'config'
    config = base / 'mediamtx.yml'
    if not (state / 'storage.json').is_file() or not (base / 'docker-compose.yml').is_file() or not config.is_file() or config.is_symlink():
        raise ValueError('Expected an installed Standalone runtime')
    if any(path.is_symlink() or path.stat().st_uid != 0 or path.stat().st_mode & 0o022 for path in (base,state,config)):
        raise ValueError('Standalone configuration must be root-managed')
    compose = json.loads(subprocess.check_output(['docker','compose','config','--format','json'],cwd=base,stderr=subprocess.DEVNULL))
    docker_args(compose['services']['mediamtx'], config)
    old = config.read_bytes()
    new, age = rewrite_native_age(old)
    if not age:
        age = recording_age(state) or 0
    if not args.apply:
        print(f'Dry run: Mini NVR cleanup would enforce local age {age}s; MediaMTX native age would be 0s.')
        return
    with open('/run/mini-nvr-maintenance.lock','a') as maintenance, open('/run/camera-backup.lock','a') as cleanup:
        for lock in (maintenance,cleanup):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        live = subprocess.check_output(['docker','ps','--filter','name=^/mediamtx$','--quiet'])
        if live.strip() or config.read_bytes() != old:
            raise ValueError('Stop the verified Standalone MediaMTX service and retry')
        backups = base / 'backups'
        directory = Path(tempfile.mkdtemp(prefix='archive-retention-',dir=backups))
        save(directory/'mediamtx.yml',old)
        marker = state / AGE_FILE
        if marker.is_file():
            save(directory/AGE_FILE,marker.read_bytes())
        save(config,new)
        save(marker,(json.dumps(native_config_stamp(new,age))+'\n').encode())
    print(f'Prepared local age {age}s. Previous configuration: {directory}')
    print('Recreate the Standalone MediaMTX service before enabling required backup.')


if __name__ == '__main__':
    try:
        main()
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
        sys.exit(str(error) if type(error) is ValueError else 'Could not prepare Standalone archive retention')
