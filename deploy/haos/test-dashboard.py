"""Sign in as the disposable owner and watch the configured Generic Camera card."""
import sys
import time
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
        # The HA card can replace its first video element when transport negotiation ends.
        # Sample the current element and keep each baseline on that element itself.
        deadline=time.monotonic()+75
        while time.monotonic()<deadline:
            if video.evaluate("""v=>{
                const frames=v.getVideoPlaybackQuality().totalVideoFrames;
                if (!v.videoWidth || !Number.isFinite(v.currentTime)) return false;
                const baseline=v._labBaseline ??= {frames, time:v.currentTime};
                return v.videoWidth>0 && frames>baseline.frames+1 && v.currentTime>baseline.time+0.2;
            }"""):
                break
            time.sleep(0.4)
        else:
            raise TimeoutError("No advancing decoded frames in the current camera card")
        browser.close()


if __name__ == "__main__":
    try:
        check(sys.argv[1], sys.argv[2])
    except Exception as error:
        raise SystemExit("HA dashboard camera card: " + type(error).__name__) from None
    print("PASS authenticated HA dashboard card played advancing video")
