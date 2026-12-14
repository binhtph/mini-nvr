"""Storage identity and verified copies in the operations database."""

import contextlib
import hashlib
import json
import re
import sqlite3
import time
from urllib.parse import urlsplit


DESTINATION_ID = re.compile(r'[A-Za-z0-9_-]{1,48}')
CAMERA_PATH = re.compile(r'cam\d{2}(?:hd)?')
RECORDING_ID = re.compile(r'[0-9a-f]{32}')
IDENTITY_FIELDS = {
    'nas': ('mount', 'source'),
    'smb': ('host', 'port', 'share', 'directory'),
    's3': ('endpoint', 'bucket', 'prefix'),
    'drive': ('accountId', 'folderId'),
}
SECRET_FIELDS = {'accessKey', 'secretKey', 'sessionToken', 'password', 'clientSecret', 'refreshToken'}


def storage_identity(target):
    kind = target['kind']
    values = [target.get(field, '') for field in IDENTITY_FIELDS[kind]]
    if kind == 'smb':
        values = [str(value).casefold() for value in values]
    if kind == 's3':
        u = urlsplit(values[0])
        values[0] = (u.scheme, (u.hostname or '').lower(), u.port or 443, u.path.rstrip('/'))
    return hashlib.sha256(json.dumps([kind, *values], separators=(',', ':')).encode()).hexdigest()


def recording_key(path,name,stat):
    key=f'{path}/{name}:{stat.st_dev}:{stat.st_ino}:{stat.st_size}:{stat.st_mtime_ns}'
    return hashlib.sha256(key.encode()).hexdigest()[:32]


def open_readonly_db(database, timeout=5):
    try:
        conn = sqlite3.connect(database, timeout=timeout)
        conn.execute(f'PRAGMA busy_timeout={int(timeout * 1000)}')
        conn.execute('PRAGMA query_only=ON')
        return conn
    except sqlite3.OperationalError as err:
        if 'readonly' not in str(err).lower() and 'attempt to write' not in str(err).lower():
            raise
    conn = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=timeout)
    conn.execute(f'PRAGMA busy_timeout={int(timeout * 1000)}')
    return conn


def leased(database, recording=None):
    if not database.is_file():
        return False if recording is not None else set()
    try:
        with contextlib.closing(open_readonly_db(database, timeout=5)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='archive_leases'").fetchone():
                return False if recording is not None else set()
            if recording is not None:
                return db.execute('SELECT 1 FROM archive_leases WHERE recording=? AND expires>? LIMIT 1',
                                  (recording,time.time())).fetchone() is not None
            return {row[0] for row in db.execute('SELECT recording FROM archive_leases WHERE expires>?',(time.time(),))}
    except sqlite3.Error as error:
        raise OSError('Unable to verify archive leases') from error


def matches(target, path, clip_type):
    cameras = target.get('cameras') or []
    types = target.get('types') or []
    return (not cameras or path.removesuffix('hd') in cameras) and (not types or clip_type in types)


def migrate(db):
    db.execute('''CREATE TABLE IF NOT EXISTS archive_copies (
        recording TEXT NOT NULL, dest TEXT NOT NULL, identity TEXT NOT NULL,
        path TEXT NOT NULL, type TEXT NOT NULL, start REAL NOT NULL,
        duration REAL NOT NULL, size INTEGER NOT NULL, codec TEXT NOT NULL,
        protected INTEGER NOT NULL DEFAULT 0, digest TEXT NOT NULL,
        locator TEXT NOT NULL, verified_at REAL NOT NULL,
        verification TEXT NOT NULL, availability TEXT NOT NULL DEFAULT 'available',
        PRIMARY KEY(recording,dest,identity))''')
    db.execute('CREATE INDEX IF NOT EXISTS archive_timeline ON archive_copies(path,start)')
    db.execute('CREATE INDEX IF NOT EXISTS archive_dest ON archive_copies(dest,identity,availability,start)')
    db.execute('CREATE INDEX IF NOT EXISTS archive_jobs ON jobs(kind,dest,endpoint,state,due,id)')
    db.execute('CREATE INDEX IF NOT EXISTS jobs_history_id ON jobs(history_hidden,id DESC)')
    db.execute('CREATE INDEX IF NOT EXISTS jobs_history_state ON jobs(history_hidden,state,id DESC)')
    db.execute('CREATE INDEX IF NOT EXISTS jobs_history_kind ON jobs(history_hidden,kind,id DESC)')
    db.execute('CREATE INDEX IF NOT EXISTS jobs_clear_finished ON jobs(history_hidden,state,kind)')
    db.execute('CREATE INDEX IF NOT EXISTS jobs_cleanup_age ON jobs(kind,state,created)')
    db.execute('CREATE INDEX IF NOT EXISTS jobs_orphan_state ON jobs(state,kind,dest)')
    # Capacity probes refresh observed status, and are not clip activity.
    db.execute('''UPDATE jobs SET history_hidden=1 WHERE kind='archive-check'
        AND history_hidden=0 AND COALESCE(json_extract(payload,'$.test'),0)=0''')
    db.execute('CREATE TABLE IF NOT EXISTS archive_schema (version INTEGER PRIMARY KEY)')
    db.execute('INSERT OR IGNORE INTO archive_schema VALUES(1)')
    db.execute('''CREATE TABLE IF NOT EXISTS archive_leases (
        recording TEXT NOT NULL, owner TEXT NOT NULL, expires REAL NOT NULL,
        PRIMARY KEY(recording,owner))''')


def store_copy(db, job, delivery):
    row, clip_type, duration, codec, digest, locator = delivery
    db.execute('''INSERT INTO archive_copies
        (recording,dest,identity,path,type,start,duration,size,codec,protected,digest,locator,verified_at,verification)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(recording,dest,identity) DO UPDATE SET locator=excluded.locator,
          verified_at=excluded.verified_at, availability='available' ''',
        (row['id'], job['dest'], job['endpoint'], row['path'], clip_type, row['start'], duration,
         row['size'], codec, int(row.get('archiveProtected', False)), digest,
         json.dumps(locator), time.time(), 'sha256-readback'))


def visible_copy(row, targets):
    target = targets.get(row['dest'])
    return (target is not None and not target.get('disconnected') and
            row['identity'] == storage_identity(target))
