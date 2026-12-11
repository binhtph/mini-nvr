"""Google Drive file-scoped OAuth and verified archive storage."""

import contextlib
import re
import threading
import time
from urllib.parse import urlsplit

from .archive import capacity, copy_digest, object_name
from .archive_catalog import CAMERA_PATH


API = 'https://www.googleapis.com/drive/v3'
UPLOAD = 'https://www.googleapis.com/upload/drive/v3/files'
SCOPE = 'https://www.googleapis.com/auth/drive.file'
FOLDER = 'application/vnd.google-apps.folder'
IDENTIFIER = re.compile(r'[A-Za-z0-9_-]{1,160}')
CHUNK = 1024 * 1024
CAMERA = re.compile(r'cam\d{2}')
YEAR = re.compile(r'[0-9]{4}')
MONTH_NUM = re.compile(r'0[1-9]|1[0-2]')
DAY_NUM = re.compile(r'0[1-9]|[12][0-9]|3[01]')
DATE = re.compile(r'[0-9]{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])')
MONTH = re.compile(r'[0-9]{4}-(?:0[1-9]|1[0-2])')
CLIP_TYPES = {'sd', 'hd', 'event_hd'}
META = 'id,name,parents,trashed,size,sha256Checksum,appProperties,mimeType'
AUTH_LOCK = threading.RLock()
AUTH_CACHE = {}
ACTIVE_FOLDERS_LOCK = threading.Lock()
ACTIVE_FOLDERS = {}


class AuthorizationRequired(OSError):
    pass


class _FolderTrashed(OSError):
    pass


class _FileTrashed(OSError):
    pass


def _valid_filename(name):
    if not isinstance(name, str) or not 1 <= len(name) <= 255:
        return False
    if name in ('.', '..') or '/' in name or '\\' in name:
        return False
    return not any(ord(ch) < 32 or ord(ch) == 127 for ch in name)


@contextlib.contextmanager
def hold_folders(folder_ids):
    held = [fid for fid in folder_ids if fid]
    with ACTIVE_FOLDERS_LOCK:
        for fid in held:
            ACTIVE_FOLDERS[fid] = ACTIVE_FOLDERS.get(fid, 0) + 1
    try:
        yield
    finally:
        with ACTIVE_FOLDERS_LOCK:
            for fid in held:
                count = ACTIVE_FOLDERS.get(fid, 0)
                if count <= 1:
                    ACTIVE_FOLDERS.pop(fid, None)
                else:
                    ACTIVE_FOLDERS[fid] = count - 1


def _folder_in_use(folder_id):
    with ACTIVE_FOLDERS_LOCK:
        return ACTIVE_FOLDERS.get(folder_id, 0) > 0


def oauth_flow(config, state=None, verifier=None):
    from google_auth_oauthlib.flow import Flow

    client = {'client_id': config['clientId'], 'client_secret': config['clientSecret'],
              'auth_uri': 'https://accounts.google.com/o/oauth2/v2/auth',
              'token_uri': 'https://oauth2.googleapis.com/token'}
    return Flow.from_client_config({'web': client}, scopes=[SCOPE], state=state,
                                   redirect_uri=config['redirectUri'], code_verifier=verifier,
                                   autogenerate_code_verifier=verifier is None)


