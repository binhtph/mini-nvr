"""Emulate the Supervisor's authenticated path stripping on an isolated network."""
import json
import re
import time
from http.cookies import SimpleCookie
from pathlib import Path
from sys import argv
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener

prefix='/api/hassio_ingress/lab_fixture'
listener=argv[1] if len(argv)>1 else 'http://172.30.32.3:8099'
options=Path(argv[2] if len(argv)>2 else '/run/fixture-options.json')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

opener=build_opener(NoRedirect())

def request(path, data=None, extra=None):
    assert path.startswith(prefix+'/'), path
    headers={'X-Ingress-Path':prefix,'Host':'ha.example.test','Origin':'https://ha.example.test',
             'X-Forwarded-Proto':'https'}
    body=None
    if data is not None:
        body=json.dumps(data).encode()
        headers.update({'Content-Type':'application/json','X-NVR-Action':'1'})
    headers.update(extra or {})
    return opener.open(Request(listener+path[len(prefix):],body,headers),timeout=30)

def fetch(path, extra=None):
    with request(path,extra=extra) as res: return res.read()

html=fetch(prefix+'/').decode()
for asset in ('/nvr.css','/nvr.js'):
    assert prefix+asset in html and fetch(prefix+asset)
try:
    request(prefix+'/nvr/system/diagnostics',{})
    raise AssertionError('Admin authorization missing')
except HTTPError as e:
    assert e.code==403

password=json.loads(options.read_text())['admin_password']
with request(prefix+'/nvr/auth/login',{'adminPassword':password}) as response:
    cookies=SimpleCookie()
    cookies.load(response.headers['Set-Cookie'])
    session=cookies['nvr_admin']
    assert session['path']==prefix+'/nvr/'
    assert session['secure'] and session['httponly'] and session['samesite'].lower()=='strict'
    authenticated={'Cookie':f'{session.key}={session.value}'}
with request(prefix+'/nvr/auth/status',{},authenticated) as response:
    assert json.load(response)['active'] is True
with request(prefix+'/nvr/auth/logout',{},authenticated) as response:
    cleared=SimpleCookie()
    cleared.load(response.headers['Set-Cookie'])
    assert cleared['nvr_admin']['path']==session['path']
    assert cleared['nvr_admin']['max-age']=='0'
with request(prefix+'/nvr/auth/status',{},authenticated) as response:
    assert json.load(response)['active'] is False

with request(prefix+'/nvr/smart/step',{'camera':'cam01','start':'2026-01-01T00:00:00Z','end':'2026-01-01T00:00:04Z','skip':True}) as response:
    step=json.load(response)
def urls(obj):
    if isinstance(obj,dict):
        for key,value in obj.items():
            if key=='url': yield value
            else: yield from urls(value)
vod=next(urls(step))
manifest=fetch(vod).decode()
init=re.search(r'URI="([^"]+)"',manifest)[1]
segment=next(line for line in manifest.splitlines() if line and not line.startswith('#'))
assert fetch(urljoin(vod,init)) and fetch(urljoin(vod,segment))
file_id=re.search(r'([a-f0-9]{32})/init.mp4',init)[1]
with request(prefix+'/nvr/file/'+file_id,extra={'Range':'bytes=0-15'}) as response:
    assert response.status==206 and len(response.read())==16

live=prefix+'/live/fixture/'
assert fetch(live)

def live_playlist(use_cookies):
    path=live+'index.m3u8'
    cookies=SimpleCookie()

    def remember(response):
        if not use_cookies:
            return
        for header in response.headers.get_all('Set-Cookie',[]):
            # Partitioned is understood by browsers, but Python 3.11's cookie parser predates it.
            cookies.load(header.split(';',1)[0])

    def live_cookies():
        return {'Cookie':'; '.join(f'{key}={value.value}' for key,value in cookies.items())} if cookies else {}

    try:
        response=request(path)
    except HTTPError as error:
        if error.code!=302:
            raise
        with error:
            redirect=error.headers['Location']
            assert redirect.startswith(live), 'Live redirect must stay inside Ingress'
            remember(error)
        response=request(redirect,extra=live_cookies())
    with response:
        remember(response)
        return response.read().decode(), live_cookies()

def media_line(text):
    return next(line for line in text.splitlines() if line and not line.startswith('#'))

for use_cookies in (True,False):
    for attempt in range(10):
        try:
            playlist, live_headers=live_playlist(use_cookies)
            break
        except HTTPError as error:
            if attempt==9:
                raise
            error.close()
            time.sleep(1)
    next_url=urljoin(live,media_line(playlist))
    assert next_url.startswith(live)
    content=fetch(next_url,live_headers)
    if content.startswith(b'#EXTM3U'):
        segment_url=urljoin(next_url,media_line(content.decode()))
        assert segment_url.startswith(live) and fetch(segment_url,live_headers)
    else:
        assert content
with request(prefix+'/nvr/snapshot/cam01.jpg') as snapshot:
    assert snapshot.headers.get_content_type()=='image/jpeg'
    data=snapshot.read()
    assert data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9')
print('PASS Supervisor proxy fixture: assets, admin login/logout, live HLS media, VOD, MP4 Range and snapshot')
