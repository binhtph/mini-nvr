"""Deletion regression on disposable files and an optional real MediaMTX binary."""

import argparse
from collections import namedtuple
import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import runpy
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
from urllib.request import urlopen

import server
from nvr_features.archive_catalog import recording_key, storage_identity, store_copy
from nvr_features.local_archive import AGE_FILE, native_config_stamp, native_deletion_disabled, removal_policy
from nvr_features.retention import bind_volume, run as retention


def raises(error, action):
    try:
        action()
    except error:
        return
    raise AssertionError(f'Expected {error.__name__}')


def clip(folder, start):
    path = folder / dt.datetime.fromtimestamp(start, dt.timezone.utc).strftime('%Y-%m-%d_%H-%M-%S-%f_%z.mp4')
    path.write_bytes(b'disposable synthetic video segment')
    os.utime(path, (start + 1, start + 1))
    return path


def record_proof(app, name, row, *, identity=None, deleted=False):
    target = app.advanced.config()['archives'][name]
    with app.advanced.db() as db:
        store_copy(db, {'dest': name, 'endpoint': identity or storage_identity(target)},
                   (row, 'sd', 1, 'h264', 'a' * 64, {'key': 'fixture'}))
        if deleted:
            db.execute("UPDATE archive_copies SET availability='deleted' WHERE dest=? AND recording=?",
                       (name, row['id']))


def cron(app, hard=10):
    """Run actual cleanup file selection/deletion. Stub host commands and free space."""
    config = app.state / 'storage.json'
    server.atomic_json(config, {'recordings': str(app.root), 'mount': '/', 'hardGiB': hard})
    usage = namedtuple('DiskUsage', 'total used free')(20 * server.GIB, server.GIB, 19 * server.GIB)
    with patch.dict(os.environ, {'MINI_NVR_RUNTIME': 'standalone'}), \
         patch.object(sys, 'argv', ['cleanup.py', '--config', str(config)]), \
         patch.object(shutil, 'disk_usage', return_value=usage), \
         patch.object(subprocess, 'check_output', return_value=b'0'), \
         patch.object(subprocess, 'run') as stopped, app.cleanup_lock():
        try:
            runpy.run_path('cleanup.py', run_name='__main__')
        except SystemExit as exit:
            assert exit.code == 1
            stopped.assert_called_once()
            return False
        stopped.assert_not_called()
        return True