class Drive:
    def __init__(self, cfg):
        self.cfg = cfg
        self.progress = None
        self.folder = cfg.get('folderId')
        self.namespace = cfg.get('_namespace', '')
        self.id_store = cfg.get('_drive_id')

    def access_token(self):
        from google.auth.exceptions import RefreshError
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        cfg = self.cfg
        refresh = cfg.get('refreshToken')
        if not refresh:
            raise AuthorizationRequired('Drive authorization required')
        cache_key = (cfg['clientId'], refresh, cfg['clientSecret'])
        with AUTH_LOCK:
            cached = AUTH_CACHE.get(cache_key)
            if cached and cached[1] > time.monotonic():
                return cached[0]
            credential = Credentials(None, refresh_token=refresh, token_uri='https://oauth2.googleapis.com/token',
                                     client_id=cfg['clientId'], client_secret=cfg['clientSecret'], scopes=[SCOPE])
            request = Request()
            try:
                credential.refresh(lambda *args, **kwargs: request(*args, **dict(kwargs, timeout=20)))
            except RefreshError as exc:
                if getattr(exc, 'retryable', False):
                    raise OSError('Drive token endpoint unavailable') from None
                raise AuthorizationRequired('Drive authorization expired or revoked') from None
            finally:
                request.session.close()
            if credential.refresh_token != refresh and cfg.get('_rotate_token'):
                cfg['_rotate_token'](refresh, credential.refresh_token)
                cache_key = (cfg['clientId'], credential.refresh_token, cfg['clientSecret'])
            AUTH_CACHE[cache_key] = (credential.token, time.monotonic() + 240)
            while len(AUTH_CACHE) > 32:
                del AUTH_CACHE[next(iter(AUTH_CACHE))]
            return credential.token

    def request(self, method, url, *, expected=(200,), token=None, headers=None, **args):
        import requests

        address = urlsplit(url)
        if address.scheme != 'https' or address.netloc != 'www.googleapis.com' or not address.path.startswith(('/drive/v3/', '/upload/drive/v3/')):
            raise ValueError('Invalid Drive service URL')
        response = requests.request(method, url, headers={'Authorization': 'Bearer ' + (token or self.access_token()), **(headers or {})},
                                    timeout=(5, 25), allow_redirects=False, **args)
        if response.status_code in expected:
            return response
        status = response.status_code
        response.close()
        if status == 401:
            raise AuthorizationRequired('Drive authorization expired or revoked')
        if status == 404:
            raise FileNotFoundError('Drive file missing')
        raise OSError(f'Drive HTTP {status}')

    def json(self, method, route, **kwargs):
        with self.request(method, API + '/' + route, **kwargs) as response:
            return response.json()

    def account(self, token=None):
        return self.json('GET', 'about', params={'fields': 'user(permissionId,emailAddress),storageQuota'}, token=token)

    def check_folder(self, folder, token=None, *, stream=None, writable=True, month=None, parent=None, expected_props=None):
        if not IDENTIFIER.fullmatch(folder or ''):
            raise ValueError('Invalid Drive folder ID')
        fields = 'id,name,trashed,mimeType,capabilities(canAddChildren)'
        if stream or expected_props is not None:
            fields += ',parents,appProperties'
        result = self.json('GET', 'files/' + folder, params={'fields': fields}, token=token)
        if result.get('mimeType') != FOLDER:
            raise OSError('Drive folder is unavailable')
        accepted = None
        if expected_props is not None:
            accepted = expected_props if isinstance(expected_props, (list, tuple)) else [expected_props]
        elif stream:
            props = {'nvr_namespace': self.namespace, 'nvr_stream': stream}
            if month:
                props['nvr_month'] = month
            else:
                parent = self.folder
            accepted = [props]
        if accepted is not None:
            if (parent is not None and result.get('parents') != [parent] or
                    result.get('appProperties') not in accepted):
                raise OSError('Drive folder is outside its destination or changed ownership')
        if result.get('trashed'):
            if accepted is not None:
                raise _FolderTrashed('Drive folder was trashed')
            raise OSError('Drive folder is unavailable')
        if writable and not result.get('capabilities', {}).get('canAddChildren'):
            raise OSError('Drive folder is not writable')
        return result

    def create_folder(self, folder_id, name, token=None, *, stream=False, month=None, parent=None, app_properties=None, accepted_props=None):
        if not IDENTIFIER.fullmatch(folder_id):
            raise ValueError('Invalid Drive folder ID')
        metadata = {'id': folder_id, 'name': name, 'mimeType': FOLDER}
        if app_properties is not None:
            metadata.update(parents=[parent], appProperties=app_properties)
        elif stream:
            metadata.update(parents=[self.folder], appProperties={'nvr_namespace': self.namespace, 'nvr_stream': name})
        if app_properties is None and month:
            metadata.update(parents=[parent], appProperties={'nvr_namespace': self.namespace,
                            'nvr_stream': stream, 'nvr_month': month})
        with self.request('POST', API + '/files', expected=(200, 201, 409), params={'fields': 'id,name'},
                          token=token, json=metadata) as response:
            if response.status_code != 409:
                return response.json()
        if app_properties is not None:
            return self.check_folder(folder_id, token, parent=parent, expected_props=accepted_props or [app_properties])
        return self.check_folder(folder_id, token, stream=stream if month else name if stream else None,
                                 month=month, parent=parent)

    def _reserve_folder(self, parts, allocate):
        if '_drive_folder_id' in self.cfg:
            return self.cfg['_drive_folder_id'](parts, allocate)
        if len(parts) == 1:
            return self.cfg['_drive_stream_id'](allocate)
        if len(parts) == 2 and MONTH.fullmatch(parts[1]):
            return self.cfg['_drive_month_id'](parts[1], allocate)
        raise ValueError('Drive folder allocator unavailable')

    def _rotate_folder(self, parts, old_id, allocate):
        if '_drive_rotate_folder' in self.cfg:
            return self.cfg['_drive_rotate_folder'](parts, old_id, allocate)
        return allocate()

    def _ensure_folder(self, parts, name, parent, create_props, accepted_props=None):
        folder_id = self._reserve_folder(parts, self.allocate)
        expected = accepted_props if accepted_props is not None else [create_props]
        try:
            self.check_folder(folder_id, parent=parent, expected_props=expected)
        except FileNotFoundError:
            self.create_folder(folder_id, name, parent=parent, app_properties=create_props, accepted_props=expected)
        except _FolderTrashed:
            folder_id = self._rotate_folder(parts, folder_id, self.allocate)
            try:
                self.check_folder(folder_id, parent=parent, expected_props=expected)
            except FileNotFoundError:
                self.create_folder(folder_id, name, parent=parent, app_properties=create_props, accepted_props=expected)
        return folder_id

    def stream_folder(self, stream):
        props = {'nvr_namespace': self.namespace, 'nvr_stream': stream}
        return self._ensure_folder((stream,), stream, self.folder, props)

    def month_folder(self, stream, month):
        stream_id = self.stream_folder(stream)
        props = {'nvr_namespace': self.namespace, 'nvr_stream': stream, 'nvr_month': month}
        return self._ensure_folder((stream, month), month, stream_id, props)

    def date_folder(self, camera, year, month_num, day_num):
        cam_props = {'nvr_namespace': self.namespace, 'nvr_camera': camera}
        legacy_cam_props = {'nvr_namespace': self.namespace, 'nvr_stream': camera}
        cam_id = self._ensure_folder((camera,), camera, self.folder, cam_props, [cam_props, legacy_cam_props])
        year_props = {'nvr_namespace': self.namespace, 'nvr_camera': camera, 'nvr_year': year}
        month_props = {**year_props, 'nvr_month': month_num}
        day_props = {**month_props, 'nvr_day': day_num}
        with hold_folders([cam_id]):
            year_id = self._ensure_folder((camera, year), year, cam_id, year_props)
            with hold_folders([year_id]):
                month_id = self._ensure_folder((camera, year, month_num), month_num, year_id, month_props)
                with hold_folders([month_id]):
                    day_id = self._ensure_folder((camera, year, month_num, day_num), day_num, month_id, day_props)
        return day_id, [day_id, month_id, year_id, cam_id]

    def capacity(self):
        account = self.account()
        if account['user']['permissionId'] != self.cfg['accountId']:
            raise AuthorizationRequired('Drive account changed')
        self.check_folder(self.folder)
        quota = account.get('storageQuota', {})
        total = int(quota['limit']) if 'limit' in quota else None
        used = int(quota['usage']) if 'usage' in quota else None
        free = max(0, total - used) if total is not None and used is not None else None
        return capacity(total, used, free, 'drive:' + account['user']['permissionId'])

    def test(self):
        if self.account()['user']['permissionId'] != self.cfg['accountId']:
            raise AuthorizationRequired('Drive account changed')
        self.check_folder(self.folder)

    def allocate(self, token=None):
        file_id = self.json('GET', 'files/generateIds', params={'count': 1, 'space': 'drive'}, token=token)['ids'][0]
        if not IDENTIFIER.fullmatch(file_id):
            raise OSError('Invalid generated Drive ID')
        return file_id

    def owned(self, file_id, recording, digest, allow_trashed=False, return_ancestors=False):
        if not IDENTIFIER.fullmatch(file_id):
            raise ValueError('Invalid Drive file ID')
        info = self.json('GET', 'files/' + file_id, params={'fields': META})
        parents = info.get('parents') or []
        properties = info.get('appProperties') or {}
        expected = {'nvr_namespace': self.namespace, 'nvr_recording': recording}
        ancestors = []
        layout = None
        if parents != [self.folder]:
            if len(parents) != 1:
                raise OSError('Drive object is outside its recording folder')
            if 'nvr_camera' in properties:
                layout = 'date'
                camera = properties.get('nvr_camera', '')
                stream = properties.get('nvr_stream', '')
                clip_type = properties.get('nvr_type', '')
                date_str = properties.get('nvr_date', '')
                if (not isinstance(camera, str) or not CAMERA.fullmatch(camera) or
                        not isinstance(stream, str) or stream not in (camera, camera + 'hd') or
                        (self.cfg.get('_drive_stream') and self.cfg['_drive_stream'] != stream) or
                        not isinstance(clip_type, str) or clip_type not in CLIP_TYPES or
                        not isinstance(date_str, str) or not DATE.fullmatch(date_str)):
                    raise OSError('Drive object is outside its recording folder')
                expected.update(nvr_camera=camera, nvr_stream=stream, nvr_type=clip_type, nvr_date=date_str)
            else:
                layout = 'stream'
                stream = properties.get('nvr_stream', '')
                if (not isinstance(stream, str) or not CAMERA_PATH.fullmatch(stream) or
                        self.cfg.get('_drive_stream', stream) != stream):
                    raise OSError('Drive object is outside its recording folder')
                expected['nvr_stream'] = stream
                if 'nvr_month' in properties:
                    month = properties['nvr_month']
                    if not isinstance(month, str) or not MONTH.fullmatch(month):
                        raise OSError('Drive recording month is invalid')
                    expected['nvr_month'] = month
        if properties != expected or info.get('sha256Checksum') != digest:
            raise OSError('Drive object failed identity or checksum verification')
        if info.get('trashed') and not allow_trashed:
            raise _FileTrashed('Drive file is in Trash')
        if layout == 'date':
            year, month_num, day_num = expected['nvr_date'].split('-')
            camera = expected['nvr_camera']
            cam_props = [{'nvr_namespace': self.namespace, 'nvr_camera': camera},
                         {'nvr_namespace': self.namespace, 'nvr_stream': camera}]
            year_props = [{'nvr_namespace': self.namespace, 'nvr_camera': camera, 'nvr_year': year}]
            month_props = [{'nvr_namespace': self.namespace, 'nvr_camera': camera, 'nvr_year': year, 'nvr_month': month_num}]
            day_props = [{'nvr_namespace': self.namespace, 'nvr_camera': camera, 'nvr_year': year, 'nvr_month': month_num, 'nvr_day': day_num}]
            try:
                day_info = self.check_folder(parents[0], writable=False, expected_props=day_props)
                month_id = (day_info.get('parents') or [None])[0]
                if not month_id or len(day_info.get('parents') or []) != 1:
                    raise OSError('Drive day folder has invalid ancestry')
                month_info = self.check_folder(month_id, writable=False, expected_props=month_props)
                year_id = (month_info.get('parents') or [None])[0]
                if not year_id or len(month_info.get('parents') or []) != 1:
                    raise OSError('Drive month folder has invalid ancestry')
                year_info = self.check_folder(year_id, writable=False, expected_props=year_props)
                cam_id = (year_info.get('parents') or [None])[0]
                if not cam_id or len(year_info.get('parents') or []) != 1:
                    raise OSError('Drive year folder has invalid ancestry')
                self.check_folder(cam_id, writable=False, parent=self.folder, expected_props=cam_props)
                ancestors = [
                    (parents[0], day_props, month_id),
                    (month_id, month_props, year_id),
                    (year_id, year_props, cam_id),
                    (cam_id, cam_props, self.folder),
                ]
            except FileNotFoundError as exc:
                raise OSError('Drive recording folder is unavailable') from exc
        elif layout == 'stream':
            stream = expected['nvr_stream']
            month = expected.get('nvr_month')
            try:
                folder = self.check_folder(parents[0], stream=stream, month=month, writable=False)
                stream_props = [{'nvr_namespace': self.namespace, 'nvr_stream': stream}]
                if month:
                    month_props = [{'nvr_namespace': self.namespace, 'nvr_stream': stream, 'nvr_month': month}]
                    parent_list = folder.get('parents') or []
                    if len(parent_list) != 1:
                        raise OSError('Drive month folder has invalid ancestry')
                    self.check_folder(parent_list[0], stream=stream, writable=False)
                    ancestors = [
                        (parents[0], month_props, parent_list[0]),
                        (parent_list[0], stream_props, self.folder),
                    ]
                else:
                    ancestors = [(parents[0], stream_props, self.folder)]
            except FileNotFoundError as exc:
                # The object still exists. Refuse removal when its parent cannot be verified.
                raise OSError('Drive recording folder is unavailable') from exc
        return (info, ancestors) if return_ancestors else info

    def put(self, src, digest, recording):
        file_id = self.id_store(self.allocate)
        try:
            self.owned(file_id, recording, digest)
        except FileNotFoundError:
            size = src.seek(0, 2)
            src.seek(0)
            stream = self.cfg['_drive_stream']
            date_parts = self.cfg.get('_drive_date')
            local_name = self.cfg.get('_drive_filename')
            if local_name is not None and not _valid_filename(local_name):
                raise ValueError('Invalid local recording filename')
            name = local_name or object_name(digest, self.namespace, recording)
            if date_parts:
                year, month_num, day_num = date_parts
                camera = self.cfg.get('_drive_camera') or stream.removesuffix('hd')
                clip_type = self.cfg.get('_drive_type') or ('hd' if stream.endswith('hd') else 'sd')
                if (not CAMERA.fullmatch(camera) or not YEAR.fullmatch(year) or
                        not MONTH_NUM.fullmatch(month_num) or not DAY_NUM.fullmatch(day_num) or
                        clip_type not in CLIP_TYPES):
                    raise ValueError('Invalid Drive recording date path')
                parent, chain_ids = self.date_folder(camera, year, month_num, day_num)
                app_props = {
                    'nvr_namespace': self.namespace,
                    'nvr_recording': recording,
                    'nvr_camera': camera,
                    'nvr_stream': stream,
                    'nvr_type': clip_type,
                    'nvr_date': f'{year}-{month_num}-{day_num}',
                }
            else:
                month = self.cfg.get('_drive_month')
                parent = self.month_folder(stream, month) if month else self.stream_folder(stream)
                chain_ids = [parent]
                app_props = {'nvr_namespace': self.namespace, 'nvr_recording': recording, 'nvr_stream': stream}
                if month:
                    app_props['nvr_month'] = month
            with hold_folders(chain_ids):
                metadata = {'id': file_id, 'name': name, 'parents': [parent], 'appProperties': app_props}
                with self.request('POST', UPLOAD, params={'uploadType': 'resumable'}, json=metadata,
                                  headers={'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)}) as response:
                    location = response.headers['Location']
                for offset in range(0, size, CHUNK):
                    data = src.read(min(CHUNK, size - offset))
                    if len(data) != min(CHUNK, size - offset):
                        raise OSError('Source truncated during Drive upload')
                    end = offset + len(data) - 1
                    expected = (200, 201) if end == size - 1 else (308,)
                    with self.request('PUT', location, headers={'Content-Type': 'video/mp4', 'Content-Range': f'bytes {offset}-{end}/{size}'},
                                      expected=expected, data=data) as uploaded:
                        if uploaded.status_code == 308 and uploaded.headers.get('Range') != f'bytes=0-{end}':
                            raise OSError('Drive did not commit the uploaded range')
                    if self.progress:
                        self.progress(end + 1)
                self.owned(file_id, recording, digest)
        with self.request('GET', API + '/files/' + file_id, params={'alt': 'media'}, stream=True) as response:
            if copy_digest(response.raw) != digest:
                raise OSError('Drive read-back checksum mismatch')
        return {'key': file_id}

    @contextlib.contextmanager
    def media(self, recording, digest, locator, start, length, size):
        key = locator['key']
        try:
            stored_size = int(self.owned(key, recording, digest)['size'])
        except (_FileTrashed, _FolderTrashed) as error:
            raise FileNotFoundError('Drive copy is in Trash') from error
        if stored_size != size:
            raise OSError('Drive object size changed')
        end = start + length - 1
        with self.request('GET', API + '/files/' + key, params={'alt': 'media'}, stream=True,
                          expected=(206,), headers={'Range': f'bytes={start}-{end}'}) as response:
            if response.headers.get('Content-Range') != f'bytes {start}-{end}/{size}':
                raise OSError('Invalid Drive byte range')
            yield response.raw

    def _record_prune(self, status, removed, skipped=None, reason=None):
        recorder = self.cfg.get('_drive_record_prune')
        if recorder:
            recorder({'status': status, 'removed': removed, 'skipped': skipped, 'reason': reason, 'stamp': time.time()})

    def prune_empty_folders(self, ancestors, mode):
        if mode not in ('trash', 'permanent'):
            return
        removed = []
        release = self.cfg.get('_drive_release_folder')
        for folder_id, expected_props, parent_id in ancestors:
            if not folder_id or folder_id == self.folder:
                break
            if _folder_in_use(folder_id):
                self._record_prune('skipped', removed, folder_id, 'active_upload')
                return
            try:
                info = self.check_folder(folder_id, writable=False, parent=parent_id, expected_props=expected_props)
            except _FolderTrashed:
                if release:
                    release(folder_id)
                continue
            except FileNotFoundError:
                if release:
                    release(folder_id)
                continue
            except (OSError, ValueError) as exc:
                self._record_prune('skipped', removed, folder_id, type(exc).__name__)
                return
            if info.get('id') != folder_id or info.get('id') == self.folder:
                self._record_prune('skipped', removed, folder_id, 'unowned')
                return
            try:
                listing = self.json('GET', 'files', params={
                    'q': f"'{folder_id}' in parents and trashed = false",
                    'fields': 'files(id),nextPageToken',
                    'pageSize': 1,
                    'spaces': 'drive',
                    'includeItemsFromAllDrives': 'false',
                    'supportsAllDrives': 'false',
                })
            except (OSError, ValueError) as exc:
                self._record_prune('skipped', removed, folder_id, type(exc).__name__)
                return
            files = listing.get('files') if isinstance(listing, dict) else None
            if not isinstance(files, list) or listing.get('nextPageToken'):
                self._record_prune('skipped', removed, folder_id, 'incomplete_listing')
                return
            if files:
                self._record_prune('stopped', removed, folder_id, 'not_empty')
                return
            if _folder_in_use(folder_id):
                self._record_prune('skipped', removed, folder_id, 'active_upload')
                return
            try:
                if mode == 'trash':
                    res = self.json('PATCH', 'files/' + folder_id, params={'fields': 'id,trashed'}, json={'trashed': True})
                    if not res.get('trashed'):
                        self._record_prune('skipped', removed, folder_id, 'trash_unverified')
                        return
                else:
                    with self.request('DELETE', API + '/files/' + folder_id, expected=(204,)):
                        pass
            except (FileNotFoundError, _FolderTrashed):
                if release:
                    release(folder_id)
                continue
            except (OSError, ValueError) as exc:
                self._record_prune('skipped', removed, folder_id, type(exc).__name__)
                return
            if release:
                release(folder_id)
            removed.append(folder_id)
        self._record_prune('pruned' if removed else 'noop', removed)

    def delete(self, recording, digest, locator, mode, *, prune_empty=False):
        key = locator['key']
        try:
            info, ancestors = self.owned(key, recording, digest, allow_trashed=mode == 'trash', return_ancestors=True)
        except FileNotFoundError:
            return
        if mode == 'trash':
            if not info.get('trashed'):
                res = self.json('PATCH', 'files/' + key, params={'fields': 'id,trashed'}, json={'trashed': True})
                if not res.get('trashed'):
                    raise OSError('Drive trash verification failed')
        elif mode == 'permanent':
            with self.request('DELETE', API + '/files/' + key, expected=(204,)):
                pass
        else:
            raise ValueError('Choose the Drive deletion mode')
        if prune_empty and ancestors:
            self.prune_empty_folders(ancestors, mode)
