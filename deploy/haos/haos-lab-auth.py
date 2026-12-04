"""Onboard a disposable HAOS VM and open Ingress through the Core API."""

import json
import os
import secrets
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from websocket import WebSocketException, create_connection


def request_json(url, data=None, media_type=None, timeout=10):
    headers = {"Content-Type": media_type} if media_type else {}
    with urlopen(Request(url, data=data, headers=headers), timeout=timeout) as response:
        return json.load(response)


def wait_onboarding(ports):
    end = time.monotonic() + 150
    last_status = {}
    while time.monotonic() < end:
        for port in ports:
            origin = f"http://127.0.0.1:{port}"
            try:
                steps = request_json(origin + "/api/onboarding", timeout=4)
                if isinstance(steps, list) and {"step": "user", "done": False} in steps:
                    return port, origin
                last_status[port] = "unexpected onboarding data"
            except HTTPError as error:
                last_status[port] = f"HTTP {error.code}"
            except (URLError, TimeoutError, ValueError):
                last_status[port] = "unavailable or starting"
        time.sleep(3)
    raise SystemExit(f"Core onboarding was not available: {last_status}")


def exchange_code(origin, code):
    token = request_json(origin + "/auth/token", urlencode({
        "client_id": origin + "/", "grant_type": "authorization_code", "code": code,
    }).encode(), "application/x-www-form-urlencoded")
    return token["access_token"]


def authorize(origin):
    setup = request_json(origin + "/api/onboarding/users", json.dumps({
        "client_id": origin + "/", "name": "Mini NVR lab owner", "username": "nvr_lab_owner",
        "password": secrets.token_hex(24), "language": "en",
    }).encode(), "application/json", timeout=30)
    return exchange_code(origin, setup["auth_code"])


def login(origin, username, password):
    payload = {"client_id": origin + "/", "redirect_uri": origin + "/?auth_callback=1",
               "handler": ["homeassistant", None]}
    flow = request_json(origin + "/auth/login_flow", json.dumps(payload).encode(), "application/json")
    credentials = {"client_id": origin + "/", "username": username, "password": password}
    result = request_json(origin + "/auth/login_flow/" + flow["flow_id"],
                          json.dumps(credentials).encode(), "application/json")
    return exchange_code(origin, result["result"])


@contextmanager
def authenticated_api(port, token):
    websocket = create_connection(f"ws://127.0.0.1:{port}/api/websocket", timeout=20)
    try:
        assert json.loads(websocket.recv())["type"] == "auth_required"
        websocket.send(json.dumps({"type": "auth", "access_token": token}))
        assert json.loads(websocket.recv())["type"] == "auth_ok"
        request_id = 0

        def call(command, **payload):
            nonlocal request_id
            request_id += 1
            websocket.send(json.dumps({"id": request_id, "type": command, **payload}))
            reply = json.loads(websocket.recv())
            if reply.get("id") != request_id or not reply.get("success"):
                raise SystemExit(f"HA Core rejected {command}: {reply.get('error', {}).get('code', 'unexpected reply')}")
            return reply["result"]

        yield call
    finally:
        websocket.close()


def open_ingress(port, token, slug):
    with authenticated_api(port, token) as call:
        info = call("supervisor/ingress/info", slug=slug)
        assert info["slug"] == slug and info["state"] == "started"
        session = call("supervisor/ingress/session", slug=slug)["session"]
        print("PASS Home Assistant created an actual Supervisor Ingress session", file=sys.stderr)
        return info["ingress_url"], session


def check_viewer(port, owner, slug):
    origin = f"http://127.0.0.1:{port}"
    username = "nvr_viewer_" + secrets.token_hex(4)
    password = secrets.token_hex(24)
    with authenticated_api(port, owner) as call:
        user = call("config/auth/create", name="Mini NVR test viewer", group_ids=["system-users"])["user"]
        call("config/auth_provider/homeassistant/create", user_id=user["id"], username=username, password=password)
    viewer = login(origin, username, password)
    with authenticated_api(port, viewer) as call:
        panels = call("get_panels")
        assert panels[slug]["title"] == "Mini NVR" and not panels[slug]["require_admin"]
    prefix, session = open_ingress(port, viewer, slug)
    headers = {"Cookie": "ingress_session=" + session, "Origin": origin}
    with urlopen(Request(origin + prefix.rstrip("/") + "/", headers=headers), timeout=10) as response:
        assert response.status == 200 and b'id="releaseVersion"' in response.read()
    headers.update({"X-NVR-Action": "1", "Content-Type": "application/json"})
    try:
        urlopen(Request(origin + prefix.rstrip("/") + "/nvr/mode", data=b"{}", headers=headers), timeout=10)
    except HTTPError as error:
        assert error.code == 403
    else:
        raise AssertionError("HA viewer bypassed Mini NVR Admin")
    print("PASS regular HA user sees the Mini NVR sidebar panel, opens Ingress, and cannot change recording mode",
          file=sys.stderr)


def main():
    work, slug, *ports = sys.argv[1:]
    port, origin = wait_onboarding(ports)
    print(f"PASS fresh Core onboarding endpoint ready through forwarded port {port}", file=sys.stderr)
    try:
        owner = authorize(origin)
        prefix, session = open_ingress(port, owner, slug)
        if os.environ.get("NVR_TEST_VIEWER") == "1":
            check_viewer(port, owner, slug)
    except HTTPError as error:
        raise SystemExit(f"Core onboarding or token exchange returned HTTP {error.code}") from None
    except (AssertionError, KeyError, URLError, ValueError, WebSocketException) as error:
        raise SystemExit(f"Core authentication or Ingress session failed: {type(error).__name__}") from None
    Path(work, f"prefix-{port}").write_text(prefix)
    Path(work, f"session-{port}").write_text(session)
    print(port)


if __name__ == "__main__":
    main()
