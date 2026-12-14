"""Encrypted settings transfer between independent, disposable Mini NVR runtimes."""

import base64
import json
from pathlib import Path
import secrets
import tempfile
from unittest.mock import patch

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from server import NVR, Problem, atomic_json


PASSPHRASE = 'Synthetic migration fixture'
DATA = {'backupPassword': PASSPHRASE, 'confirm': 'RESTORE'}
FIXTURE_ADMIN = 'fixture-admin-verifier'


def runtime(root):
    root.mkdir()
    lock = root/'cleanup.lock'
    lock.touch()
    recordings = root/'media'
    recordings.mkdir()
    return NVR({
        'recordings': str(recordings), 'mount': '/', 'hardGiB': 20, 'state': str(root/'config'),
        'cache': str(root/'cache'), 'lock': str(lock), 'adminHash': FIXTURE_ADMIN+root.name, 'fresh': True,
    })


def legacy_backup(nvr):
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    raw = json.dumps({'version': 1, 'cameras': nvr.registry, 'settings': nvr.settings}).encode()
    cipher = AESGCM(nvr.backup_key(PASSPHRASE, salt))
    return {'format':'mini-nvr-encrypted-v1',
            'data':base64.b64encode(salt+nonce+cipher.encrypt(nonce, raw, b'MiniNVR-config-v1')).decode()}


