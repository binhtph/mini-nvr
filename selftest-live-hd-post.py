#!/usr/bin/env python3
"""Isolated MediaMTX 1.22.1 + Chromium regression. Requires Docker, FFmpeg and Playwright."""
import hashlib
import json
import mimetypes
import os
import shutil
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

import server


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def wait_for(check, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except server.Problem:
            pass
        time.sleep(0.2)
    raise AssertionError('Timed out waiting for lab state')


def serve(handler):
    http = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    return http


def exercise(root, container):
    def address(port):
        return run('docker', 'port', container, str(port) + '/tcp').splitlines()[0]

    server.MTX = 'http://' + address(9997) + '/v3'
    wait_for(lambda: server.mtx('/config/global/get'))
    assert server.mtx('/info')['version'] == 'v1.22.1'
    origin = 'rtsp://127.0.0.1:8554/test_pattern'
    publisher = subprocess.Popen(
        ['ffmpeg', '-nostdin', '-v', 'error', '-re', '-f', 'lavfi', '-i',
         'testsrc2=size=320x180:rate=10', '-c:v', 'libx264', '-preset', 'ultrafast',
         '-tune', 'zerolatency', '-threads', '1', '-g', '10', '-f', 'rtsp',
         '-rtsp_transport', 'tcp', 'rtsp://' + address(8554) + '/test_pattern'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        check_playback(root, container, address(8888), origin)
    finally:
        publisher.terminate()
        publisher.wait(timeout=5)


def check_playback(root, container, hls, origin):
    state = root / 'state'
    state.mkdir()
    (state / 'cameras.json').write_text(json.dumps({
        name: {'label': name, 'sd': origin, 'hd': origin, 'mode': 'SD_EVENT_HD'}
        for name in ('cam01', 'cam02')
    }))
    recordings = root / 'video'
    config = {'recordings': str(recordings), 'mount': '/', 'state': str(state),
              'cache': str(root / 'cache'), 'hardGiB': 5,
              'fresh': True, 'lock': str(root / 'storage.lock'),
              'adminHash': '00' * 16 + ':' + hashlib.pbkdf2_hmac(
                  'sha256', b'lab-only-password', bytes(16), 300000).hex()}
    app = server.NVR(config)
    backend = server.Server(('127.0.0.1', 0), server.Handler)
    backend.nvr = app
    threading.Thread(target=backend.serve_forever, daemon=True).start()
    web = Path(__file__).parent / 'web'

    class Proxy(BaseHTTPRequestHandler):
        def do_GET(self):
            self.forward()

        def do_POST(self):
            self.forward()

        def forward(self):
            route = self.path.split('?')[0]
            if route in ('/', '/nvr.js', '/nvr.css'):
                asset = web / (route[1:] or 'index.html')
                self.send_response(200)
                self.send_header('Content-Type', mimetypes.guess_type(asset)[0] + '; charset=utf-8')
                self.end_headers()
                self.wfile.write(asset.read_bytes())
                return
            if route.startswith('/live/'):
                target = 'http://' + hls + self.path.removeprefix('/live')
            elif route.startswith('/nvr/'):
                target = f'http://127.0.0.1:{backend.server_port}' + self.path
            else:
                self.send_error(404)
                return
            body = self.rfile.read(int(self.headers['Content-Length'])) if self.command == 'POST' else None
            headers = {k: self.headers[k] for k in ('Cookie', 'Content-Type', 'X-NVR-Action', 'Range')
                       if k in self.headers}
            try:
                reply = urlopen(Request(target, body, headers, method=self.command), timeout=15)
            except HTTPError as error:
                reply = error
            with reply:
                data = reply.read()
                self.send_response(reply.status)
                for k in ('Content-Type', 'Set-Cookie', 'Content-Range', 'Location'):
                    if k in reply.headers:
                        self.send_header(k, reply.headers[k])
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        def log_message(self, *_args):
            pass

    proxy = serve(Proxy)
    url = f'http://127.0.0.1:{proxy.server_port}'
    app.reconcile_cameras()

    def path(name='cam01hd'):
        return server.mtx('/config/paths/get/' + name)

    assert all(path(c)['sourceOnDemand'] for c in ('cam01hd', 'cam02hd'))
    assert app.settings['keepHDConnected'] == {}
    print('PASS config without new key, both HD paths OnDemand', flush=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get('CHROMIUM') or shutil.which('chromium'),
            args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'],
        )
        page = browser.new_page()
        page.on('pageerror', lambda error: print('Browser:', error, flush=True))
        page.goto(url)
        page.locator('#adminSession').click()
        page.locator('#adminInput').first.fill('lab-only-password')
        page.locator('#adminInput').first.press('Enter')
        page.wait_for_function("document.getElementById('adminSession').textContent.includes('Logout') || document.getElementById('adminSession').textContent.includes('Đăng xuất')")
        page.locator('[data-tab=cameras]').click()
        page.locator('[data-cam-menu="cam01"]').click()
        switch = page.locator('#configRows tr').filter(has_text='cam01').get_by_role('switch')
        switch.focus()
        with page.expect_response(lambda r: r.url.endswith('/nvr/cameras/keep-hd')) as response:
            switch.press('Space')
        assert response.value.json() == {'ok': True, 'pending': False}
        assert switch.is_checked()
        page.reload()
        page.locator('[data-tab=cameras]').click()
        page.locator('[data-cam-menu="cam01"]').click()
        assert switch.is_checked()
        restarted = server.NVR(config)
        restarted.reconcile_cameras()
        assert restarted.settings['keepHDConnected'] == {'cam01': True}
        assert not path()['sourceOnDemand'] and path('cam02hd')['sourceOnDemand']
        print('PASS keyboard switch, reload, backend config reload and reconcile', flush=True)

        page.locator('[data-tab=live]').click()
        page.locator('#liveProtocol').select_option('hls')
        page.locator('#liveQuality').click()
        page.locator('#live-cam01').click()
        live = page.frame_locator('iframe[src*="/live/cam01hd/"]')
        video = live.locator('video')
        video.wait_for()
        video.evaluate('v => new Promise(resolve => { if (v.currentTime > 0) resolve(); else v.addEventListener("timeupdate", resolve, {once:true}); })', timeout=15000)
        video.evaluate('v => { v.dataset.postTest = "same"; }')
        hd_state = server.mtx('/paths/get/cam01hd')
        muxer = server.mtx('/hlsmuxers/get/cam01hd')
        wait_for(lambda: any(r['path'] == 'cam01' and r['size'] > 0 for r in app.scan(True)))
        session_start = time.time()

        # Drive the real event policy with synthetic, level-triggered provider signals.
        feed = server.ExternalFeed(app, 'test', 'manual')
        feed.cfg = feed.build({'mapping': {'cam01': 'motion', 'cam02': 'motion'}, 'post': 15})
        app.events.feeds['test'] = feed

        def sync(expected_record):
            for camera in ('cam01', 'cam02'):
                desired = app.events.desired(camera, 'SD_EVENT_HD')
                assert desired == ('BOTH' if expected_record else 'SD'), desired
                app.apply_mode(camera, desired)
            assert path()['sourceOnDemand'] is False and path()['record'] is expected_record
            assert path('cam01')['record'] and not path('cam01')['sourceOnDemand']
            assert path('cam02hd')['sourceOnDemand'] is (not expected_record)

        for camera in ('cam01', 'cam02'):
            feed.signal(camera, True, feed.generation)
        sync(True)
        time.sleep(4)
        post_start = time.time()
        for camera in ('cam01', 'cam02'):
            feed.signal(camera, False, feed.generation)
        sync(True)
        time.sleep(13)
        sync(True)
        before_post_end = video.evaluate('v => v.currentTime')
        time.sleep(2.2)
        sync(False)
        after_post_end = video.evaluate('v => v.currentTime')
        page.wait_for_timeout(3500)
        assert video.evaluate('v => v.dataset.postTest === "same" && !v.error && !v.paused')
        after_wait = video.evaluate('v => v.currentTime')
        assert after_post_end > before_post_end and after_wait > after_post_end + 1.5
        final_hd = server.mtx('/paths/get/cam01hd')
        assert final_hd['online'] and final_hd['onlineTime'] == hd_state['onlineTime']
        assert server.mtx('/hlsmuxers/get/cam01hd')['created'] == muxer['created']
        logs = run('docker', 'logs', container)
        assert not any('[path cam01hd]' in line and 'path is closing' in line for line in logs.splitlines())
        assert any('[path cam02hd]' in line and 'path is closing' in line for line in logs.splitlines())
        print(f'PASS same Mini NVR HD Live HLS video across POST ({before_post_end:.1f}s → {after_post_end:.1f}s → {after_wait:.1f}s), same source and muxer', flush=True)
        print('PASS control HD path returned to OnDemand and closed when POST expired', flush=True)

        rows = app.scan(True)
        hd_rows = [r for r in rows if r['path'] == 'cam01hd']
        sd_rows = [r for r in rows if r['path'] == 'cam01']
        assert hd_rows and len(sd_rows) >= 3
        hd_start = hd_rows[0]['start']
        hd_end = hd_rows[-1]['start'] + app.probe(hd_rows[-1])[0]
        assert session_start - 1 <= hd_start < post_start
        # The media timeline can lag wall time by a GOP and the final fMP4 part.
        assert hd_end >= post_start + 13.5, f"HD ends {hd_end - post_start:.2f}s into POST"
        assert hd_rows[-1]['mtime'] >= post_start + 14
        assert sd_rows[0]['start'] <= hd_start

        def sd_past_post():
            segments = [r for r in app.scan(True) if r['path'] == 'cam01']
            return segments if segments[-1]['start'] >= hd_end else None

        # SD and HD can start their segments on different keyframes. Wait for the next SD boundary.
        sd_rows = wait_for(sd_past_post, 10)
        assert max(b['start'] - a['start'] for a, b in zip(sd_rows, sd_rows[1:])) < 4
        # The normal UI protects the newest segment for up to two minutes.
        wait_for(lambda: all(r['playable'] for r in app.scan(True) if r['path'] == 'cam01hd'), 125)
        vod = app.playlist('cam01hd', hd_start - 0.05, 1)
        assert len(vod['segments']) == len(hd_rows)
        run('ffmpeg', '-v', 'error', '-xerror', '-allowed_extensions', 'ALL',
            '-i', url + vod['url'], '-f', 'null', '-')
        print(f'PASS SD segments span event and POST; HD stopped after POST; Mini NVR VOD decodes all {len(hd_rows)} HD clips to completion', flush=True)

        app.mount = root / 'missing-mount'
        app.reconcile_cameras()
        assert not path('cam01')['record'] and not path()['record'] and not path()['sourceOnDemand']
        app.mount = Path('/')
        assert app.set_keep_hd_connected({'camera': 'cam01', 'enabled': False, 'confirm': 'APPLY'})['ok']
        assert path()['sourceOnDemand']
        assert server.NVR(config).settings['keepHDConnected'] == {}
        print('PASS Storage Guard blocks recording, disabling restores OnDemand', flush=True)


def main():
    with tempfile.TemporaryDirectory(prefix='nvr-hd-post-') as temp:
        root = Path(temp)
        (root / 'video').mkdir()
        (root / 'storage.lock').touch()
        config = root / 'mediamtx.yml'
        config.write_text("""api: yes
apiAddress: :9997
authInternalUsers:
  - user: any
    permissions:
      - action: publish
      - action: read
      - action: api
hlsVariant: fmp4
hlsSegmentCount: 4
hlsSegmentDuration: 1s
pathDefaults:
  recordPath: /video/%path/%Y-%m-%d_%H-%M-%S-%f_%z
  # Keep fixture part granularity below the POST timing tolerance.
  recordPartDuration: 250ms
  recordSegmentDuration: 3s
  recordDeleteAfter: 0s
paths:
  test_pattern:
""")
        # Keep files under /video owned by the invoking user so the fixture can clean up.
        container = run('docker', 'run', '--detach', '--rm',
                        '--user', f'{os.getuid()}:{os.getgid()}',
                        '-p', '127.0.0.1::9997', '-p', '127.0.0.1::8554', '-p', '127.0.0.1::8888',
                        '-v', f'{config}:/mediamtx.yml:ro', '-v', f'{root / "video"}:/video',
                        'bluenviron/mediamtx:1.22.1')
        try:
            exercise(root, container)
        except Exception:
            print(run('docker', 'logs', '--tail', '24', container), flush=True)
            raise
        finally:
            subprocess.run(['docker', 'rm', '-f', container], check=True, stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
