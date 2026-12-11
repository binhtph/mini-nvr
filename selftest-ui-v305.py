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
event_fixture = "populated"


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
        route.fulfill(json={**status, "mqttDiscovery": {key: mqtt[key] for key in ("enabled", "status")}})
    elif path == "/nvr/events/details":
        data = route.request.post_data_json
        route.fulfill(json=next(src for src in status["events"]["sources"] if src["id"] == data["id"]))
    elif path == "/nvr/events/config":
        data = route.request.post_data_json
        sources = status["events"]["sources"]
        source = next(src for src in sources if src["id"] == data["id"])
        if data["action"] == "delete":
            sources.remove(source)
        elif data["action"] in ("disable", "enable"):
            source["enabled"] = data["action"] == "enable"
        route.fulfill(json={"ok": True})
    elif path == "/nvr/events/history":
        assert parse_qs(url.query)["thumbnails"] == ["1"]
        from datetime import datetime
        start = datetime.fromisoformat(parse_qs(url.query)["start"][0]).timestamp()
        rows = [{"start": start + 30 + i * 45, "end": start + 39 + i * 45, "provider": "isapi"}
                for i in range(180)]
        if event_fixture == "error":
            route.fulfill(status=503, json={"error":"Event log fixture unavailable"})
            return
        if event_fixture == "empty":
            route.fulfill(json=[])
            return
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
    def check_live_quality(view, url):
        view.route("**/*", mock)
        view.goto(url)
        camera = status["cameras"][0]
        assert camera["name"] == "cam01" and camera["hasHD"]
        view.evaluate("""() => {
            localStorage.setItem('mini-nvr-ui-defaultLayout', '1');
            localStorage.setItem('mini-nvr-ui-defaultQuality', 'hd');
        }""")
        quality = view.locator("#liveQuality")
        tile = view.locator("#liveGrid iframe")
        view.reload()
        expect(quality).to_have_attribute("data-quality", "hd")
        expect(tile).to_have_attribute("data-quality", "hd")
        quality.click()
        view.reload()
        expect(tile).to_have_attribute("data-quality", "sd")
        quality.click()
        view.reload()
        expect(tile).to_have_attribute("data-quality", "hd")
        camera["hasHD"] = False
        try:
            view.reload()
            expect(tile).to_have_attribute("data-quality", "sd")
            expect(quality).to_be_disabled()
            view.locator("#liveNext").click()
            expect(tile).to_have_attribute("data-quality", "hd")
            view.locator("#livePrev").click()
            expect(tile).to_have_attribute("data-quality", "sd")
            assert view.evaluate("localStorage.getItem('mini-nvr-ui-defaultQuality')") == "hd"
        finally:
            camera["hasHD"] = True
        view.reload()
        expect(tile).to_have_attribute("data-quality", "hd")
        view.locator('[data-tab="system"]').click()
        view.locator("#systemSettings").click()
        expect(view.locator("#defaultQuality")).to_have_value("hd")
        view.locator("#defaultQuality").select_option("sd")
        view.locator('[data-tab="live"]').click()
        expect(tile).to_have_attribute("data-quality", "sd")
        view.reload()
        expect(tile).to_have_attribute("data-quality", "sd")
        view.locator('[data-tab="system"]').click()
        view.locator("#systemSettings").click()
        view.locator("#defaultQuality").select_option("hd")
        view.locator('[data-tab="live"]').click()
        expect(quality).to_have_attribute("data-quality", "hd")
        expect(tile).to_have_attribute("data-quality", "hd")
        view.reload()
        expect(tile).to_have_attribute("data-quality", "hd")

    for url in ("http://nvr.test/", "http://ha.test/api/hassio_ingress/fixture/"):
        quality_page = browser.new_page(viewport={"width": 1440, "height": 940})
        check_live_quality(quality_page, url)
        quality_page.close()
    print("PASS direct and Ingress fixture SD/HD preferences across reload and SD-only fallback")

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
    hint = page.locator("#pbEventsMessage")
    expect(hint).to_be_hidden()
    event_fixture = "empty"
    page.locator("#refreshTimeline").press("Enter")
    expect(hint).to_have_text("Không có sự kiện trong khoảng thời gian này.")
    screenshot(page, "16-playback-empty")
    page.locator("#uiLanguage").click()
    expect(hint).to_have_text("No events in this time range.")
    page.locator("#uiLanguage").click()
    event_fixture = "error"
    page.locator("#refreshTimeline").click()
    expect(hint).to_have_text("Không tải được danh sách sự kiện.")
    event_fixture = "populated"
    page.locator("#refreshTimeline").click()
    expect(page.locator("#eventRows .ev-row")).to_have_count(180)
    expect(hint).to_be_hidden()
    page.locator("#pbTabSegments").click()
    local = page.locator('#segmentRows tr').filter(has=page.locator('a[href$="/compatible"]'))
    expect(local.first.get_by_role("link", name="Tải file gốc")).to_be_visible()
    expect(local.first.get_by_role("link", name="Tải MP4 + AAC (tương thích)")).to_be_visible()
    assert page.locator(".seg-table-wrap").evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    assert page.locator(".seg-table th").first.evaluate("e => getComputedStyle(e).textOverflow === 'clip'")
    screenshot(page, "03-playback-files")

    page.locator('[data-tab="cameras"]').click()
    camera_panel = page.locator('[data-subpanel="cam-list"]')
    camera_status = camera_panel.locator("#cameraStatus")
    actions = camera_panel.locator("#cameraPageActions")
    expect(actions.get_by_role("button")).to_have_count(3)
    expect(camera_status).to_have_text("Camera 12 · Trực tuyến 12 · Đang ghi 12")
    assert camera_status.bounding_box()["x"] < actions.bounding_box()["x"]
    for trigger, dialog in (("openBulkModal", "bulkDialog"),
                            ("openOnvifModal", "onvifDialog"),
                            ("openAddCamModal", "addCamDialog")):
        actions.locator(f"#{trigger}").press("Enter")
        expect(page.locator(f"#{dialog}")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator(f"#{dialog}")).to_be_hidden()

    offline = status["cameras"][1]["streams"][0]
    stale = status["cameras"][2]["streams"][0]
    archived = status["cameras"][-1]
    offline.update(online=False, state="OFFLINE")
    stale["recent"] = False
    archived["archived"] = True
    try:
        page.evaluate("refreshStatus()")
        expect(camera_status).to_have_text("Camera 11 · Trực tuyến 10 · Đang ghi 9")
        screenshot(page, "04-camera")
        page.set_viewport_size({"width": 360, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        assert actions.bounding_box()["y"] >= camera_status.bounding_box()["y"]
        button_boxes = [button.bounding_box() for button in actions.get_by_role("button").all()]
        centers = [box["y"] + box["height"] / 2 for box in button_boxes]
        assert max(centers) - min(centers) <= 1, button_boxes
        screenshot(page, "15-camera-mobile")
        page.set_viewport_size({"width": 1440, "height": 940})
        page.locator("#uiLanguage").click()
        expect(camera_status).to_have_text("Cameras 11 · Online 10 · Recording 9")
        status["api"] = False
        page.evaluate("refreshStatus()")
        expect(camera_status).to_have_text("Cameras 11 · Online — · Recording —")
        status["api"] = True
        status["storageOK"] = False
        page.evaluate("refreshStatus()")
        expect(camera_status).to_have_text("Cameras 11 · Online 10 · Recording 0")
    finally:
        offline.update(online=True, state="ONLINE")
        status["api"] = status["storageOK"] = stale["recent"] = True
        archived["archived"] = False
    page.locator("#uiLanguage").click()
    page.evaluate("refreshStatus()")
    expect(camera_status).to_have_text("Camera 12 · Trực tuyến 12 · Đang ghi 12")
    page.locator('[data-sub="cam-events"]').click()
    expect(actions).to_be_hidden()
    expect(camera_status).to_be_hidden()
    expect(page.locator("#eventNew")).to_be_visible()
    expect(page.locator("#eventTest, #eventTestSource")).to_have_count(0)
    expect(page.locator("#eventCheck")).to_be_visible()
    expect(page.locator("#eventNew")).to_have_text("Thêm")
    expect(page.locator("#openAddCamModal")).to_have_text("Thêm")
    page.locator("#eventNew").click()
    expect(page.locator("#eventDialog")).to_be_visible()
    page.keyboard.press("Escape")
    source_id = "abcd12345678"
    row = page.locator(".event-source-row").filter(has=page.locator(f'[data-event-menu="{source_id}"]'))
    menu = row.locator(".cam-menu-panel")
    trigger = row.locator(".cam-menu-btn")
    source = status["events"]["sources"][1]
    source.update(connected=True, message="Connected")
    page.evaluate("refreshStatus()")
    expect(row.locator(".sb-dot")).to_have_count(0)
    expect(row.locator(".dest-connection")).to_have_text("Đã kết nối")
    expect(row.locator(".event-source-main > span").first).not_to_contain_text("Connected")
    with page.expect_request(lambda request: request.url.endswith("/nvr/events/details")) as requested:
        row.locator("button.event-source-main").press("Enter")
    assert requested.value.post_data_json["id"] == source_id
    expect(page.locator("#eventDialog")).to_be_visible()
    page.keyboard.press("Escape")
    trigger.press("Enter")
    expect(menu.get_by_role("button")).to_have_text(["Sửa", "Tắt nguồn", "Kiểm tra", "Xóa"])
    page.evaluate("refreshStatus()")
    expect(menu).to_be_visible()
    page.locator("#uiLanguage").click()
    expect(menu).to_be_hidden()
    trigger.press("Space")
    expect(menu.get_by_role("button")).to_have_text(["Edit", "Disable source", "Check", "Delete"])
    page.locator("#uiLanguage").click()
    trigger.press("Enter")
    menu.get_by_role("button",name="Sửa",exact=True).press("Enter")
    dialog = page.locator("#eventDialog")
    expect(dialog).to_be_visible()
    expect(dialog.locator(".controls").last.get_by_role("button")).to_have_text(["Lưu nguồn sự kiện"])
    page.keyboard.press("Escape")

    def send_source(label, action, confirm=False):
        expect(trigger).to_have_attribute("aria-expanded", "false")
        trigger.scroll_into_view_if_needed()
        trigger.press("Enter")
        expect(trigger).to_have_attribute("aria-expanded", "true")
        if confirm:
            page.once("dialog", lambda dialog: dialog.accept())
        with page.expect_request(lambda request: request.url.endswith("/nvr/events/config")) as sent:
            menu.get_by_role("button", name=label, exact=True).press("Enter")
        assert sent.value.post_data_json == {
            "id": source_id, "action": action, "confirm": "SAVE EVENT", "adminPassword": True,
        }

    send_source("Kiểm tra", "test")
    expect(menu).to_be_hidden()
    page.set_viewport_size({"width": 360, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
    send_source("Tắt nguồn", "disable", confirm=True)
    expect(row).to_contain_text("Đã tắt")
    expect(row.locator("button.event-source-main")).to_have_count(0)
    trigger.press("Space")
    expect(menu.get_by_role("button")).to_have_text(["Khôi phục", "Xóa"])
    screenshot(page, "05-event-providers")
    page.keyboard.press("Escape")
    send_source("Khôi phục", "enable")
    expect(row).not_to_contain_text("Đã tắt")
    page.set_viewport_size({"width": 1440, "height": 940})
    send_source("Xóa", "delete", confirm=True)
    expect(row).to_have_count(0)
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

    mqtt.update(enabled=True, status="online", host="broker.example.invalid", username="fixture", passwordSet=True)
    viewer_is_admin = False

    def mock_auth(route):
        global viewer_is_admin
        action = urlsplit(route.request.url).path.rsplit("/", 1)[1]
        if action == "login":
            viewer_is_admin = True
        elif action == "logout":
            viewer_is_admin = False
        route.fulfill(json={"active": viewer_is_admin, "ok": True})

    viewer = browser.new_page(viewport={"width": 390, "height": 844})
    viewer.route("**/*", mock)
    viewer.route("**/nvr/auth/*", mock_auth)
    viewer_mqtt_requests = []
    viewer.on("request", lambda request: viewer_mqtt_requests.append(request.url)
              if request.url.endswith("/integration/mqtt") and not viewer_is_admin else None)
    viewer.goto("http://nvr.test/")
    viewer.locator('[data-tab="integrations"]').click()
    viewer_switch = viewer.locator("#mqttEnabled")
    expect(viewer_switch).to_be_checked()
    expect(viewer_switch).to_be_disabled()
    expect(viewer.locator("#mqttState")).to_have_text("Đã kết nối")
    expect(viewer.locator("#mqttSettings")).to_be_hidden()
    expect(viewer.locator("#mqttHost")).to_have_value("")
    viewer.locator("#mqttRefresh").click()
    expect(viewer.locator("#adminDialog")).to_be_hidden()
    screenshot(viewer, "16-mqtt-viewer")
    viewer.locator("#adminSession").click()
    viewer.locator("#adminInput").fill("fixture-only")
    viewer.locator("#adminInput").press("Enter")
    expect(viewer.locator("#mqttHost")).to_have_value("broker.example.invalid")
    expect(viewer_switch).to_be_enabled()
    viewer.locator("#adminSession").click()
    expect(viewer.locator("#mqttHost")).to_have_value("")
    expect(viewer.locator("#mqttSettings")).to_be_hidden()
    expect(viewer_switch).to_be_checked()
    expect(viewer_switch).to_be_disabled()
    mqtt.update(enabled=False, status="disabled")
    viewer.locator("#mqttRefresh").click()
    expect(viewer.locator("#mqttState")).to_have_text("Đã tắt")
    expect(viewer_switch).not_to_be_checked()
    assert not viewer_mqtt_requests, viewer_mqtt_requests
    print("PASS browser layout, thumbnails, offline fonts, MQTT Admin/Viewer and Ingress asset paths")
