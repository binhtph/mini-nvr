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
    def mapped_port(port):
        address=run('docker', 'port', container, f'{port}/tcp').splitlines()[0]
        return int(address.rsplit(':',1)[1])

    ports={name:mapped_port(port) for name,port in
           (('api',9997),('rtsp',8554),('hls',8888),('rtc',8889))}
    server.MTX = f"http://127.0.0.1:{ports['api']}/v3"
    wait_for(lambda: server.mtx('/config/global/get'))
    assert server.mtx('/info')['version'] == 'v1.22.1-nvr.1'
    origin = 'rtsp://127.0.0.1:8554/test_pattern'
    publish_url = f"rtsp://127.0.0.1:{ports['rtsp']}/test_pattern"
    publisher = subprocess.Popen(
        ['ffmpeg', '-nostdin', '-v', 'error', '-re', '-f', 'lavfi', '-i',
         'testsrc2=size=320x180:rate=10', '-c:v', 'libx264', '-preset', 'ultrafast',
         '-tune', 'zerolatency', '-threads', '1', '-g', '10', '-f', 'rtsp',
         '-rtsp_transport', 'tcp', publish_url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        wait_for(lambda: server.mtx('/paths/get/test_pattern')['inboundBytes'] > 0)
        check_playback(root, container, ports, origin)
    finally:
        publisher.terminate()
        publisher.wait(timeout=5)


def check_playback(root, container, ports, origin):
    state = root / 'state'
    state.mkdir()
    modes = {'cam01': 'SD_EVENT_HD', 'cam02': 'EVENT_SD', 'cam03': 'EVENT_HD'}
    (state / 'cameras.json').write_text(json.dumps({
        name: {'label': name, 'sd': origin, 'hd': origin, 'mode': mode}
        for name, mode in modes.items()
    }))
    recordings = root / 'video'
    config = {'recordings': str(recordings), 'mount': '/', 'state': str(state),
              'cache': str(root / 'cache'), 'hardGiB': 5,
              'fresh': True, 'lock': str(root / 'storage.lock'),
              'adminHash': '00' * 16 + ':' + hashlib.pbkdf2_hmac(
                  'sha256', b'lab-only-password', bytes(16), 300000).hex()}
    app = server.NVR(config)

    # Model an already-connected idle provider. An unmapped event camera
    # deliberately falls back to SD recording and is not an idle fixture.
    feed = server.ExternalFeed(app, 'test', 'manual')
    feed.cfg = feed.build({'mapping': {name:'motion' for name in modes}, 'post': 15})
    app.events.feeds['test'] = feed
    source_factory = server.RecordingDemand
    server.RecordingDemand = lambda path: source_factory(path, port=ports['rtsp'])
    backend = server.Server(('127.0.0.1', 0), server.Handler)
    backend.nvr = app
    threading.Thread(target=backend.serve_forever, daemon=True).start()
    web = Path(__file__).parent / 'web'

    class Proxy(BaseHTTPRequestHandler):
        def do_GET(self):
            self.forward()

        def do_POST(self):
            self.forward()

        def do_DELETE(self):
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
                target = f"http://127.0.0.1:{ports['hls']}" + self.path.removeprefix('/live')
            elif route.startswith('/rtc/'):
                target = f"http://127.0.0.1:{ports['rtc']}" + self.path.removeprefix('/rtc')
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

    def status(name):
        return server.mtx('/paths/get/' + name)

    def source_readers():
        return status('test_pattern')['readerCount']

    tested = ('cam01hd','cam02','cam03hd')
    assert all(path(c)['sourceOnDemand'] for c in tested)
    assert not app.recording_sources
    wait_for(lambda: source_readers() == 1 and status('cam01')['recording'])
    assert all(status(c)['inboundBytes'] == 0 for c in tested)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get('CHROMIUM') or shutil.which('chromium'),
            args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'],
        )

        def open_live(name, quality, protocol):
            page = browser.new_page()
            page.on('pageerror', lambda error: print('Browser:', error, flush=True))
            page.goto(url)
            page.locator('#liveProtocol').select_option(protocol)
            page.locator('button[data-layout="1"]').click()
            page.locator('#live-' + name).click()
            toggle = page.locator('#liveQuality')
            if toggle.get_attribute('data-quality') != quality:
                toggle.click()
            assert page.locator('#liveKeepHD').count() == 0
            player = page.frame_locator('#liveGrid iframe').locator('video')
            player.wait_for(timeout=20000)
            player.evaluate('v => new Promise(resolve => { if (v.currentTime > 0) resolve(); '
                            'else v.addEventListener("timeupdate", resolve, {once:true}); })', timeout=20000)
            if protocol == 'rtc':
                page.get_by_text('WebRTC OK', exact=True).wait_for(timeout=20000)
            player.evaluate('v => { v.dataset.postTest = "same"; }')
            return page, player

        hd_page, hd_video = open_live('cam01', 'hd', 'hls')
        sd_page, sd_video = open_live('cam02', 'sd', 'hls')
        rtc_page, rtc_video = open_live('cam01', 'hd', 'rtc')
        players = (hd_video, sd_video, rtc_video)
        current = lambda: [v.evaluate('v => v.currentTime') for v in players]
        live_paths = ('cam01hd','cam02')
        source_times = {name:status(name)['onlineTime'] for name in live_paths}
        hls_times = {name:server.mtx('/hlsmuxers/get/' + name)['created'] for name in live_paths}
        assert source_readers() == 3  # SD continuous and one connection per viewed path.
        wait_for(lambda: any(r['path'] == 'cam01' and r['size'] > 0 for r in app.scan(True)))
        logs_before_post = len(run('docker', 'logs', container).splitlines())
        session_start = time.time()

        def sync(expected_record):
            for camera, mode in modes.items():
                app.apply_mode(camera, app.events.desired(camera, mode))
            for name in tested:
                assert path(name)['sourceOnDemand'] and path(name)['record'] is expected_record
            assert path('cam01')['record'] and not path('cam01')['sourceOnDemand']

        before_event = current()
        for camera in modes:
            feed.signal(camera, True, feed.generation)
        sync(True)
        wait_for(lambda: status('cam03hd')['recording'] and source_readers() == 4)
        assert set(app.recording_sources) == set(tested)
        assert not any(row['path']=='cam03hd' for row in server.mtx('/hlsmuxers/list')['items'])
        time.sleep(4)
        assert all(current_time > before for current_time,before in zip(current(),before_event))
        post_start = time.time()
        for camera in modes:
            feed.signal(camera, False, feed.generation)
        sync(True)
        time.sleep(13)
        sync(True)
        before_post_end = current()
        time.sleep(2.2)
        sync(False)
        assert not app.recording_sources
        after_post_end = current()
        rtc_page.wait_for_timeout(3500)
        assert all(v.evaluate('v => v.dataset.postTest === "same" && !v.error && !v.paused') for v in players)
        assert all(after > before and end > after + 1.5 for before,after,end in
                   zip(before_post_end,after_post_end,current()))
        assert {name:status(name)['onlineTime'] for name in live_paths} == source_times
        assert {name:server.mtx('/hlsmuxers/get/' + name)['created'] for name in live_paths} == hls_times
        logs = run('docker', 'logs', container).splitlines()[logs_before_post:]
        assert not any(any(f'[path {name}]' in line for name in live_paths) and 'path is closing' in line for line in logs)
        print('PASS the same HLS SD/HD and WebRTC HD players through MOT and POST, with one RTSP source per path', flush=True)

        hd_page.close()
        still_playing = rtc_video.evaluate('v => v.currentTime')
        rtc_page.wait_for_timeout(2200)
        assert rtc_video.evaluate('v => v.currentTime') > still_playing + 1
        assert status('cam01hd')['onlineTime'] == source_times['cam01hd']
        rtc_page.close()
        sd_page.close()
        # In 1.22.1, HLS sessions have their own idle timer (30 seconds,
        # checked every 10), followed by the path's 10-second OnDemand grace.
        wait_for(lambda: source_readers() == 1
                 and not (server.mtx('/hlsmuxers/list')['items'] or [])
                 and not (server.mtx('/webrtcsessions/list')['items'] or []), 65)
        print('PASS closing one browser preserves other viewers; last browser closes OnDemand after idle timeout', flush=True)

        rows = app.scan(True)
        hd_rows = [r for r in rows if r['path'] == 'cam01hd']
        sd_rows = [r for r in rows if r['path'] == 'cam01']
        assert hd_rows and len(sd_rows) >= 3
        assert any(r['path']=='cam02' and r['size']>0 for r in rows)
        assert any(r['path']=='cam03hd' and r['size']>0 for r in rows)
        print('PASS Event HD created a recording without opening a Live player', flush=True)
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
        for camera in modes:
            feed.signal(camera, True, feed.generation)
        app.reconcile_cameras()
        assert not path('cam01')['record'] and all(not path(name)['record'] for name in tested)
        assert not app.recording_sources
        print('PASS Storage Guard blocks recording and leaves no recorder demand', flush=True)
        browser.close()
        proxy.shutdown()
        backend.shutdown()
        server.RecordingDemand = source_factory


def main():
    with tempfile.TemporaryDirectory(prefix='nvr-hd-post-') as temp:
        root = Path(temp)
        (root / 'video').mkdir()
        (root / 'storage.lock').touch()
        config = root / 'mediamtx.yml'
        config.write_text("""api: yes
apiAddress: :9997
rtspAddress: :8554
rtspTransports: [tcp]
rtmp: no
srt: no
hlsAddress: :8888
hlsVariant: fmp4
hlsSegmentCount: 4
hlsSegmentDuration: 1s
hlsMuxerCloseAfter: 8s
webrtcAddress: :8889
webrtcLocalUDPAddress: :8189
authInternalUsers:
  - user: any
    permissions:
      - action: publish
      - action: read
      - action: api
pathDefaults:
  recordPath: /video/%path/%Y-%m-%d_%H-%M-%S-%f_%z
  recordPartDuration: 250ms
  recordSegmentDuration: 3s
  recordDeleteAfter: 0s
paths:
  test_pattern:
""")
        # Keep files under /video owned by the invoking user so the fixture can clean up.
        container = run('docker', 'run', '--detach', '--rm',
                        '--user', f'{os.getuid()}:{os.getgid()}',
                        '-p', '127.0.0.1::9997', '-p', '127.0.0.1::8554',
                        '-p', '127.0.0.1::8888', '-p', '127.0.0.1::8889',
                        '-v', f'{config}:/mediamtx.yml:ro', '-v', f'{root / "video"}:/video',
                        'ghcr.io/binhtph/mini-nvr:mediamtx-1.22.1-nvr.1')
        try:
            exercise(root, container)
        except Exception:
            print(run('docker', 'logs', '--tail', '24', container), flush=True)
            raise
        finally:
            subprocess.run(['docker', 'rm', '-f', container], check=True, stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
