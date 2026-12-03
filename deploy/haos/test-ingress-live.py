"""Play a synthetic SD stream through an authenticated Supervisor Ingress session."""
import sys
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def check(work, port):
    origin = f"http://127.0.0.1:{int(port)}"
    prefix = (work / f"prefix-{port}").read_text().strip().rstrip("/")
    cookie = (work / f"session-{port}").read_text().strip()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"),
                                    args=["--autoplay-policy=no-user-gesture-required"])
        context = browser.new_context()
        context.add_cookies([{"name": "ingress_session", "value": cookie, "url": origin}])
        page = context.new_page()
        requests = []
        def whep(response):
            if response.request.method == "POST" and urlsplit(response.url).path == prefix + "/rtc/cam01/whep":
                requests.append(response.status)
        page.on("response", whep)
        page.goto(origin + prefix + "/", wait_until="domcontentloaded")
        page.locator('[data-tab="live"]').click()
        page.locator('#liveGrid iframe[data-camera="cam01"]').wait_for()
        page.locator("#liveProtocol").select_option("auto")
        # These VMs only forward the Web port. Auto must recover through the same Ingress prefix.
        page.wait_for_function("""prefix => {
            const frame=document.querySelector('#liveGrid iframe');
            const video=frame?.contentDocument?.querySelector('video');
            return frame?.contentWindow.location.pathname.startsWith(prefix + '/live/cam01/')
                && video?.videoWidth > 0 && video.currentTime > 1;
        }""", arg=prefix, timeout=75000)
        video=page.frame_locator("#liveGrid iframe").locator("video")
        start=video.evaluate("v => v.currentTime")
        video.evaluate("(v, start) => new Promise((ok, fail) => {const timer=setTimeout(fail,8000); v.ontimeupdate=()=>{if(v.currentTime>start){clearTimeout(timer);ok();}};})",start)
        assert requests == [201], "Expected one successful prefixed WHEP signaling request"
        browser.close()


if __name__ == "__main__":
    try:
        check(Path(sys.argv[1]), sys.argv[2])
    except Exception as error:
        # Browser exceptions may contain the private Ingress URL.
        raise SystemExit("Ingress Smart Live failed: " + type(error).__name__) from None
    print("PASS Supervisor Ingress: one WHEP 201 and decoded advancing HLS video after ICE fallback")
