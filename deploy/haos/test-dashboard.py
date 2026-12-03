"""Sign in as the disposable owner and watch the configured Generic Camera card."""
import sys
from playwright.sync_api import sync_playwright


def check(origin, executable):
    password = sys.stdin.readline().strip()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable or None,
                                    args=["--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page()
        page.goto(origin + "/nvr-lab-camera/0", wait_until="domcontentloaded")
        page.get_by_role("textbox").first.fill("lab_owner")
        page.locator('input[type="password"]').fill(password)
        page.locator('input[type="password"]').press("Enter")
        print("Dashboard sign-in submitted",flush=True)
        video = page.locator("hui-picture-entity-card video").first
        video.wait_for(state="attached",timeout=90000)
        print("Dashboard card has a video element",flush=True)
        try:
            video.evaluate("""v => new Promise((resolve,reject)=>{
            const start=v.currentTime;
            const timeout=setTimeout(()=>reject(Error('no frames')),65000);
            function check(){if(v.videoWidth>0 && v.currentTime>start+0.2){
                clearTimeout(timeout);v.removeEventListener('timeupdate',check);resolve();}}
            v.addEventListener('timeupdate',check);check();
            })""")
        except Exception:
            print("Dashboard video state", video.evaluate("""v=>({
                ready:v.readyState, network:v.networkState, code:v.error?.code,
                width:v.videoWidth, paused:v.paused, rtc:!!v.srcObject,
                avc:v.canPlayType('video/mp4; codecs="avc1.42E01E"')
            })"""),flush=True)
            raise
        browser.close()


if __name__ == "__main__":
    try:
        check(sys.argv[1], sys.argv[2])
    except Exception as error:
        raise SystemExit("HA dashboard camera card: " + type(error).__name__) from None
    print("PASS authenticated HA dashboard card played advancing video")
