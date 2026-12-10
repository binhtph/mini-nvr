"""Browser acceptance for v3.0.5 with synthetic timeline, broker and cameras."""
import os
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

scope = {}
exec(Path("selftest-ui.py").read_text().split("with sync_playwright() as p:")[0], scope)
status = scope["fixture"]
for i in (11, 12):
    cam = f"cam{i}"
    status["cameras"].append({**status["cameras"][0], "name": cam, "label": cam.upper(),
                              "streams": [scope["stream"](cam, True, True)]})
status["cameras"][0]["label"] = "Nhà kho · Cổng chính"
photo = "a" * 32 + ".jpg"
missing = "b" * 32 + ".jpg"
pixel = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi",
                                 "-i", "testsrc2=size=160x90:rate=1", "-frames:v", "1",
                                 "-threads", "1", "-c:v", "mjpeg", "-f", "image2pipe", "-"])
remote = {"id": "c" * 32, "remote": True, "playable": True,
          "copies": [{"id": "backup", "label": "Drive fixture", "kind": "drive"}]}
mqtt = {"enabled": False, "status": "disabled", "tls": False, "port": 1883}
fail_mqtt = False
asset_requests = []
errors = []
snapshots_enabled = True


def mock(route):
    global fail_mqtt
    url = urlsplit(route.request.url)
    path = url.path.removeprefix("/api/hassio_ingress/fixture")
    if path in ("/", "/nvr.js", "/nvr.css") or path.startswith("/fonts/"):
        asset_requests.append((url.path, url.netloc))
        name = "index.html" if path == "/" else path[1:]
        kind = "font/woff2" if path.startswith("/fonts/") else {
            "/": "text/html; charset=utf-8", "/nvr.js": "text/javascript; charset=utf-8",
            "/nvr.css": "text/css; charset=utf-8"}[path]
        html = Path("web", name).read_bytes()
        if path == "/" and url.path != "/":
            html = html.replace(b'href="/nvr.css"', b'href="nvr.css"').replace(b'src="/nvr.js"', b'src="nvr.js"')
        route.fulfill(body=html, content_type=kind)
    elif path.startswith("/live/"):
        route.fulfill(body='<style>body{margin:0;background:#182738;color:#b9d6ea;display:grid;place-items:center;'
                           'height:100vh;font:16px system-ui}</style><video muted hidden></video>'
                           '<span>RTSP fixture ' + path.split('/')[2] + '</span>',content_type='text/html')
    elif path == "/nvr/status":
        route.fulfill(json=status)
    elif path == "/nvr/events/history":
        assert parse_qs(url.query)["thumbnails"] == ["1"]
        from datetime import datetime
        start = datetime.fromisoformat(parse_qs(url.query)["start"][0]).timestamp()
        rows = [{"start": start + 30 + i * 45, "end": start + 39 + i * 45, "provider": "isapi"}
                for i in range(180)]
        if snapshots_enabled:
            rows[0]["image"] = photo
            rows[1]["image"] = missing
        route.fulfill(json=rows)
    elif path == "/nvr/gallery/" + photo:
        route.fulfill(body=pixel, content_type="image/jpeg")
    elif path == "/nvr/gallery/" + missing:
        route.fulfill(status=404)
    elif path == "/nvr/timeline":
        from datetime import datetime
        query = parse_qs(url.query)
        start = datetime.fromisoformat(query["start"][0]).timestamp()
        rows = [{"id": "d" * 32, "start": start + 60, "duration": 120, "bytes": 19499, "playable": True},
                {"id": "e" * 32, "start": start + 240, "duration": 120, "bytes": 5000, "playable": False},
                {**remote, "start": start + 420, "duration": 120, "bytes": 19499}]
        route.fulfill(json=rows)
    elif path == "/nvr/integration/mqtt":
        data = route.request.post_data_json
        if fail_mqtt and "enabled" in data:
            fail_mqtt = False
            route.fulfill(status=400, json={"error": "Lab broker error"})
        else:
            mqtt.update({key: value for key, value in data.items() if key != "password"})
            mqtt["status"] = "online" if mqtt["enabled"] else "disabled"
            route.fulfill(json=mqtt)
    elif path == "/nvr/calendar":
        route.fulfill(json={"days": {}, "events": {}})
    else:
        route.fulfill(json={"active": True, "enabled": False, "days": 7, "mib": 64})


def screenshot(page, name):
    if folder := os.getenv("NVR_UI_SCREENSHOTS"):
        target = Path(folder)
        target.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=target / (name + ".png"), animations="disabled")


