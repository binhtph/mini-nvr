"""Decode WebRTC through Ingress, then exercise HLS fallback with UDP blocked."""
import ipaddress
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def check(work, port, ice_address):
    origin = f"http://127.0.0.1:{int(port)}"
    prefix = (work / f"prefix-{port}").read_text().strip().rstrip("/")
    cookie = (work / f"session-{port}").read_text().strip()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-proxy-server"])
        context = browser.new_context()
        context.add_cookies([{"name": "ingress_session", "value": cookie, "domain": "127.0.0.1", "path": "/"}])
        page = context.new_page()
        requests = []
        assets = []
        errors = []

        def trace(response):
            path = urlsplit(response.url).path
            if response.request.method == "POST" and path == prefix + "/rtc/cam01/whep":
                requests.append(response.status)
            if path in {prefix + suffix for suffix in ("/", "/nvr.js", "/nvr/status", "/nvr/live-options")}:
                assets.append((path[len(prefix):], response.status))

        page.on("response", trace)
        page.on("pageerror", lambda error: errors.append(error.name))
        stage = "Ingress navigation"
        try:
            response = page.goto(origin + prefix + "/", wait_until="commit", timeout=35000)
            assert response and response.ok
            stage = "Mini NVR Live View"
            page.locator('#liveProtocol').wait_for(state="attached", timeout=45000)
            assert page.locator("#liveProtocol").input_value() == "auto"
            stage = "restored camera tile"
            page.locator('#liveGrid iframe[data-camera="cam01"]').wait_for(state="attached", timeout=45000)
            stage = "WebRTC first frame"
            page.get_by_text("WebRTC OK", exact=True).wait_for(timeout=45000)
        except Exception:
            print(f"Browser stage: {stage}; HTTP: {assets[-12:]}; WHEP: {requests}; JS errors: {errors[:8]}", flush=True)
            print(f"Live labels: {page.locator('#liveGrid .hls-state').all_text_contents()}", flush=True)
            raise
        page.wait_for_function("""() => {
            const v=document.querySelector('#liveGrid iframe')?.contentDocument?.querySelector('video');
            return v?.videoWidth > 0 && v.currentTime > 0.25;
        }""", timeout=15000)
        assert 201 in requests, "Expected WHEP signaling through the Ingress prefix"
        print("PASS Supervisor Ingress: decoded WebRTC with automatically discovered ICE address", flush=True)

        page.locator('#adminSession').click()
        page.locator('#adminInput').fill((work / 'admin').read_text().strip())
        page.locator('#adminInput').press('Enter')
        expect(page.locator('#adminSession')).to_have_attribute('data-active','1')
        print('PASS Supervisor Ingress: Enter submits Mini NVR Admin sign-in', flush=True)

        download = page.request.get(origin + prefix + '/nvr/archive/drive-oauth-file')
        assert download.ok and 'attachment;' in download.headers.get('content-disposition', '')
        assert download.body() == Path(__file__).with_name('mini-nvr-drive-oauth.html').read_bytes()
        print('PASS Supervisor Ingress: Google Drive callback file served from the staged image', flush=True)

        page.locator("#liveProtocol").select_option("hls")
        requests.clear()
        rule = ["OUTPUT", "-p", "udp", "-d", str(ipaddress.IPv4Address(ice_address)), "--dport", "8189", "-j", "DROP"]
        subprocess.run(["iptables", "-I", *rule], check=True)
        try:
            page.locator("#liveProtocol").select_option("auto")
            check_hls_fallback(page, prefix)
            assert requests == [201], "Expected one successful prefixed WHEP signaling request"
        finally:
            subprocess.run(["iptables", "-D", *rule], check=True)
        browser.close()


def check_hls_fallback(page, prefix):
    page.wait_for_function("""prefix => {
        const frame=document.querySelector('#liveGrid iframe');
        const video=frame?.contentDocument?.querySelector('video');
        return frame?.contentWindow.location.pathname.startsWith(prefix + '/live/cam01/')
            && video?.videoWidth > 0 && video.currentTime > 1;
    }""", arg=prefix, timeout=75000)
    video = page.frame_locator("#liveGrid iframe").locator("video")
    start = video.evaluate("v => v.currentTime")
    video.evaluate("(v, start) => new Promise((ok, fail) => {const timer=setTimeout(fail,8000); v.ontimeupdate=()=>{if(v.currentTime>start){clearTimeout(timer);ok();}};})", start)


if __name__ == "__main__":
    try:
        check(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
    except Exception as error:
        # Browser exceptions may contain the private Ingress URL.
        raise SystemExit("Ingress Smart Live failed: " + type(error).__name__) from None
    print("PASS Supervisor Ingress: one WHEP 201 and decoded advancing HLS video after ICE fallback")
