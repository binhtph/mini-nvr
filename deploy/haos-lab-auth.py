"""Sign in as an owner on the disposable Core and return its user ID."""

import asyncio

import aiohttp


async def main():
    async with aiohttp.ClientSession(
        base_url="http://127.0.0.1:8123", timeout=aiohttp.ClientTimeout(total=15)
    ) as client:
        for _ in range(60):
            try:
                async with client.get("/api/onboarding", allow_redirects=False) as response:
                    if response.status == 200 and response.content_type == "application/json":
                        steps = await response.json()
                        if any(step["step"] == "user" and not step["done"] for step in steps):
                            break
            except (aiohttp.ClientError, TimeoutError):
                pass
            await asyncio.sleep(2)
        else:
            raise SystemExit("Core onboarding API did not become ready")
        async with client.post("/api/onboarding/users", allow_redirects=False, json={
            "client_id": CLIENT_ID, "name": "Mini NVR lab owner",
            "username": "nvr_lab_owner", "language": "en", "password": LAB_PASSWORD,
        }) as response:
            if response.status != 200 or response.content_type != "application/json":
                raise SystemExit(f"Core owner creation returned HTTP {response.status} / {response.content_type}")
            code = (await response.json())["auth_code"]
        async with client.post("/auth/token", allow_redirects=False, data={
            "grant_type": "authorization_code", "code": code, "client_id": CLIENT_ID,
        }) as response:
            response.raise_for_status()
            access_token = (await response.json())["access_token"]
        async with client.ws_connect("/api/websocket") as socket:
            assert (await socket.receive_json())["type"] == "auth_required"
            await socket.send_json({"type": "auth", "access_token": access_token})
            assert (await socket.receive_json())["type"] == "auth_ok"
            await socket.send_json({"id": 1, "type": "auth/current_user"})
            message = await socket.receive_json()
            assert message["success"] and message["result"]["is_owner"]
            print(message["result"]["id"])


asyncio.run(main())
