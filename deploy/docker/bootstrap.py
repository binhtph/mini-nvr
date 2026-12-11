"""Initialize container-owned state, then hand PID supervision to supervisord."""
import hashlib
import html
import http.client
import ipaddress
import json
import math
import os
import re
import secrets
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

from platform_runtime import fd_mount_id, mount_identity, storage_safe
from server import atomic_json
from nvr_features.viewer_auth import CONTAINER_AUTH, VIEWER_OVERRIDE, viewer_hash, write_hash

os.umask(0o077)
profile = os.environ['MINI_NVR_RUNTIME']
if profile not in {'docker', 'homeassistant'}:
    raise SystemExit('Unsupported container runtime')
ha = profile == 'homeassistant'
data = Path('/data')
if not mount_identity(data):
    raise SystemExit('Persistent /data mount required')
opts = json.loads((data/'options.json').read_text()) if ha else {}

def webrtc_hosts():
    configured = opts.get('webrtc_hosts') if ha else os.environ.get('MINI_NVR_WEBRTC_HOSTS')
    if configured:
        candidates = configured.split(',')
    elif ha and (token := os.environ.get('SUPERVISOR_TOKEN')):
        connection = http.client.HTTPConnection('supervisor', timeout=3)
        try:
            connection.request('GET', '/network/info', headers={'Authorization': 'Bearer '+token})
            response = connection.getresponse()
            if response.status != 200:
                print('WebRTC: Supervisor network discovery unavailable.', flush=True)
                return []
            interfaces = json.load(response)['data']['interfaces']
            candidates = [address for interface in interfaces
                          if interface.get('enabled') and interface.get('connected')
                          for address in (interface.get('ipv4') or {}).get('address', [])]
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
            print('WebRTC: Supervisor network discovery unavailable.', flush=True)
            return []
        finally:
            connection.close()
    else:
        return []

    hosts = []
    for value in candidates:
        try:
            address = ipaddress.ip_interface(value.strip()).ip
        except ValueError:
            continue
        if address.version == 4 and not (address.is_unspecified or address.is_multicast or address.is_link_local):
            hosts.append(str(address))
    return list(dict.fromkeys(hosts))

timezone = opts.get('timezone') or os.environ.get('TZ') or 'Etc/UTC'
ZoneInfo(timezone)
os.environ['TZ'] = timezone
page = Path('index.template.html').read_text()
label = html.escape(timezone, quote=True)
page = page.replace('<head>', '<head><meta name="nvr-timezone" content="'+label+'">'
                    '<meta name="nvr-live-protocol" content="auto">').replace('GMT+7',label)
Path('/usr/share/nginx/html/index.html').write_text(page)
level = opts.get('log_level', 'info')
if level not in {'debug','info','warn','error'}:
    raise SystemExit('Invalid log level')
