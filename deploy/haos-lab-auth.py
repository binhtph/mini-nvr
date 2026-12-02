"""Resolve a disposable HA owner through the public sign-in API."""

import asyncio
import base64
import json

import aiohttp


async def main():
    code = json.loads(base64.b64decode(ONBOARDING))["auth_code"]
    async with aiohttp.ClientSession(
        base_url="http://127.0.0.1:8123", timeout=aiohttp.ClientTimeout(total=25)
    ) as client:
        async with client.post("/auth/token", data={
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
