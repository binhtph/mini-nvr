#!/usr/bin/env python3
"""Exercise the language switch without reconnecting live streams."""
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

fixture_source = Path("selftest-ui.py").read_text(encoding="utf-8")
fixture_namespace = {}
exec(fixture_source.split("with sync_playwright() as p:")[0], fixture_namespace)
fixture = fixture_namespace["fixture"]
fixture["cameras"][0]["label"] = "Cổng nhà"
fixture["forecast"]["estimatedRetentionSeconds"] = 14.1 * 3600
fixture["cpuTemperature"] = None
fixture["archiveStorage"] = [{"id":"example","label":"Kho lạnh","kind":"nas"}]
root = Path("web")
with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium"),
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    mqtt_requests = []
    mqtt_settings = {"port": 8883, "status": "unconfigured"}
    gallery_settings = {"enabled": True, "days": 7, "mib": 64}
    auth = {"active": True, "idleMinutes": 60}

    def mock(route):
        path = route.request.url.removeprefix("http://nvr.test")
        if path in ("/", "/nvr.js", "/nvr.css"):
            file = "index.html" if path == "/" else path[1:]
            route.fulfill(path=root / file)
        elif path == "/nvr/status":
            route.fulfill(json=fixture)
        elif path == "/nvr/system/services":
            route.fulfill(json={"state":"succeeded","target":"backend","message":
                "Restart thành công; dịch vụ và API đã phục hồi. Kiểm tra camera/recording riêng."})
        elif path == "/nvr/system/diagnostics":
            route.fulfill(json={"text":"Báo cáo gốc", "truncated":True})
        elif path == "/nvr/auth/status":
            route.fulfill(json=auth)
        elif path == "/nvr/auth/idle-timeout":
            auth["idleMinutes"] = route.request.post_data_json["minutes"]
            route.fulfill(json={"idleMinutes":auth["idleMinutes"]})
        elif path == "/nvr/integration/mqtt":
            data = route.request.post_data_json
            mqtt_requests.append(data)
            mqtt_settings.update({k: v for k, v in data.items() if k != "password"})
            if data.get("enabled"):
                mqtt_settings.update(status="connecting", passwordSet=bool(data.get("password")) or mqtt_settings.get("passwordSet", False))
            route.fulfill(json=mqtt_settings)
        elif path == "/nvr/gallery/settings":
            route.fulfill(json=gallery_settings)
        elif path == "/nvr/gallery/config":
            gallery_settings.update(route.request.post_data_json)
            route.fulfill(json=gallery_settings)
        elif path.startswith("/live/"):
            route.fulfill(content_type="text/html", body="<video id='video'></video>")
        else:
            route.fulfill(content_type="application/json", body=json.dumps({"active": True}))

    page.route("http://nvr.test/**", mock)
    page.goto("http://nvr.test/")
    nav = page.locator('button[data-tab="live"]')
    language = page.locator("#uiLanguage")
    expect(nav).to_have_text("Trực tiếp")
    page.locator("#uiThemeButton").click()
    page.locator('[data-theme-choice="light"]').click()
    page.locator(".tile iframe").first.wait_for()
    page.evaluate("window.liveFrame = document.querySelector('.tile iframe')")
    language.focus()
    language.press("Enter")
    expect(nav).to_have_text("Live View")
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    expect(page.locator("#liveGrid")).to_contain_text("Cổng nhà")
    page.evaluate("notice('Camera không hợp lệ.', true)")
    expect(page.locator("#notice")).to_have_text("Invalid camera.")
    assert page.evaluate("document.querySelector('.tile iframe') === window.liveFrame")
    page.locator("#liveFilterMoreBtn").click()
    expect(page.locator("#applyLiveFilter")).to_have_text("Apply")
    page.keyboard.press("Escape")
    for width in (360, 390):
        page.set_viewport_size({"width": width, "height": 800})
        for locale in ("en", "vi"):
            if page.locator("html").get_attribute("lang") != locale:
                language.press("Space")
            expect(page.locator("html")).to_have_attribute("lang", locale)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            expect(page.locator("#notice")).to_have_text(
                "Invalid camera." if locale == "en" else "Camera không hợp lệ."
            )
    language.press("Space")
    page.reload()
    expect(nav).to_have_text("Live View")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    language.click()
    expect(nav).to_have_text("Trực tiếp")
    page.reload()
    expect(page.locator("html")).to_have_attribute("lang", "vi")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.locator('button[data-tab="integrations"]').click()
    tls = page.locator("#mqttTls")
    clear_password = page.locator("#mqttClear")
    port = page.locator("#mqttPort")
    expect(page.locator("#mqttState")).to_have_text("Chưa cấu hình")
    tls.focus()
    tls.press("Space")
    expect(port).to_have_value("1883")
    tls.press("Space")
    expect(port).to_have_value("8883")
    tls.press("Space")
    expect(port).to_have_value("1883")
    expect(page.locator("#mqttTransportHint")).to_have_count(0)
    clear_password.press("Space")
    expect(clear_password).to_be_checked()
    clear_password.press("Space")
    expect(clear_password).not_to_be_checked()
    page.locator("#mqttHost").fill("broker.example.invalid")
    page.locator("#mqttUser").fill("lab-account")
    page.locator("#mqttPass").fill("temporary-fixture")
    page.locator("#mqttEnabled").check()
    expect(page.locator("#mqttPass")).to_have_attribute("placeholder", "Đã lưu mật khẩu")
    expect(page.locator("#mqttPass")).to_have_value("")
    assert mqtt_requests[-1]["tls"] is False and mqtt_requests[-1]["port"] == 1883
    page.reload()
    page.locator('button[data-tab="integrations"]').click()
    expect(page.locator("#mqttHost")).to_have_value("broker.example.invalid")
    expect(page.locator("#mqttUser")).to_have_value("lab-account")
    expect(tls).not_to_be_checked()
    expect(port).to_have_value("1883")
    page.locator("#mqttUser").fill("edited-account")
    page.locator('button[data-tab="cameras"]').click()
    page.locator('button[data-tab="integrations"]').click()
    page.locator("#uiThemeButton").click()
    page.locator('[data-theme-choice="dark"]').click()
    page.evaluate("mqttDiscovery(undefined,true)")
    language.click()
    expect(page.get_by_role("checkbox", name="TLS")).to_be_visible()
    expect(page.get_by_role("checkbox", name="Clear password")).to_be_visible()
    expect(page.locator("#mqttRefresh")).to_have_accessible_name("Refresh MQTT status")
    expect(page.locator("#mqttSave")).to_have_text("Save settings")
    expect(page.locator("#integrationsMeta")).to_have_text("MQTT Discovery · 1 backup destination")
    expect(page.locator("#storageMeta")).to_contain_text("est. 14.1 hr")
    expect(page.locator("#mqttUser")).to_have_value("edited-account")
    with page.expect_response(lambda r: r.url.endswith("/integration/mqtt") and r.request.post_data_json.get("enabled") is True):
        page.locator("#mqttSave").click()
    expect(page.locator("#mqttPass")).to_have_attribute("placeholder", "Password saved")
    assert mqtt_requests[-1]["username"] == "edited-account" and "password" not in mqtt_requests[-1]
    assert "temporary-fixture" not in page.evaluate("JSON.stringify(localStorage)")
    expect(page.locator('button[data-tab="cameras"]')).to_have_text("Camera & Recording")
    expect(page.locator('button[data-tab="storage"]')).to_have_text("Storage & Backup")
    page.locator('button[data-tab="cameras"]').click()
    page.locator('[data-sub="cam-events"]').click()
    expect(page.locator('#eventCheck')).to_have_text("Check ISAPI")
    expect(page.locator('#cameras').get_by_text("Event snapshots",exact=True)).to_be_visible()
    delay = page.get_by_role("spinbutton", name="Capture after (seconds)")
    expect(delay).to_have_value("0")
    delay.fill("10")
    page.evaluate("loadGallerySettings()")
    expect(delay).to_have_value("10")
    with page.expect_response(lambda r: r.url.endswith("/gallery/config")):
        page.locator("#gallerySave").click()
    assert gallery_settings["delaySeconds"] == 10
    page.reload()
    page.locator('button[data-tab="cameras"]').click()
    page.locator('[data-sub="cam-events"]').click()
    expect(delay).to_have_value("10")
    language.click()
    expect(page.get_by_role("spinbutton", name="Chụp sau (giây)")).to_have_value("10")
    language.click()
    page.locator('#sbBackend').click()

    temperature = page.locator("#hostDetails .temperature-detail")
    expect(temperature.locator("strong")).to_have_text("N/A")
    expect(temperature.locator("small")).to_have_text("· No compatible sensor")
    language.click()
    expect(temperature.locator("small")).to_have_text("· Không có cảm biến phù hợp")
    language.click()
    page.evaluate("refreshStatus()")
    expect(temperature.locator("small")).to_have_text("· No compatible sensor")
    expect(page.locator('#restartBackend')).to_have_text("Restart Backend")
    expect(page.locator('#restartMediaMTX')).to_have_text("Restart MediaMTX")
    expect(page.locator('#serviceJobStatus')).to_have_text(
        "Backend · Succeeded — Restart succeeded. The service and API have recovered. Check cameras and recording separately."
    )
    page.locator('#systemDiagnostics').click()
    expect(page.locator('#diagnosticsStatus')).to_have_text("Not run.")
    page.locator('#runDiagnostics').click()
    expect(page.locator('#diagnosticsStatus')).to_have_text("Report truncated (size limit).")
    expect(page.locator('#diagnosticsReport')).to_have_text("Báo cáo gốc")
    language.click()
    expect(page.locator('#diagnosticsStatus')).to_have_text("Báo cáo chưa đầy đủ (giới hạn dung lượng).")
    expect(page.locator('#diagnosticsReport')).to_have_text("Báo cáo gốc")
    language.click()
    page.locator('#systemSettings').click()
    idle = page.locator("#adminIdleMinutes")
    expect(idle).to_have_accessible_name("Admin idle timeout")
    expect(idle).to_have_value("60")
    idle.select_option("0")
    with page.expect_response(lambda r: r.url.endswith("/auth/idle-timeout")):
        page.locator('#saveAdminIdle').press('Enter')
    expect(page.locator("#notice")).to_have_text("Admin idle timeout saved.")
    page.reload()
    expect(page.get_by_label("Admin idle timeout")).to_have_value("0")
    expect(idle.locator("option:checked")).to_have_text("No idle lock")
    language.click()
    expect(page.get_by_label("Tự khóa phiên Admin")).to_have_value("0")
    expect(idle.locator("option:checked")).to_have_text("Không khóa khi không thao tác")
    assert not errors, errors
    print("PASS Chromium VI/EN, keyboard, live iframe identity, mobile widths, theme preference and MQTT transport")
