"""Onboard a disposable HAOS VM and open Ingress through the Core API."""

import json
import secrets
import sys
import time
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


def authorize(origin):
    client_id = origin + "/"
    setup = request_json(origin + "/api/onboarding/users", json.dumps({
        "client_id": client_id, "name": "Mini NVR lab owner", "username": "nvr_lab_owner",
        "password": secrets.token_hex(24), "language": "en",
    }).encode(), "application/json", timeout=30)
    token = request_json(origin + "/auth/token", urlencode({
        "client_id": client_id, "grant_type": "authorization_code", "code": setup["auth_code"],
    }).encode(), "application/x-www-form-urlencoded")
    return token["access_token"]


def open_ingress(port, token, slug):
    websocket = create_connection(f"ws://127.0.0.1:{port}/api/websocket", timeout=20)
    try:
        assert json.loads(websocket.recv())["type"] == "auth_required"
        websocket.send(json.dumps({"type": "auth", "access_token": token}))
        assert json.loads(websocket.recv())["type"] == "auth_ok"
        print("PASS HA Core owner obtained a token and authenticated to the WebSocket API", file=sys.stderr)

        def call(request_id, command):
            websocket.send(json.dumps({"id": request_id, "type": command, "slug": slug}))
            reply = json.loads(websocket.recv())
            if reply.get("id") != request_id or not reply.get("success"):
                raise SystemExit(f"HA Core rejected {command}: {reply.get('error', {}).get('code', 'unexpected reply')}")
            return reply["result"]

        info = call(1, "supervisor/ingress/info")
        assert info["slug"] == slug and info["state"] == "started"
        session = call(2, "supervisor/ingress/session")["session"]
        print("PASS Home Assistant created an actual Supervisor Ingress session", file=sys.stderr)
        return info["ingress_url"], session
    finally:
        websocket.close()


def main():
    work, slug, *ports = sys.argv[1:]
    port, origin = wait_onboarding(ports)
    print(f"PASS fresh Core onboarding endpoint ready through forwarded port {port}", file=sys.stderr)
    try:
        prefix, session = open_ingress(port, authorize(origin), slug)
    except HTTPError as error:
        raise SystemExit(f"Core onboarding or token exchange returned HTTP {error.code}") from None
    except (AssertionError, KeyError, URLError, ValueError, WebSocketException) as error:
        raise SystemExit(f"Core authentication or Ingress session failed: {type(error).__name__}") from None
    Path(work, f"prefix-{port}").write_text(prefix)
    Path(work, f"session-{port}").write_text(session)
    print(port)


if __name__ == "__main__":
    main()
