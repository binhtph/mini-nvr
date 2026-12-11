"""Responsive acceptance with a synthetic moving video and the existing status fixture."""
import os
from pathlib import Path
import subprocess

from playwright.sync_api import expect, sync_playwright

namespace = {}
exec(Path("selftest-ui.py").read_text().split("with sync_playwright() as p:")[0], namespace)
fixture = namespace["fixture"]
baseline = os.getenv("NVR_UI_BASELINE")
output = os.getenv("NVR_UI_SCREENSHOTS")
# An actual MediaStream supplies frames without depending on a physical camera.
player = """<style>*{margin:0}video{width:100vw;height:100vh;background:#123}</style>
<video id="video" muted autoplay playsinline></video><span id="message"></span>
<script>
let canvas=document.createElement('canvas');canvas.width=640;canvas.height=360;
let ctx=canvas.getContext('2d'),frame=0;
function draw(){ctx.fillStyle='#183956';ctx.fillRect(0,0,640,360);
ctx.fillStyle='#58cbad';ctx.fillRect(frame++%600,160,40,40);
ctx.font='24px sans-serif';ctx.fillText('Mini NVR · camera fixture',24,48);}
draw();video.srcObject=canvas.captureStream(20);setInterval(draw,50);
</script>"""
def mock(route):
    path = route.request.url.split("nvr.test", 1)[1]
    if path in ("/", "/nvr.js", "/nvr.css"):
        name = "web/" + ("index.html" if path == "/" else path[1:])
        body = subprocess.check_output(["git", "show", baseline + ":" + name]) if baseline else Path(name).read_bytes()
        mime = {"/": "text/html", "/nvr.js": "text/javascript", "/nvr.css": "text/css"}[path]
        route.fulfill(body=body, content_type=mime+"; charset=utf-8")
    elif path == "/nvr/integration/mqtt":
        route.fulfill(json={"status":"disabled","enabled":False,"host":"broker.example.invalid",
                            "username":"fixture-account","tls":False,"port":1883,"passwordSet":True})
    elif path.startswith("/live/"):
        route.fulfill(body=player, content_type="text/html; charset=utf-8")
    else:
        route.fulfill(json=fixture if path == "/nvr/status" else {"active": True})

def live_action_boxes(page, width):
    tile = page.locator('#liveGrid .tile').first
    expand = tile.get_by_role('button', name='Xem một camera')
    reconnect = tile.locator('[data-ui-action="stream:reconnect"]')
    logs = tile.locator('.stream-actions button').last
    if width == 390:
        assert page.evaluate("matchMedia('(hover: none)').matches")
        expect(expand).to_have_css('opacity', '0.88')
        expect(tile.locator('.stream-actions')).to_have_css('opacity', '0.88')
    else:
        tile.hover()
        expect(expand).to_have_css('opacity', '1')
        expect(tile.locator('.stream-actions')).to_have_css('opacity', '1')
    tile_box = tile.bounding_box()
    actions = [reconnect, logs, expand]
    boxes = [action.bounding_box() for action in actions]
    for box in boxes:
        assert box and box['x'] >= tile_box['x'] and box['y'] >= tile_box['y'], (width, box, tile_box)
        assert box['x'] + box['width'] <= tile_box['x'] + tile_box['width']
        assert box['y'] + box['height'] <= tile_box['y'] + tile_box['height']
    for action in actions:
        action.click(trial=True, timeout=3000)
    return boxes


