"""Shared deletion eligibility. Call under the recorder's shared cleanup lock."""

import contextlib
import hashlib
import json
import re
import sqlite3

from .archive_catalog import leased, storage_identity


AGE_FILE = 'local-recording-age.json'


def age_seconds(value):
    match = re.fullmatch(r'(\d{1,9})([hms])', value)
    if not match:
        raise ValueError('Invalid local recording age')
    return int(match[1]) * {'h': 3600, 'm': 60, 's': 1}[match[2]]


def recording_age(state, *, check_config=False):
    try:
        settings = json.loads((state / AGE_FILE).read_text())
    except FileNotFoundError:
        return None
    age = settings['maxAgeSeconds']
    if type(age) is not int or not 0 <= age <= 999999999 * 3600:
        raise ValueError('Invalid local recording age')
    if check_config:
        config = state.parent / 'mediamtx.yml'
        if config.is_symlink() or hashlib.sha256(config.read_bytes()).hexdigest() != settings.get('mediaConfigSHA256'):
            raise ValueError('Standalone MediaMTX config changed; verify native deletion before enabling required backup')
    return age


def native_deletion_disabled(media_api):
    """Check path defaults and every effective path, including regex/fallback paths."""
    try:
        defaults = media_api('/config/path-defaults/get')
        # MediaMTX 1.21.4 serializes a zero duration as the empty string.
        if defaults['recordDeleteAfter'] not in ('','0s'):
            return False
        page = 0
        while True:
            response = media_api(f'/config/paths/list?itemsPerPage=100&page={page}')
            for path in response['items'] or []:
                if path['recordDeleteAfter'] not in ('','0s'):
                    return False
            page += 1
            if page >= response['pageCount']:
                return True
    except (KeyError, TypeError, ValueError):
        return False


def matches_stream(target, path):
    cameras = target.get('cameras') or []
    types = target.get('types') or []
    # Older fMP4 segments do not carry a durable event classification.
    stream = 'hd' if path.endswith('hd') else 'sd'
    return (not cameras or path.removesuffix('hd') in cameras) and (not types or stream in types)


def required_archives(state):
    try:
        config = json.loads((state / 'advanced.json').read_text())
    except FileNotFoundError:
        return []
    try:
        required = []
        for name, target in config.get('archives', {}).items():
            flag = target.get('required',False)
            if type(flag) is not bool:
                raise ValueError('Invalid required archive flag')
            if flag:
                required.append((name,storage_identity(target),target))
        return required
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise OSError('Cannot verify required archive settings') from error


@contextlib.contextmanager
def removal_policy(state, required=None):
    database = state / 'operations.sqlite3'
    pins = leased(database)
    if required is None:
        required = required_archives(state)
    if not required:
        yield lambda recording, path: recording not in pins
        return

    db = None
    available = False
    try:
        if database.is_file():
            db = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=1)
            available = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='archive_copies'").fetchone() is not None

        def eligible(recording, path):
            if recording in pins:
                return False
            wanted = {(name, identity) for name, identity, target in required if matches_stream(target, path)}
            if not wanted or not available:
                return not wanted
            # A later remote expiry does not erase evidence of successful delivery.
            delivered = set(db.execute('''SELECT dest,identity FROM archive_copies WHERE recording=?
                                          AND path=? AND verified_at>0 AND verification='sha256-readback'
                                          AND length(digest)=64 AND digest NOT GLOB '*[^0-9a-f]*' ''',
                                       (recording, path)))
            return wanted <= delivered

        yield eligible
    except sqlite3.Error as error:
        raise OSError('Cannot read archive verification evidence') from error
    finally:
        if db is not None:
            db.close()


def native_config_stamp(config, age):
    return {'maxAgeSeconds': age, 'mediaConfigSHA256': hashlib.sha256(config).hexdigest()}
