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

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium"),
                                 args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
    for width, height in [(360,800),(390,844),(768,1024),(1440,900)]:
        page = browser.new_page(viewport={"width":width, "height":height})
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
            assert tile["y"] + 100 < height
            toolbar = page.locator(".live-toolbar").bounding_box()
            assert toolbar["height"] <= (96 if width <= 900 else 54), toolbar
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            page.evaluate("window.playing=document.querySelector('.tile iframe').contentDocument.querySelector('video');window.start=playing.currentTime")
            page.locator("#uiLanguage").press("Enter")
            page.locator("#uiThemeButton").click()
            page.locator('[data-theme-choice=dark]').click()
            page.set_viewport_size({"width":width+1,"height":height})
            page.evaluate("refreshStatus()")
            page.wait_for_function("document.querySelector('.tile iframe').contentDocument.querySelector('video')===playing && playing.currentTime>start+.3")
        if width == 1440 and baseline:
            page.locator('[data-tab=configuration]').click()
            page.get_by_text("Home Assistant MQTT Discovery",exact=True).click()
            expect(page.locator('#mqttHost')).to_have_value('')
            page.locator('#mqttRead').click()
            expect(page.locator('#mqttHost')).to_have_value('broker.example.invalid')
            expect(page.locator('#mqttPass')).to_have_value('')
            print('Reproduced baseline: stored fields are absent until manual status read', flush=True)
        if width == 360 and not baseline:
            page.locator('#uiNavToggle').click()
            page.locator('[data-tab=configuration]').click()
            group=page.locator('#configGroup')
            for key in ('camera','events','storage','ha','display','advanced'):
                group.select_option(key)
                expect(page.locator('#config-'+key)).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), key
            group.select_option('ha')
            page.reload()
            expect(group).to_have_value('ha')
            expect(group).to_be_visible()
        page.close()
    browser.close()
