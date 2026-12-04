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
    mqtt_settings = {"port": 8883, "status": "disabled"}

    def mock(route):
        path = route.request.url.removeprefix("http://nvr.test")
        if path in ("/", "/nvr.js", "/nvr.css"):
            file = "index.html" if path == "/" else path[1:]
            route.fulfill(path=root / file)
        elif path == "/nvr/status":
            route.fulfill(json=fixture)
        elif path == "/nvr/integration/mqtt":
            data = route.request.post_data_json
            mqtt_requests.append(data)
            mqtt_settings.update({k: v for k, v in data.items() if k != "password"})
            route.fulfill(json=mqtt_settings)
        elif path.startswith("/live/"):
            route.fulfill(content_type="text/html", body="<video id='video'></video>")
        else:
            route.fulfill(content_type="application/json", body=json.dumps({"active": True}))

    page.route("http://nvr.test/**", mock)
    page.goto("http://nvr.test/")
    nav = page.locator('button[data-tab="live"]')
    language = page.locator("#uiLanguage")
    expect(nav).to_have_text("Xem trực tiếp")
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
    expect(nav).to_have_text("Xem trực tiếp")
    page.reload()
    expect(page.locator("html")).to_have_attribute("lang", "vi")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.locator('button[data-tab="configuration"]').click()
    page.get_by_text("Home Assistant MQTT Discovery", exact=True).click()
    tls = page.get_by_role("checkbox", name="Dùng TLS")
    port = page.locator("#mqttPort")
    expect(tls).to_be_checked()
    expect(port).to_have_value("8883")
    tls.focus()
    tls.press("Space")
    expect(port).to_have_value("1883")
    page.locator("#mqttHost").fill("broker.example.invalid")
    page.locator("#mqttEnable").click()
    expect(page.locator("#mqttState")).to_have_text("disabled")
    assert mqtt_requests[-1]["tls"] is False and mqtt_requests[-1]["port"] == 1883
    tls.check()
    expect(port).to_have_value("8883")
    port.fill("8884")
    tls.uncheck()
    expect(port).to_have_value("8884")
    page.locator("#mqttRead").click()
    expect(port).to_have_value("1883")
    expect(tls).not_to_be_checked()
    language.click()
    expect(page.get_by_role("checkbox", name="Use TLS")).not_to_be_checked()
    expect(port).to_have_value("1883")
    assert mqtt_requests[-1] == {}
    assert not errors, errors
    print("PASS Chromium VI/EN, keyboard, live iframe identity, mobile widths, theme preference and MQTT transport")