mount = Path('/media' if ha else '/recordings')
state = data/'config'
state.mkdir(exist_ok=True)
runtime = Path('/run/mini-nvr')
runtime.mkdir(exist_ok=True)
target = state/'mini-nvr.json'
cfg = json.loads(target.read_text()) if target.exists() else {}
root = mount
dedicated_media = opts.get('recording_storage', '') if ha else ''
if ha:
    root = mount/'mini-nvr'
    legacy = root/'recordings'
    if cfg.get('recordings') == str(legacy) or cfg.get('haLegacyRecordings') is True:
        cfg['haLegacyRecordings'] = True
        root = legacy
    if dedicated_media:
        if not isinstance(dedicated_media, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', dedicated_media):
            raise SystemExit('recording_storage must be a Home Assistant Media storage name.')
        mount = Path('/media')/dedicated_media
        root = mount/'mini-nvr'
identity = mount_identity(mount)
if identity:
    try:
        if dedicated_media:
            fd = os.open(mount, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                if mount.resolve(strict=True) != mount or fd_mount_id(fd) != identity:
                    raise OSError('Selected Media mount changed')
                try:
                    os.mkdir(root.name, dir_fd=fd)
                except FileExistsError:
                    pass
            finally:
                os.close(fd)
        elif root.resolve() == root:
            root.mkdir(parents=True, exist_ok=True)
    except OSError:
        # Leave the backend and Diagnostics available to explain the storage error.
        identity = None

def password(role):
    value = opts.get(role+'_password','') if ha else Path('/run/secrets',role+'_password').read_text().rstrip('\r\n')
    if not isinstance(value, str) or len(value) > 256 or any(char in value for char in '\r\n\0'):
        raise SystemExit('Configure a single-line '+role+' password of at most 256 characters')
    if not value and (role == 'admin' or ha):
        raise SystemExit('Configure a non-empty password for '+role)
    return value

if not cfg.get('adminHash'):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256',password('admin').encode(),salt,300000)
    cfg['adminHash'] = salt.hex()+':'+digest.hex()
hard = float(opts.get('quota_gib',os.environ.get('MINI_NVR_QUOTA_GIB','20')))
if not math.isfinite(hard) or hard < 0.05:
    raise SystemExit('Invalid hard quota')
cfg.update(recordings=str(root),mount=str(mount),mountID=identity,state=str(state),cache=str(runtime/'cache'),lock='/run/camera-backup.lock',hardGiB=hard,fresh=True)
cfg['haDedicatedMedia'] = bool(dedicated_media)
cfg['directWeb'] = not ha or opts.get('direct_web') is True
try:
    cfg['recordingInode'] = root.stat().st_ino if identity and root.is_dir() and root.resolve() == root else None
except OSError:
    cfg['recordingInode'] = None
atomic_json(target,cfg)
for lock in ['/run/camera-backup.lock','/run/mini-nvr-maintenance.lock']:
    Path(lock).touch()
mtx = Path('mediamtx.yml').read_text().replace('logLevel: info','logLevel: '+level).replace('/recordings/%path',str(root)+'/%path')
if hosts := webrtc_hosts():
    mtx += '\nwebrtcIPsFromInterfaces: false\nwebrtcAdditionalHosts: '+json.dumps(hosts)+'\n'
(runtime/'mediamtx.yml').write_text(mtx)
base = Path('nginx.conf').read_text()
if cfg['directWeb']:
    override = state / VIEWER_OVERRIDE
    entry = override.read_bytes() if override.exists() else viewer_hash(password('viewer'))
    write_hash(CONTAINER_AUTH, entry, live=True)
    direct = base
else:
    direct = ''
ingress = ''
if ha:
    ingress = base.replace('listen 8088;', 'listen 8099;\n    allow 172.30.32.2; deny all;').replace('auth_basic "Camera Backup";','auth_basic off;')
    start = ingress.index('    # Webhook')
    end = ingress.index('    location /nvr/', start)
    ingress = ingress[:start]+ingress[end:]
    ingress = ingress.replace('location /nvr/ {','location /nvr/ {\n        proxy_cookie_path /nvr/ $http_x_ingress_path/nvr/;')
    # Core supplies the browser scheme. The Supervisor-to-App hop itself is HTTP.
    ingress = ingress.replace('proxy_set_header X-Forwarded-Proto $scheme;',
                              'proxy_set_header X-Forwarded-Proto $nvr_ingress_scheme;')
    ingress = ingress.replace('proxy_redirect / /live/;', 'proxy_redirect / $http_x_ingress_path/live/;')
    ingress = ingress.replace('    listen 8099;', """    listen 8099;
    absolute_redirect off;
    sub_filter_once off;
    sub_filter_types application/javascript text/javascript application/json application/vnd.apple.mpegurl application/x-mpegURL;
    proxy_set_header Accept-Encoding "";
    sub_filter '"/nvr' '"$http_x_ingress_path/nvr';
    sub_filter "'/nvr/" "'$http_x_ingress_path/nvr/";
    sub_filter "'/api/" "'$http_x_ingress_path/api/";
    sub_filter "'/live/" "'$http_x_ingress_path/live/";
    sub_filter '`/live/' '`$http_x_ingress_path/live/';
    sub_filter '\\n/nvr/vod/' '\\n$http_x_ingress_path/nvr/vod/';
""")
    # Interpolate only validated Supervisor ingress paths into served JS and headers.
    ingress = ingress.replace('$http_x_ingress_path', '$nvr_prefix')
    ingress = ('map $http_x_ingress_path $nvr_prefix { default ""; '
               '~^/api/hassio_ingress/[A-Za-z0-9_-]+$ $http_x_ingress_path; }\n'
               'map $http_x_forwarded_proto $nvr_ingress_scheme { default http; https https; }\n') + ingress
Path('/etc/nginx/conf.d/nvr.conf').write_text(direct+ingress)
# The Debian nginx worker must be able to open generated configuration at startup.
subprocess.run(['nginx','-t'],check=True)
os.environ['STORAGE_READY']='true' if storage_safe(cfg) else 'false'
os.execvp('supervisord',['supervisord','-c','/opt/mini-nvr/supervisord.conf'])
