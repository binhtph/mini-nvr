"""Portable settings stored inside the encrypted Web UI backup."""

import re
from uuid import uuid4

from .advanced import revised_config
from .archive_catalog import DESTINATION_ID, SECRET_FIELDS
from .archive_manager import COMMON, CONFIG_FIELDS, validate_target


def export_settings(nvr):
    operations = nvr.advanced.config()
    archives = operations.get('archives', {})
    store = nvr.advanced.archive.secrets()
    destinations = {
        name: {key: value for key, value in target.items() if key != 'credentialRef'}
        for name, target in archives.items()
    }
    return {
        'archives': destinations,
        'archiveCredentials': {
            name: store.get(target.get('credentialRef'), {})
            for name, target in archives.items() if target.get('managed')
        },
        'notifications': operations.get('notifications', {}),
        'retention': operations.get('retention', []),
        'mqttDiscovery': nvr.discovery.config(),
        'eventGallery': nvr.gallery.settings() if nvr.gallery.config.exists() else {},
    }


def prepare_archives(archives, credentials, cameras, store):
    if not isinstance(archives, dict) or not isinstance(credentials, dict) or len(archives)>16:
        raise ValueError('Invalid backup destinations')
    targets = {}
    for name, target in archives.items():
        if not DESTINATION_ID.fullmatch(name) or not isinstance(target, dict):
            raise ValueError('Invalid backup destination')
        if not target.get('managed'):
            targets.update(revised_config(
                {'archives': {name: dict(target, enabled=False)}}, {}, cameras)['archives'])
            continue
        kind = target.get('kind')
        if kind not in CONFIG_FIELDS:
            raise ValueError('Invalid archive provider')
        fields = COMMON | CONFIG_FIELDS[kind]
        draft = validate_target({key: target[key] for key in fields if key in target}, cameras)
        private = credentials.get(name, {})
        allowed = CONFIG_FIELDS[kind] & SECRET_FIELDS
        if kind == 'drive':
            allowed = allowed | {'refreshToken'}
        if not isinstance(private, dict) or set(private)-allowed or any(
                not isinstance(value, str) or len(value)>8192 or value=='••••' for value in private.values()):
            raise ValueError('Invalid destination credentials')
        required = {'drive': ('clientSecret',), 's3': ('accessKey', 'secretKey'), 'smb': ('password',), 'nas': ()}
        if any(not private.get(field) for field in required[kind]):
            raise ValueError('Destination credentials are missing')
        for key in allowed:
            draft.pop(key, None)
        reference = uuid4().hex
        store[reference] = private
        draft.update(managed=True, enabled=True, backup_enabled=False, autoCleanup=False,
                     disconnected=bool(target.get('disconnected')), credentialRef=reference)
        if kind == 'drive':
            for key in ('accountId', 'accountName', 'folderName'):
                value = target.get(key, '')
                if not isinstance(value, str) or len(value)>2048 or any(ord(c)<32 for c in value):
                    raise ValueError('Invalid saved Drive account or folder')
                draft[key] = value
            if not private.get('refreshToken'):
                draft['disconnected'] = True
        targets[name] = draft
    return targets


def prepare_settings(nvr, payload, cameras):
    fields = {'archives', 'archiveCredentials', 'notifications', 'retention', 'mqttDiscovery', 'eventGallery'}
    if not isinstance(payload, dict) or set(payload)!=fields:
        raise ValueError('Invalid portable settings')
    operations = nvr.advanced.config()
    files = {}
    result = {}
    store = {}
    targets = prepare_archives(payload['archives'], payload['archiveCredentials'], cameras, store)
    existing_archives = bool(operations.get('archives'))
    if targets and not existing_archives and nvr.advanced.db_path.is_file():
        # Avoid reviving queued work or associating old catalog rows with imported IDs.
        with nvr.advanced.db() as db:
            existing_archives = bool(db.execute("SELECT 1 FROM jobs WHERE kind LIKE 'archive%' LIMIT 1").fetchone() or
                                     db.execute('SELECT 1 FROM archive_copies LIMIT 1').fetchone())
    if not existing_archives and targets:
        operations['archives'] = targets
        files[nvr.advanced.archive.secret_file] = store
        files[nvr.advanced.path] = operations
        result['archiveDestinationsRestored'] = len(targets)
    else:
        result['archiveDestinationsSkipped'] = len(targets)

    settings = revised_config({key: payload[key] for key in ('notifications', 'retention')}, {}, cameras)
    for key in ('notifications', 'retention'):
        items = settings[key]
        if items and not operations.get(key):
            if key == 'notifications':
                items = {name: dict(target, enabled=False) for name, target in items.items()}
            else:
                operations['autoRetention'] = False
            operations[key] = items
            files[nvr.advanced.path] = operations
            result[key+'Restored'] = len(items)
        else:
            result[key+'Skipped'] = len(items)

    mqtt = payload['mqttDiscovery']
    if mqtt:
        if not isinstance(mqtt, dict) or not isinstance(mqtt.get('id'), str) or not re.fullmatch(r'[a-f0-9]{32}', mqtt['id']):
            raise ValueError('Invalid MQTT Discovery identity')
        broker = nvr.discovery.broker_settings(mqtt.get('host'), mqtt.get('port'), mqtt.get('tls', True),
                                               mqtt.get('username', ''), mqtt.get('password', ''))
        if nvr.discovery.config() or nvr.discovery.ledger.exists():
            result['mqttDiscoverySkipped'] = True
        else:
            files[nvr.discovery.file] = dict(broker, enabled=False, id=mqtt['id'])
            result['mqttDiscoveryRestored'] = True

    gallery = payload['eventGallery']
    if gallery:
        config = nvr.gallery.validated_settings(gallery)
        if nvr.gallery.config.exists():
            result['eventGallerySkipped'] = True
        else:
            files[nvr.gallery.config] = config
            result['eventGalleryRestored'] = True
    return files, result
