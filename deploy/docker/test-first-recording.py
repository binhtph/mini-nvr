"""Walk the Web UI Quick Start against real Mini NVR services in a Docker lab."""

from datetime import datetime, timezone
import os
import ipaddress
import re
import subprocess
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def main(address, secrets_dir):
    viewer = (secrets_dir / "viewer_password").read_text().strip()
    admin = (secrets_dir / "admin_password").read_text().strip()
    version = Path("VERSION").read_text().strip()
    stage = "Viewer login"
    audio_responses = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.getenv("NVR_TEST_CHROME", "/usr/bin/google-chrome"),
                args=["--autoplay-policy=no-user-gesture-required"],
            )
            page = browser.new_context(
                http_credentials={"username": "viewer", "password": viewer},
                accept_downloads=True,
            ).new_page()
            live_responses = []
            origin = urlsplit(address).netloc

            def track_response(response):
                path = urlsplit(response.url).path
                if path.startswith("/nvr/audio/"):
                    audio_responses.append((path, response.status))
                if path.startswith("/live/"):
                    location = urlsplit(response.headers.get("location", ""))
                    live_responses.append((response.status, path, location.netloc, location.path))

            page.on("response", track_response)
            page.on("dialog", lambda dialog: dialog.accept())
            page.goto(address, wait_until="domcontentloaded")
            expect(page.locator("#releaseVersion")).to_have_text(version)
            expect(page.locator("#footerVersion")).to_have_text(version)
            expect(page.locator("#liveProtocol")).to_have_value("auto")
            page.locator("#liveProtocol").select_option("hls")

            stage = "Admin login and camera registration"
            page.locator("#adminSession").click()
            page.locator("#adminInput").fill(admin)
            page.locator("#adminInput").press("Enter")
            expect(page.locator("#adminSession")).to_have_attribute("data-active", "1")
            page.locator('[data-tab="integrations"]').click()
            stage = "Discovery form persistence and section isolation"
            expect(page.locator('#mqttState')).not_to_be_empty()
            page.locator('#mqttHost').fill('broker.example.invalid')
            page.locator('#mqttPort').fill('1883')
            page.locator('#mqttTls').uncheck()
            page.locator('#mqttUser').fill('lab-view')
            page.locator('#mqttPass').fill(os.urandom(12).hex())
            page.locator('#mqttEnabled').check()
            expect(page.locator('#mqttPass')).to_have_attribute('placeholder', re.compile(r'Đã lưu mật khẩu|Password saved'))
            page.reload()
            expect(page.locator('#mqttHost')).to_have_value('broker.example.invalid')
            expect(page.locator('#mqttPort')).to_have_value('1883')
            expect(page.locator('#mqttUser')).to_have_value('lab-view')
            expect(page.locator('#mqttPass')).to_have_value('')
            expect(page.locator('#mqttTls')).not_to_be_checked()
            stage = "Read saved Discovery configuration after a lab backend restart"
            subprocess.run(["docker", "exec", os.environ["NVR_TEST_CONTAINER"], "supervisorctl",
                            "-c", "/opt/mini-nvr/supervisord.conf", "restart", "backend"],
                           check=True, capture_output=True, timeout=90)
            page.reload()
            expect(page.locator('#adminSession')).to_have_attribute('data-active','0')
            page.locator('#adminSession').click()
            page.locator('#adminInput').fill(admin)
            page.locator('#adminForm button[value="ok"]').click()
            expect(page.locator('#adminSession')).to_have_attribute('data-active','1')
            expect(page.locator('#mqttUser')).to_have_value('lab-view')
            expect(page.locator('#mqttPass')).to_have_attribute('placeholder', re.compile(r'Đã lưu mật khẩu|Password saved'))
            expect(page.locator('#mqttPass')).to_have_value('')
            page.locator('#mqttEnabled').uncheck()
            page.locator('[data-tab="cameras"]').click()
            stage = "Camera registration"
            page.locator("#openAddCamModal").click()
            page.locator("#newLabel").fill("Quick Start fixture")
            page.locator("#newChannel").fill("1")
            page.locator("#newSD").fill("rtsp://testcam:8554/test-sd")
            page.locator("#newHD").fill("rtsp://testcam:8554/test-hd")
            page.locator("#newMode").select_option("OFF")
            page.locator("#addCamera").click()
            expect(page.locator("#configRows")).to_contain_text("Quick Start fixture")

            page.locator('[data-tab="live"]').click()
            audio_badge = page.locator('#liveGrid .tile-flag:text-is("AUD")')
            audible = page.locator('#liveGrid .tile-flag.ok:text-is("AUD")')
            for quality in ("SD", "HD"):
                stage = f"Live {quality}"
                q_btn = page.locator("#liveQuality")
                if q_btn.get_attribute("data-quality") != quality.lower():
                    q_btn.click()
                frame = page.frame_locator(f'#liveGrid iframe[data-quality="{quality.lower()}"]')
                video = frame.locator("video")
                try:
                    video.wait_for(state="attached", timeout=15_000)
                    deadline = time.monotonic() + 40
                    while not video.evaluate("(v) => v.readyState >= 2 && v.videoWidth > 0"):
                        if any(host and host != origin for _, _, host, _ in live_responses):
                            raise AssertionError("HLS redirect changed the client origin")
                        if time.monotonic() >= deadline:
                            raise TimeoutError("No decoded live frame")
                        time.sleep(1)
                except Exception:
                    player = page.locator("#liveGrid .hls-state").first
                    state = player.get_attribute("data-player") if player.count() else "missing"
                    print(f"Live player {quality}: {state}", file=sys.stderr)
                    print(f"Live responses: {live_responses[-16:]}", file=sys.stderr)
                    raise
                if quality == "SD":
                    page.wait_for_function("() => state.status?.cameras[0]?.streams[0]?.tracks.includes('H264')",
                                           timeout=15000)
                    expect(audio_badge).to_have_count(0)
            stage = "G.711 must not show AUD green in the default HLS player"
            page.wait_for_function("""() => state.status?.cameras[0]?.streams[1]?.tracks.includes('G711')""",
                                   timeout=15000)
            expect(audible).to_have_count(0)
            expect(audio_badge).to_have_attribute("title", "HD · Codec nguồn G.711 · Âm thanh chưa phát")
            video.evaluate("v => { v.muted = false; }")
            expect(audible).to_have_count(0)
            assert video.evaluate("v => v.webkitAudioDecodedByteCount === 0")

            stage = "Smart Audio badge follows decoded AAC and mute"
            page.locator("#liveAudio").click()
            relay = page.frame_locator('#liveGrid iframe[src*="mini_nvr_audio"]').locator("video")
            relay.wait_for(timeout=35000)
            relay.evaluate("v => { v.muted = false; }")
            expect(audible).to_be_visible(timeout=30000)
            expect(audible).to_have_attribute("title", "HD · Codec nguồn G.711 · Âm thanh đang phát")
            assert relay.evaluate("v => v.webkitAudioDecodedByteCount > 0")
            relay.evaluate("v => { v.volume = 0; }")
            expect(audible).to_have_count(0)
            relay.evaluate("v => { v.volume = 1; }")
            expect(audible).to_be_visible()
            stage = "Set the relay volume before RTSP reconnect"
            relay.evaluate("v => { v.volume = 0.5; }")
            expect(relay).to_have_js_property("volume", 0.5)
            relay.evaluate("v => { window.parent.preReconnectVideo = v; }")
            stage = "Detect the AAC relay loss while the RTSP publisher is offline"
            publisher = os.environ["NVR_TEST_HD_PUBLISHER"]
            with page.expect_response(lambda r: r.url.endswith("/nvr/audio/start") and r.status >= 400, timeout=60000):
                subprocess.run(["docker", "stop", "--time", "1", publisher], check=True, stdout=subprocess.DEVNULL)
            expect(audible).to_have_count(0)
            stage = "Retry the AAC relay after the RTSP publisher returns"
            with page.expect_response(lambda r: r.url.endswith("/nvr/audio/start") and r.status == 200, timeout=45000):
                subprocess.run(["docker", "start", publisher], check=True, stdout=subprocess.DEVNULL)
            stage = "Preserve volume after RTSP reconnect"
            expect(relay).to_have_js_property("volume", 0.5, timeout=30000)
            expect(relay).to_have_js_property("muted", False)
            stage = "Decode AAC after RTSP reconnect"
            page.wait_for_function("""() => {
                const video=document.querySelector('#liveGrid iframe[src*="mini_nvr_audio"]')
                    ?.contentDocument?.querySelector('video');
                return video!==window.preReconnectVideo && video?.webkitAudioDecodedByteCount>0;
            }""", timeout=30000)
            stage = "Restore green AUD after RTSP reconnect"
            expect(audible).to_have_attribute("title", "HD · Codec nguồn G.711 · Âm thanh đang phát", timeout=15000)
            stage = "Return to HLS and show gray AUD after stopping the relay"
            page.locator("#liveAudio").click()
            expect(audible).to_have_count(0)
            expect(page.locator('#liveGrid iframe[src*="/live/cam01hd/"]')).to_be_visible()
            expect(audio_badge).to_have_attribute("title", "HD · Codec nguồn G.711 · Âm thanh chưa phát", timeout=15000)

            stage = "Smart Live explicitly reports a disabled WebRTC server"
            page.route("**/nvr/live-options", lambda route: route.fulfill(json={"webrtcEnabled": False}))
            page.locator("#liveProtocol").select_option("auto")
            expect(page.locator("#liveGrid .hls-state").last).to_have_text("WebRTC chưa bật trên máy chủ")
            expect(page.locator("#liveGrid .hls-state").first).to_have_text("HLS OK", timeout=30000)
            page.unroute("**/nvr/live-options")

            stage = "WHEP with advancing decoded frames"
            page.locator("#liveProtocol").select_option("rtc")
            expect(page.locator("#liveGrid .hls-state").first).to_have_text("WebRTC OK", timeout=18000)
            rtc_video = page.frame_locator("#liveGrid iframe").locator("video")
            assert rtc_video.evaluate("(v) => v.videoWidth > 0 && v.currentTime > 0")
            expect(audible).to_have_count(0)
            rtc_video.evaluate("v => { v.muted = false; }")
            expect(audible).to_be_visible()
            stage = "Language switch during Live View"
            page.evaluate("window.quickStartLive = document.querySelector('#liveGrid iframe')")
            expect(page.locator("html")).to_have_attribute("lang", "vi")
            page.locator("#uiLanguage").click()
            expect(page.locator("html")).to_have_attribute("lang", "en")
            assert page.evaluate("window.quickStartLive === document.querySelector('#liveGrid iframe')")
            expect(audible).to_have_attribute("title", "HD · Source codec G.711 · Audio playing")

            stage = "One HLS fallback on WHEP signaling failure"
            attempts = []
            def block_whep(route):
                attempts.append(route.request.method)
                route.abort()
            page.route("**/rtc/**", block_whep)
            page.locator("#liveProtocol").select_option("auto")
            page.wait_for_function("""() => {
                const frame=document.querySelector('#liveGrid iframe');
                const video=frame?.contentDocument?.querySelector('video');
                return frame?.contentWindow.location.pathname.startsWith('/live/') &&
                    video?.videoWidth>0 && video.currentTime>0;
            }""", timeout=45000)
            assert attempts.count("POST") == 1
            expect(audible).to_have_count(0)
            page.unroute("**/rtc/**")
            stage = "ICE media blocked after successful WHEP signaling"
            address_ip = ipaddress.IPv4Address(os.environ["NVR_TEST_ICE_IP"])
            assert address_ip.is_private and not address_ip.is_loopback
            # Docker can forward the host listener using DNAT or a userland proxy.
            rules = [["OUTPUT", "-p", "udp", "-d", str(ip), "--dport", "8189", "-j", "DROP"]
                     for ip in (address_ip, urlsplit(address).hostname)]
            installed_rules = []
            try:
                for rule in rules:
                    subprocess.run(["sudo", "iptables", "-I", *rule], check=True)
                    installed_rules.append(rule)
                page.locator("#liveProtocol").select_option("hls")
                with page.expect_response(lambda r: "/rtc/" in r.url and r.request.method=="POST" and r.status==201):
                    page.locator("#liveProtocol").select_option("auto")
                page.wait_for_function("""() => {
                    const f=document.querySelector('#liveGrid iframe');
                    const v=f?.contentDocument?.querySelector('video');
                    return f?.contentWindow.location.pathname.startsWith('/live/') && v?.videoWidth && v.currentTime>0;
                }""",timeout=50000)
                expect(page.locator("#liveGrid .hls-state").last).to_have_text("ICE connection failed")
                expect(audio_badge).to_have_attribute("title", "HD · Source codec G.711 · Audio not playing")
            finally:
                for rule in installed_rules:
                    subprocess.run(["sudo", "iptables", "-D", *rule], check=True)
            stage = "Continuous SD recording"
            page.locator('[data-tab="cameras"]').click()
            page.locator('[data-subtab="cameras"] [data-sub="cam-list"]').click()
            page.locator('[data-cam-menu="cam01"]').click()
            page.locator('#configRows tr', has_text='cam01').get_by_role("button", name=re.compile(r"Sửa camera|Edit camera")).click()
            page.locator("#editMode").select_option("SD")
            started = datetime.now(timezone.utc)
            page.locator("#saveEdit").click()
            # A one-minute segment and the next inventory sample can both be pending.
            expect(page.locator("#configRows tr.stream-child").filter(has_text="cam01").first).to_contain_text("REC", timeout=105_000)

            stage = "Playback of a closed segment"
            page.locator('[data-tab="playback"]').click()
            page.locator("#pbCam").select_option("cam01")
            page.locator("#pbQuality").select_option("sd")
            page.locator("#pbDate").fill(started.strftime("%Y-%m-%d"))
            page.locator("#pbTime").fill(started.strftime("%H:%M:%S"))
            page.locator("#pbTabSegments").click()
            ready = page.locator('#segmentRows tr[data-playable="1"]').first
            deadline = time.monotonic() + 115
            while not ready.is_visible() and time.monotonic() < deadline:
                page.locator("#refreshTimeline").click()
                time.sleep(3)
            expect(ready).to_be_visible()
            ready.click()
            page.locator("#playFile").click()
            page.wait_for_function(
                "() => { const video = document.querySelector('#player'); return video.videoWidth > 0 && video.currentTime > 0.25; }",
                timeout=20_000,
            )

            for stage, selector in (
                ("Download the original recording", 'a[href$="?download=1"]'),
                ("Download the compatible recording", 'a[href$="/compatible"]'),
            ):
                with page.expect_download() as event:
                    ready.locator(selector).click()
                recording = event.value.path()
                assert recording.stat().st_size > 1024
                with recording.open("rb") as clip:
                    assert b"ftyp" in clip.read(32)
            browser.close()
    except Exception as error:
        if audio_responses:
            print(f"Audio HTTP responses: {audio_responses[-12:]}", file=sys.stderr)
        raise SystemExit(f"Quick Start failed during {stage}: {type(error).__name__}") from None
    print(f"PASS {version}: login, camera SD/HD, live, VI/EN, REC SD, playback and MP4 download")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