def local_checks(root):
    recordings = root / 'recordings'
    folder = recordings / 'cam01'
    folder.mkdir(parents=True)
    (root / 'lock').touch()
    app = server.NVR({'recordings': str(recordings), 'mount': '/', 'hardGiB': 10,
                      'state': str(root / 'config'), 'cache': str(root / 'cache'), 'lock': str(root / 'lock')})
    first = clip(folder, time.time() - 900)
    latest = clip(folder, time.time() - 30)
    row, newest = app.scan(True)
    preview = lambda: app.delete_plan({'camera': 'cam01', 'quality': 'sd', 'method': 'oldest', 'gib': 0.001})
    preexisting_preview = preview()
    assert preexisting_preview['count'] == 1

    cfg = {'kind': 'nas', 'label': 'Fixture', 'mount': '/mnt/fixture', 'source': 'fixture:/export',
           'backup_enabled': True, 'required': True, 'cameras': ['cam01'], 'types': ['sd']}
    manager = app.advanced.archive
    def native_api(endpoint):
        if '/path-defaults/' in endpoint:
            return {'recordDeleteAfter': '0s'}
        return {'pageCount': 1, 'items': [{'recordDeleteAfter': '0s'}]}
    with patch.object(server, 'mtx', side_effect=native_api):
        raises(ValueError, lambda: manager.save_target('', cfg))
        template = b'pathDefaults:\n  recordDeleteAfter: 0s\npaths: {}\n'
        (root / 'mediamtx.yml').write_bytes(template)
        server.atomic_json(app.state / AGE_FILE, native_config_stamp(template, 240))
        nas = manager.save_target('', cfg)['id']
        offsite = manager.save_target('', dict(cfg, source='fixture:/other'))['id']
        raises(ValueError, lambda: manager.save_target(nas, dict(cfg, required=False)))
        raises(ValueError, lambda: manager.save_target(nas, dict(cfg, source='fixture:/replaced')))
        raises(ValueError, lambda: manager.change_state(nas, 'archive-remove'))
        manager.change_state(offsite, 'archive-pause')
        manager.change_state(offsite, 'archive-disconnect')

    destination = app.advanced.config()['archives'][nas]
    with app.advanced.db() as db:
        app.advanced.enqueue_archive(db,nas,destination,row,'sd')
        db.execute("UPDATE jobs SET state='expired' WHERE dest=?",(nas,))
        app.advanced.enqueue_archive(db,nas,destination,row,'sd')
        assert db.execute('SELECT state FROM jobs WHERE dest=?',(nas,)).fetchone()[0]=='queued'

    assert preview()['count'] == 0
    assert app.delete_commit({'confirm': 'DELETE', 'token': preexisting_preview['token']})['count'] == 0
    assert cron(app) and first.exists()
    record_proof(app, nas, row, deleted=True)
    record_proof(app, offsite, row, identity='f' * 64)
    with removal_policy(app.state) as eligible:
        assert not eligible(row['id'], row['path'])
        assert eligible(row['id'], 'cam02') and eligible(row['id'], 'cam01hd')

    app.settings['totalGiB'] = newest['allocated'] / server.GIB
    app.quota_cycle()
    assert first.exists()
    assert not cron(app, hard=newest['allocated'] / server.GIB) and first.exists()
    with patch.object(server, 'mtx', return_value={'items': []}), \
         patch.object(app, 'managed_camera', return_value={'archived': True}), \
         patch.object(server.time, 'time', return_value=time.time() + 181):
        raises(server.Problem, lambda: app.delete_camera({'camera': 'cam01', 'confirm': 'DELETE CAMERA', 'deleteRecordings': True}))
    assert first.exists() and latest.exists()

    app.mount = app.root
    with patch.object(Path, 'is_mount', return_value=True), patch.object(os.path, 'ismount', return_value=True):
        bind_volume(app, server.atomic_json)
        rules = [{'camera': 'cam01', 'type': 'sd', 'days': 0.001}]
        assert retention(app, rules, apply=True)['removed'] == 0
        record_proof(app, offsite, row)
        with app.advanced.pin(row):
            assert retention(app, rules, apply=True)['removed'] == 0
        assert retention(app, rules)['selected'] == 1
    app.mount = Path('/')
    app.quota_cycle()
    assert not first.exists() and latest.exists()

    late = clip(folder, time.time() - 870)
    late_row = app.scan(True)[0]
    record_proof(app,nas,late_row)
    record_proof(app,offsite,late_row)
    assert cron(app) and not late.exists() and latest.exists()

    # Missing or broken verification evidence fails closed under the required scope.
    app.advanced.db_path.unlink()
    with removal_policy(app.state) as eligible:
        assert not eligible(row['id'],row['path'])
    app.advanced.db_path.write_bytes(b'invalid SQLite')
    assert not cron(app)
    print('PASS preview race, quota, age/pressure cron, advanced retention, camera deletion, pause/disconnect, lease and both identity-specific proofs')


def native_checks(root, binary):
    rec = root / 'recordings' / 'cam01'
    rec.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location('prepare', 'prepare-archive-retention.py')
    prepare = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prepare)
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    config = root / 'mediamtx.yml'
    old = f'''api: yes
apiAddress: 127.0.0.1:{port}
rtsp: no
rtmp: no
hls: no
webrtc: no
srt: no
moq: no
pathDefaults:
  recordPath: {rec.parent}/%path/%Y-%m-%d_%H-%M-%S-%f_%z
  recordSegmentDuration: 1s
  recordDeleteAfter: 1s
paths:
  cam01: {{}}
'''.encode()
    new, max_age = prepare.rewrite_native_age(old)
    assert max_age == 1
    raises(ValueError, lambda: prepare.rewrite_native_age(old + b'    recordDeleteAfter: 4s\n'))
    def api(route):
        with urlopen(f'http://127.0.0.1:{port}/v3'+route,timeout=2) as response:
            return json.load(response)
    overridden = new.replace(b'cam01: {}', b'cam01: {recordDeleteAfter: 1s}')
    for source, should_delete in [(old, True), (overridden, True), (new, False), (new, False)]:
        config.write_bytes(source)
        rec.mkdir(parents=True,exist_ok=True)
        recording = clip(rec,time.time()-1200)
        with tempfile.TemporaryFile() as log, subprocess.Popen([binary,str(config)],stdout=log,stderr=subprocess.STDOUT) as process:
            try:
                for _ in range(40):
                    try:
                        ready = native_deletion_disabled(api)
                        break
                    except OSError:
                        if process.poll() is not None:
                            log.seek(0)
                            raise AssertionError(log.read().decode(errors='replace'))
                        time.sleep(.1)
                else:
                    raise AssertionError('MediaMTX API did not start')
                assert ready is not should_delete
                time.sleep(2)
                assert recording.exists() is not should_delete
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(5)
    print('PASS real MediaMTX default and per-path deletion controls, migrated zero age, survives two starts')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mediamtx',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as root:
        local_checks(Path(root))
    if args.mediamtx:
        with tempfile.TemporaryDirectory() as root:
            native_checks(Path(root),str(args.mediamtx.resolve()))