def test_transfer(root):
    source, target, legacy = [runtime(root/name) for name in ('source', 'target', 'legacy')]
    camera = {'label':'Fixture', 'channel':'1', 'sd':'rtsp://camera.example.invalid/sd',
              'hd':'rtsp://camera.example.invalid/hd', 'mode':'SD_EVENT_HD', 'archived':False}
    source.persist_registry({'cam01':camera}, {**source.settings, 'modes':{'cam01':'SD_EVENT_HD'}})
    feed = source.events.make_feed('f'*12,'mqtt')
    feed.cfg = feed.build({'mapping':{'cam01':'fixture/events/motion'},'url':'mqtts://mq.example.invalid',
                           'username':'fixture','password':'fixture-event-password'})
    source.events.feeds['f'*12] = feed
    source.gallery.configure({'enabled':True,'days':9,'mib':64,'delaySeconds':8})
    source.discovery.configure({'enabled':True,'host':'mq.example.invalid','port':8883,'tls':True,
                                'username':'fixture','password':'fixture-discovery-password'})
    common = {'label':'Fixture', 'cameras':['cam01'], 'types':['sd','hd','event_hd'], 'backup_enabled':True}
    with patch('nvr_features.archive_manager.provider_kinds',return_value=['nas','s3','smb','drive']), \
         patch.object(source,'require_native_deletion_disabled'):
        source.advanced.archive.save_target('nas',dict(common,kind='nas',mount='/mnt/fixture',
                                                        source='nas.example.invalid:/fixture',required=True))
        source.advanced.archive.save_target('s3',dict(common,kind='s3',endpoint='https://s3.example.invalid',
                                                       region='fixture',bucket='fixture',accessKey='fixture-access',
                                                       secretKey='fixture-secret',autoCleanup=True,deleteMode='marker'))
        source.advanced.archive.save_target('smb',dict(common,kind='smb',host='smb.example.invalid',
                                                        share='fixture',username='fixture',password='fixture-smb'))
        source.advanced.archive.save_target('drive',dict(common,kind='drive',clientId='fixture.apps.googleusercontent.com',
                                                          clientSecret='fixture-drive-secret',folderId='fixtureFolder',
                                                          redirectUri='https://old.example.invalid/nvr/archive/oauth'))
    config = source.advanced.config()
    config['archives']['legacy-nas'] = {'kind':'nas','mount':'/mnt/old','source':'nas.example.invalid:/old','enabled':True}
    config['archives']['drive'].update(accountId='fixtureAccount',accountName='fixture@example.invalid',
                                     folderName='Fixture folder',disconnected=False)
    config['notifications'] = {'notice':{'kind':'ntfy','url':'https://notify.example.invalid/fixture',
                                        'token':'fixture-notify-token','enabled':True,'types':['event']}}
    config.update(retention=[{'camera':'cam01','type':'sd','days':14}],autoRetention=True)
    atomic_json(source.advanced.path,config)
    store = source.advanced.archive.secrets()
    store[config['archives']['drive']['credentialRef']]['refreshToken'] = 'fixture-refresh'
    atomic_json(source.advanced.archive.secret_file,store)
    (source.root/'recording.mp4').write_bytes(b'Synthetic video stays on the source')

    backup = source.export_config(DATA)
    assert set(backup)=={'format','data'}
    blob = base64.b64decode(backup['data'])
    raw = AESGCM(source.backup_key(PASSPHRASE, blob[:16])).decrypt(blob[16:28], blob[28:], b'MiniNVR-config-v1')
    assert FIXTURE_ADMIN.encode() not in raw and str(source.root).encode() not in raw
    assert b'Synthetic video' not in raw and b'fixture-refresh' not in json.dumps(backup).encode()
    with patch('server.mtx',return_value={'items':[]}), patch('server.disk',return_value={'free':10*1024**3}):
        try:
            target.import_config(dict(DATA,backup=backup,backupPassword='Incorrect fixture password'))
        except Problem as error:
            assert error.code==400
        else:
            raise AssertionError('Accepted an incorrect encryption password')
        assert not target.registry and not target.advanced.path.exists()
        with patch.object(target,'require_native_deletion_disabled',side_effect=ValueError('Fixture guard check')):
            try:
                target.import_config(dict(DATA,backup=backup))
            except Problem as error:
                assert error.code==409
            else:
                raise AssertionError('Required archive restored without native retention protection')
        assert not target.registry and not target.advanced.path.exists()
        with patch.object(target,'require_native_deletion_disabled') as guard:
            info = target.import_config(dict(DATA,backup=backup))
            guard.assert_called_once()
        assert info['archiveDestinationsRestored']==5 and info['mqttDiscoveryRestored']
        assert info['notificationsRestored']==1 and info['retentionRestored']==1 and info['eventGalleryRestored']
        assert info['eventSourcesRestored']==1
        again = target.import_config(dict(DATA,backup=backup))
        assert again['archiveDestinationsSkipped']==5 and again['mqttDiscoverySkipped']
        legacy.import_config(dict(DATA,backup=legacy_backup(source)))
        assert legacy.registry['cam01']['sd']==camera['sd'] and not legacy.advanced.path.exists()
        with legacy.advanced.db() as db:
            legacy.advanced.enqueue(db,'archive','nas',config['archives']['nas'],{},'fixture-job')
        migrated = legacy.import_config(dict(DATA,backup=backup))
        assert migrated['archiveDestinationsSkipped']==5 and not legacy.advanced.config().get('archives')

    assert target.settings['modes']['cam01']=='SD_EVENT_HD'
    installed = target.advanced.config()
    assert installed['archives']['nas']['required'] and not installed['autoRetention']
    assert installed['notifications']['notice']['token']=='fixture-notify-token'
    assert not installed['notifications']['notice']['enabled']
    assert target.discovery.config()==dict(source.discovery.config(),enabled=False)
    assert target.events.feeds['f'*12].cfg==dict(feed.cfg,enabled=False)
    assert target.gallery.settings()==source.gallery.settings()
    assert target.cfg['adminHash']==FIXTURE_ADMIN+'target' and not (target.root/'recording.mp4').exists()
    for name, destination in installed['archives'].items():
        assert not target.advanced.backup_enabled(destination) and not destination.get('autoCleanup')
        with patch('nvr_features.archive_manager.destination',side_effect=lambda cfg:cfg):
            adapter = target.advanced.archive.backend(name,destination)
        if destination.get('managed'):
            original = config['archives'][name]
            assert all(adapter[key]==value for key,value in store[original['credentialRef']].items())
            assert 'credentialRef' not in json.dumps(target.advanced.archive.list_settings())
    with patch('nvr_features.archive_manager.destination',side_effect=lambda cfg:cfg):
        drive = target.advanced.archive.backend('drive',installed['archives']['drive'])
    assert drive['folderId']=='fixtureFolder' and drive['accountId']=='fixtureAccount'
    target.advanced.archive.change_state('s3','archive-resume')
    assert target.advanced.backup_enabled(target.advanced.config()['archives']['s3'])
    target.discovery.configure({'enabled':True})
    assert target.discovery.config()==source.discovery.config()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as path:
        test_transfer(Path(path))
    print('PASS encrypted transfer of archive credentials, MQTT identity, other settings, v1 compatibility and required retention guard (isolated fixture)')