def check_resource_navigation(page, resource, touch=False):
    bottom = resource.get_attribute('id') == 'mobileStats'
    expect(resource.locator('.resource-shortcut')).to_have_count(2 if bottom else 3)
    camera = resource.get_by_role('button', name='Open camera settings')
    system = resource.get_by_role('button', name='Open system overview')
    disk = resource.get_by_role('button', name='Open recording disk')
    if bottom:
        expect(camera).to_have_count(0)
        assert resource.locator('[data-m-metric]').evaluate_all(
            'nodes => nodes.map(node => node.dataset.mMetric)'
        ) == ['cpu', 'ram', 'temperature', 'storage']
    else:
        expect(camera).to_have_accessible_description('10/10')
        page.locator('button[data-tab="cameras"]').click()
        page.locator('[data-sub="cam-events"]').click()
        camera.press('Enter')
        expect(page.locator('#cameras [data-subpanel="cam-list"]')).to_be_visible()
        expect(page.locator('#cameras .page-title')).to_be_focused()

    for metric in ('cpu', 'ram', 'temperature'):
        page.locator('button[data-tab="system"]').click()
        page.locator('#systemLogsView').click()
        row = system.locator(f'[data-metric="{metric}"], [data-m-metric="{metric}"]')
        if touch:
            row.tap()
        else:
            row.click()
        expect(page.locator('#systemOverview')).to_have_attribute('aria-pressed', 'true')
        expect(page.locator('#hostDetails')).to_be_visible()
        expect(page.locator('#system .page-title')).to_be_focused()

    page.locator('button[data-tab="storage"]').click()
    page.locator('[data-sub="st-backup"]').click()
    disk.press('Space')
    expect(page.locator('#storage [data-subpanel="st-overview"]')).to_be_visible()
    expect(page.locator('#storage .page-title')).to_be_focused()
    page.wait_for_function('window.scrollY === 0')


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium"),
                                 args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
    for width, height in [(360,800),(390,844),(768,1024),(1440,900)]:
        page = browser.new_page(viewport={"width":width, "height":height}, has_touch=width == 390 and not baseline)
        page.route("http://nvr.test/**", mock)
        page.goto("http://nvr.test/")
        page.wait_for_function("document.querySelector('.tile iframe')?.contentDocument?.querySelector('video')?.currentTime > .2")
        tile = page.locator(".tile").first.bounding_box()
        if output:
            folder = Path(output)
            folder.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=folder/f"{'before' if baseline else 'after'}-{width}.png")
        print(f"{width}x{height} first tile y={tile['y']:.0f}", flush=True)
        if not baseline:
            if width<=720:
                expect(page.locator('#sbStatusRefresh')).to_be_hidden()
                expect(page.locator('#mobileStats #sbStatusRefresh')).to_have_count(0)
            assert tile["y"] + 100 < height
            heading = page.get_by_role("heading", name="Trực tiếp")
            expect(heading).to_be_visible()
            expect(heading).to_have_css("font-size", "18px")
            expect(page.locator("#playback h2").first).to_have_css("font-size", "18px")
            expect(page.locator("#stopLive")).to_have_css("font-size", "13px")
            expect(page.locator("#saveQuota")).to_have_css("font-size", "13px")
            stats_box = page.locator("#mobileStats" if width <= 720 else "#sbFooter")
            expect(stats_box).to_be_visible()
            expect(stats_box).to_contain_text("RAM")
            expect(stats_box).to_contain_text("Lưu trữ")
            assert heading.bounding_box()["y"] < tile["y"]
            if width <= 720:
                header_box = page.locator(".app-header").bounding_box()
                assert header_box["height"] <= 50, header_box
                nav_box = page.locator("#nav").bounding_box()
                assert nav_box["y"] >= height - 66 and nav_box["height"] <= 64, nav_box
                assert tile["y"] < stats_box.bounding_box()["y"]
            toolbar = page.locator(".live-toolbar").bounding_box()
            assert toolbar["height"] <= (120 if width <= 900 else 44), toolbar
            button = page.locator("button[data-layout='1']").bounding_box()
            assert 26 <= button["width"] <= 38 and button["height"] <= 36
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            actions_with_info = live_action_boxes(page, width)
            overlay = page.locator('#liveGrid .tile-camera-label').first
            flags = page.locator('#liveGrid .tile-status').first
            expect(overlay).to_be_visible()
            expect(flags).to_be_visible()
            page.evaluate("window.originalVideo=document.querySelector('.tile iframe').contentDocument.querySelector('video');window.overlayChangeTime=originalVideo.currentTime")
            page.locator('#liveFilterMoreBtn').click()
            popup = page.locator('#liveFilterPopover').bounding_box()
            assert popup['x'] >= 0 and popup['x'] + popup['width'] <= width, popup
            show_info = page.get_by_role('switch',name='Hiện thông tin camera')
            show_actions = page.get_by_role('switch', name='Hiện nút điều khiển camera')
            expect(show_info).to_be_checked()
            expect(show_actions).to_be_checked()
            show_info.press('Space')
            expect(overlay).to_be_hidden()
            expect(flags).to_be_hidden()
            if output and width == 390:
                page.screenshot(path=Path(output)/'live-info-off-390.png',animations='disabled')
            page.keyboard.press('Escape')
            assert live_action_boxes(page, width) == actions_with_info
            if width == 1440:
                page.mouse.move(0, 0)
                reconnect = page.locator('#liveGrid .tile [data-ui-action="stream:reconnect"]').first
                reconnect.focus()
                expect(page.locator('#liveGrid .stream-actions').first).to_have_css('opacity', '1')
                with page.expect_event('dialog') as confirmation:
                    page.once('dialog', lambda dialog: dialog.dismiss())
                    reconnect.press('Enter')
                assert confirmation.value.type == 'confirm' and 'cam01' in confirmation.value.message
            page.wait_for_function("document.querySelector('.tile iframe').contentDocument.querySelector('video')===originalVideo && originalVideo.currentTime>overlayChangeTime+.2")
            if width == 1440:
                page.locator('#liveFullscreen').click()
                page.wait_for_function('document.fullscreenElement?.id === "liveGrid"')
                expect(flags).to_be_hidden()
                page.evaluate('document.exitFullscreen()')
            visible_actions = page.locator('#liveGrid .tilehead > :is(button, .stream-actions):visible')
            page.locator('#liveFilterMoreBtn').click()
            show_actions.press('Space')
            page.keyboard.press('Escape')
            page.locator('#liveGrid .tile').first.hover()
            expect(visible_actions).to_have_count(0)
            page.wait_for_function("document.querySelector('.tile iframe').contentDocument.querySelector('video')===originalVideo && originalVideo.currentTime>overlayChangeTime+.2")
            page.reload()
            page.wait_for_function("document.querySelector('.tile iframe')?.contentDocument?.querySelector('video')?.currentTime > .2")
            expect(overlay).to_be_hidden()
            expect(flags).to_be_hidden()
            expect(visible_actions).to_have_count(0)
            page.locator('#liveFilterMoreBtn').click()
            expect(show_info).not_to_be_checked()
            expect(show_actions).not_to_be_checked()
            show_info.press('Space')
            expect(overlay).to_be_visible()
            expect(flags).to_be_visible()
            expect(visible_actions).to_have_count(0)
            show_actions.press('Space')
            page.keyboard.press('Escape')
            assert live_action_boxes(page, width) == actions_with_info
            if width in (390, 1440):
                page.locator("button[data-layout='9']").click()
                page.wait_for_function("document.querySelectorAll('#liveGrid iframe').length > 1")
                actions_with_info = live_action_boxes(page, width)
                page.locator('#liveFilterMoreBtn').click()
                show_actions.press('Space')
                expect(flags).to_be_visible()
                expect(visible_actions).to_have_count(0)
                show_actions.press('Space')
                show_info.press('Space')
                page.keyboard.press('Escape')
                expect(flags).to_be_hidden()
                assert live_action_boxes(page, width) == actions_with_info
                expand = page.locator('#liveGrid .tile').first.get_by_role('button', name='Xem một camera')
                if width == 390:
                    expand.tap()
                else:
                    expand.click()
                expect(page.locator('#liveGrid')).to_have_attribute('data-layout', '1')
                expect(page.locator('#liveGrid iframe')).to_have_count(1)
                page.locator('#liveFilterMoreBtn').click()
                show_info.press('Space')
                page.keyboard.press('Escape')
                expect(flags).to_be_visible()
                page.wait_for_function("document.querySelector('.tile iframe')?.contentDocument?.querySelector('video')?.currentTime > .2")
            if width == 1440:
                page.locator('#liveFullscreen').click()
                page.wait_for_function('document.fullscreenElement?.id === "liveGrid"')
                expect(flags).to_be_visible()
                page.evaluate('document.exitFullscreen()')
            page.evaluate("window.playing=document.querySelector('.tile iframe').contentDocument.querySelector('video');window.start=playing.currentTime")
            page.locator("#uiLanguage").press("Enter")
            expect(page.get_by_role("heading", name="Live View")).to_be_visible()
            page.locator('#liveFilterMoreBtn').click()
            expect(page.get_by_role('switch', name='Show camera controls')).to_be_checked()
            page.keyboard.press('Escape')
            page.locator("#uiThemeButton").click()
            page.locator('[data-theme-choice=dark]').click()
            page.set_viewport_size({"width":width+1,"height":height})
            page.evaluate("refreshStatus()")
            page.wait_for_function("document.querySelector('.tile iframe').contentDocument.querySelector('video')===playing && playing.currentTime>start+.3")
        if width == 390 and not baseline:
            expect(page.locator("#liveNext")).to_have_attribute("aria-label", "Next page")
            page.locator("#liveNext").press("Enter")
            expect(page.locator("#livePageInfo")).to_have_text("2/10")
            expect(page.locator("#liveGrid iframe")).to_have_attribute("data-camera", "cam02")
            assert page.locator("#liveGrid iframe").count() == 1
            page.locator("#livePrev").press("Enter")
            expect(page.locator("#livePageInfo")).to_have_text("1/10")
            fixture["storageOK"] = False
            try:
                page.evaluate("refreshStatus()")
                expect(page.locator("#liveAlert")).to_be_visible()
                expect(page.locator("#liveAlert")).to_have_css("font-style", "normal")
            finally:
                fixture["storageOK"] = True
        if width == 1440 and baseline == "v2.9.5":
            page.locator('[data-tab=configuration]').click()
            page.get_by_text("Home Assistant MQTT Discovery",exact=True).click()
            expect(page.locator('#mqttHost')).to_have_value('')
            page.locator('#mqttRead').click()
            expect(page.locator('#mqttHost')).to_have_value('broker.example.invalid')
            expect(page.locator('#mqttPass')).to_have_value('')
            print('Reproduced baseline: stored fields are absent until manual status read', flush=True)
        if width == 1440 and not baseline:
            refresh = page.locator('#sbStatusRefresh')
            backend = page.locator('#sbBackend')
            mediamtx = page.locator('#sbMediaMTX')
            expect(refresh).to_be_visible()
            expect(backend).to_have_attribute('data-state','online')
            expect(mediamtx).to_have_attribute('data-state','online')
            expect(backend).to_have_text('Mini NVR')
            expect(mediamtx).to_have_text('MediaMTX')
            expect(refresh).to_have_text('')
            ring = refresh.locator('.sb-refresh-ring')
            expect(ring).to_have_css('width','16px')
            boxes = [control.bounding_box() for control in (backend,mediamtx,refresh)]
            assert max(box['y'] for box in boxes) - min(box['y'] for box in boxes) < 1, boxes
            assert boxes[0]['x'] < boxes[1]['x'] < boxes[2]['x'], boxes
            page.wait_for_function("parseFloat(document.querySelector('.sb-refresh-ring').style.getPropertyValue('--status-fill')) < 95")
            page.evaluate('window.beforeStatusRefresh = document.querySelector("#liveGrid iframe")')
            fixture['api']=False
            try:
                with page.expect_response(lambda res: res.url.endswith('/nvr/status') and res.ok):
                    refresh.press('Enter')
                expect(backend).to_have_attribute('data-state','online')
                expect(mediamtx).to_have_attribute('data-state','offline')
                expect(refresh).to_have_text('')
                assert ring.evaluate("node => parseFloat(node.style.getPropertyValue('--status-fill'))") > 95
                assert page.evaluate('window.beforeStatusRefresh === document.querySelector("#liveGrid iframe")')
            finally:
                fixture['api']=True

            status_url='http://nvr.test/nvr/status'
            def unavailable(route):
                route.fulfill(status=503,json={'error':'Fixture backend unavailable'})
            page.route(status_url,unavailable)
            try:
                refresh.press('Enter')
                expect(backend).to_have_attribute('data-state','offline')
                expect(mediamtx).to_have_attribute('data-state','unknown')
            finally:
                page.unroute(status_url,unavailable)
            refresh.press('Enter')
            expect(backend).to_have_attribute('data-state','online')
            expect(mediamtx).to_have_attribute('data-state','online')

            page.locator("#uiNavToggle").click()
            expect(page.locator("#mobileStats")).to_be_visible()
            expect(refresh).to_be_hidden()
            expect(backend).to_be_hidden()
            expect(mediamtx).to_be_hidden()
            page.locator("#uiNavToggle").click()
            expect(refresh).to_be_visible()

            restarts = []
            page.on('request',lambda request: restarts.append(request) if request.url.endswith('/nvr/system/restart') else None)
            backend.press('Enter')
            expect(page.locator('#systemOverview')).to_have_attribute('aria-pressed','true')
            expect(page.locator('#restartBackend')).to_be_in_viewport()
            page.wait_for_function("['serviceBackendHeading','restartBackend'].includes(document.activeElement.id)")
            mediamtx.click()
            expect(page.locator('#restartMediaMTX')).to_be_in_viewport()
            page.wait_for_function("['serviceMtxHeading','restartMediaMTX'].includes(document.activeElement.id)")
            assert not restarts
        if width == 360 and not baseline:
            page.locator('[data-tab=playback]').click()
            expect(page.locator('#playback')).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), ("playback", None)
            for tab, subs in (
                ("cameras", ("cam-list", "cam-events")),
                ("storage", ("st-overview", "st-backup")),
            ):
                page.locator(f'[data-tab={tab}]').click()
                for sub in subs:
                    page.locator(f'[data-subtab={tab}] [data-sub={sub}]').click()
                    expect(page.locator(f'#{tab} [data-subpanel={sub}]')).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (tab, sub)
            page.locator('[data-tab=integrations]').click()
            expect(page.locator('#mqttPanel')).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), "integrations"
            page.locator('[data-tab=system]').click()
            for view_id in ("systemOverview", "systemLogsView", "systemDiagnostics", "systemSettings"):
                page.locator(f'#{view_id}').click()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), view_id
            page.locator('[data-tab=storage]').click()
            page.locator('[data-subtab=storage] [data-sub=st-backup]').click()
            page.reload()
            expect(page.locator('#storage [data-subpanel=st-backup]')).to_be_visible()
        if not baseline:
            resources = page.locator('#mobileStats' if width <= 720 else '#sbFooter')
            check_resource_navigation(page, resources, touch=width == 390)
            if width == 1440:
                page.locator('#uiNavToggle').click()
                expect(page.locator('#sbFooter [data-resource-tab="cameras"]')).to_be_hidden()
                check_resource_navigation(page, page.locator('#mobileStats'))
                page.locator('#uiLanguage').click()
                for label in ('Mở tổng quan hệ thống', 'Mở ổ ghi'):
                    expect(page.locator('#mobileStats').get_by_role('button', name=label)).to_be_visible()
        page.close()
    browser.close()