with sync_playwright() as pw:
    launch = {"args": ["--no-sandbox"]}
    if os.getenv("CHROMIUM") or Path("/usr/bin/chromium").is_file():
        launch["executable_path"] = os.getenv("CHROMIUM", "/usr/bin/chromium")
    browser = pw.chromium.launch(**launch)
    page = browser.new_page(viewport={"width": 1440, "height": 940})
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/*", mock)
    page.add_init_script("localStorage.setItem('mini-nvr-ui-defaultLayout','8')")
    page.goto("http://nvr.test/")
    expect(page.locator("#liveGrid")).to_have_attribute("data-layout", "9")
    for n in (1, 4, 9, 12):
        page.locator(f'button[data-layout="{n}"]').click()
        expect(page.locator("#liveGrid iframe")).to_have_count(n)
    assert page.locator("#liveGrid").evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length") == 4
    page.locator("#liveFullscreen").click()
    page.wait_for_function('document.fullscreenElement?.id === "liveGrid"')
    assert page.locator("#liveGrid").evaluate("e => getComputedStyle(e).gridTemplateRows.split(' ').length") == 3
    screenshot(page, "01-live-12")
    page.evaluate("document.exitFullscreen()")
    stop = page.locator("#stopLive")
    expect(stop).to_have_attribute("title", "Dừng Live")
    expect(page.locator("#stopLiveIconStop")).to_be_visible()
    expect(page.locator("#stopLiveIconStop")).to_have_css("stroke", "none")
    expect(page.locator("#stopLiveIconPlay")).to_be_hidden()
    stop.press("Enter")
    expect(stop).to_have_accessible_name("Phát lại Live")
    expect(page.locator("#liveGrid iframe")).to_have_count(0)
    expect(page.locator("#stopLiveIconStop")).to_be_hidden()
    expect(page.locator("#stopLiveIconPlay")).to_be_visible()
    expect(page.locator("#stopLiveIconPlay")).to_have_css("stroke", "none")
    screenshot(page, "12-live-stopped")
    page.locator("#uiLanguage").click()
    expect(stop).to_have_attribute("title", "Resume Live")
    stop.press("Space")
    expect(stop).to_have_accessible_name("Stop Live")
    expect(page.locator("#stopLiveIconStop")).to_be_visible()
    expect(page.locator("#stopLiveIconPlay")).to_be_hidden()
    expect(page.locator("#liveGrid iframe")).to_have_count(12)
    screenshot(page, "13-live-resumed")
    page.locator("#uiLanguage").click()
    page.locator("#liveGrid iframe").first.evaluate("frame => window.activeLiveFrame=frame")
    page.locator("#font-general").evaluate("""e => {
        e.value='inter'; e.dispatchEvent(new Event('change'));
    }""")
    assert page.locator("#liveGrid iframe").first.evaluate("frame => frame === window.activeLiveFrame")
    assert page.evaluate("() => document.fonts.load('13px NVR Sans','Việt').then(fonts => fonts.length === 1)")
    assert any(path.startswith("/fonts/") and host == "nvr.test" for path, host in asset_requests)

    page.locator('[data-tab="playback"]').click()
    expect(page.locator("#eventRows .ev-row")).to_have_count(180)
    expect(page.locator(".ev-thumbnail")).to_have_count(1)
    assert page.locator("#eventRows").evaluate("e => e.scrollHeight > e.clientHeight")
    assert page.locator(".ev-row").first.evaluate("e => getComputedStyle(e).flexShrink === '0'")
    page.locator(".ev-row").nth(1).click()
    expect(page.locator(".ev-row").nth(1)).to_have_class("ev-row active")
    screenshot(page, "02-playback-events")
    snapshots_enabled = False
    page.locator("#refreshTimeline").click()
    expect(page.locator(".ev-thumbnail")).to_have_count(0)
    page.locator("#pbTabSegments").click()
    local = page.locator('#segmentRows tr').filter(has=page.locator('a[href$="/compatible"]'))
    expect(local.first.get_by_role("link", name="Tải file gốc")).to_be_visible()
    expect(local.first.get_by_role("link", name="Tải MP4 + AAC (tương thích)")).to_be_visible()
    assert page.locator(".seg-table-wrap").evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    assert page.locator(".seg-table th").first.evaluate("e => getComputedStyle(e).textOverflow === 'clip'")
    screenshot(page, "03-playback-files")

    page.locator('[data-tab="cameras"]').click()
    expect(page.locator("#cameraPageActions")).to_be_visible()
    screenshot(page, "04-camera")
    page.locator('[data-sub="cam-events"]').click()
    expect(page.locator("#cameraPageActions")).to_be_hidden()
    screenshot(page, "05-event-providers")
    page.locator('[data-tab="system"]').click()
    expect(page.locator("#systemLocalStorage .storage-guard-state")).to_have_text("OK")
    screenshot(page, "06-system-overview")
    page.locator("#systemSettings").click()
    page.locator("#font-table").select_option("dejavu")
    page.locator("#font-mono").select_option("mono")
    page.locator("#size-general").select_option("15")
    page.locator("#size-table").select_option("14")
    page.locator("#size-mono").select_option("13")
    page.locator("#size-resources").select_option("11")
    expect(page.locator("#defaultLayout")).to_have_value("9")
    screenshot(page, "07-typography")
    page.reload()
    expect(page.locator("#size-general")).to_have_value("15")
    page.get_by_role("button", name="Đặt lại mặc định").click()
    expect(page.locator("#size-general")).to_have_value("13")

    page.locator('[data-tab="integrations"]').click()
    toggle = page.get_by_role("switch", name="Bật Discovery")
    header = page.locator("#mqttPanel .panel-head")
    expect(header.get_by_role("switch")).to_be_visible()
    assert page.locator("#mqttPanel .switch-label input[type=checkbox]").count() == 3
    for control in page.locator("#mqttPanel .switch-label input[type=checkbox]").all():
        expect(control).to_have_css("appearance", "none")
        expect(control).to_have_css("width", "36px")
    refresh = header.get_by_role("button", name="Làm mới trạng thái MQTT")
    expect(refresh).to_have_attribute("title", "Làm mới trạng thái MQTT")
    expect(page.locator("#mqttPanel").get_by_text("Thao tác", exact=True)).to_have_count(0)
    with page.expect_response(lambda r: r.url.endswith("/integration/mqtt") and r.request.post_data_json == {}):
        refresh.press("Enter")
    page.locator("#mqttHost").fill("fixture.example.invalid")
    toggle.check()
    expect(page.locator("#mqttState")).to_have_text("Đã kết nối")
    expect(toggle).to_be_enabled()
    expect(toggle).to_be_checked()
    page.locator("#mqttUser").fill("lab-user")
    save = page.get_by_role("button", name="Lưu cấu hình")
    expect(save).to_be_visible()
    assert save.evaluate('button => button.previousElementSibling.id === "mqttPass"')
    page.set_viewport_size({"width": 360, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
    assert abs(save.bounding_box()["y"] - page.locator("#mqttPass").bounding_box()["y"]) <= 4
    screenshot(page, "14-mqtt-mobile")
    page.set_viewport_size({"width": 1440, "height": 940})
    save.click()
    expect(page.locator("#mqttSave")).to_be_hidden()
    fail_mqtt = True
    toggle.click()
    expect(page.locator("#mqttState")).to_have_text("Lỗi kết nối MQTT")
    expect(toggle).to_be_checked()
    screenshot(page, "08-mqtt-discovery")
    toggle.uncheck()
    expect(page.locator("#mqttState")).to_have_text("Đã tắt")
    expect(toggle).not_to_be_checked()
    if page.locator('#uiDismiss').is_visible():
        page.locator('#uiDismiss').click()
    page.locator('[data-tab="storage"]').click()
    expect(page.locator("#refreshStorage")).to_have_accessible_name("Làm mới")
    screenshot(page, "09-storage-refresh")

    page.set_viewport_size({"width": 390, "height": 844})
    page.locator('[data-tab="playback"]').click()
    page.locator("#pbTabSegments").click()
    assert page.locator(".seg-table-wrap").evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    screenshot(page, "10-playback-mobile")
    page.locator('#pbTabEvents').click()
    screenshot(page, "11-events-mobile")
    assert not errors, errors

    ingress = browser.new_page()
    ingress.route("**/*", mock)
    ingress.add_init_script("localStorage.setItem('mini-nvr-ui-font-general','inter')")
    ingress.goto("http://ha.test/api/hassio_ingress/fixture/")
    assert ingress.evaluate("() => document.fonts.load('13px NVR Sans','Việt').then(fonts => fonts.length === 1)")
    assert any(path.startswith("/api/hassio_ingress/fixture/fonts/") and host == "ha.test"
               for path, host in asset_requests)
    print("PASS v3.0.5 Chromium layout, thumbnails, downloads, offline fonts, theme settings, MQTT and Ingress asset paths")
