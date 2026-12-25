"""Exercise discovery, authorization, delivery and error receipts without a real diary."""
import os
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from server import build_server


class WaterMCP(unittest.IsolatedAsyncioTestCase):
    async def test_private_write(self):
        issuer = "https://id.example.test"
        resource = "https://water.example.test/mcp"
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        with tempfile.TemporaryDirectory() as directory:
            secret = Path(directory, "water")
            secret.touch(mode=0o600)
            secret.write_text("on_fixture")
            settings = dict(WATER_TOKEN_FILE=str(secret), WATER_RESOURCE=resource, WATER_ISSUER=issuer,
                            WATER_OWNER_SUB="fixture", WATER_CLIENT_ID="test-client", WATER_TIMEZONE="UTC",
                            WATER_JWKS_URL=issuer + "/keys", WATER_DIARY_URL="https://diary.example.test")
            with patch.dict(os.environ, settings):
                server = build_server()
            app = server.streamable_http_app()
            async with app.router.lifespan_context(app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8785",
                headers={"accept": "application/json, text/event-stream"},
            ) as client:
                rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
                self.assertEqual((await client.post("/mcp", json=rpc)).status_code, 401)
                claims = dict(iss=issuer, aud=resource, exp=int(time.time()) + 60, sub="fixture",
                              azp="test-client", scope="hydration:write")
                with patch("jwt.PyJWKClient.get_signing_key_from_jwt", return_value=SimpleNamespace(key=key.public_key())):
                    for invalid in ({"sub": "someone-else"}, {"aud": "other"}, {"scope": "summary:read"},
                                    {"azp": "wrong-client"}, {"exp": 1}):
                        client.headers["Authorization"] = "Bearer " + jwt.encode(claims | invalid, key, algorithm="RS256")
                        self.assertEqual((await client.post("/mcp", json=rpc)).status_code, 401)
                    client.headers["Authorization"] = "Bearer " + jwt.encode(claims, key, algorithm="RS256")
                    listing = (await client.post("/mcp", json=rpc)).json()
                    self.assertEqual([t["name"] for t in listing["result"]["tools"]], ["log_water"])
                    args = dict(amount_ml=250, diary_date=date.today().isoformat(), request_id=str(uuid4()))
                    rpc.update(method="tools/call", params={"name": "log_water", "arguments": args})
                    record = dict(amount_ml=250, date=args["diary_date"], request_id=args["request_id"], entry_id=str(uuid4()))
                    request = httpx.Request("POST", "https://diary.example.test/api/v1/integration/hydration")
                    with patch("server.httpx.AsyncClient.post", return_value=httpx.Response(201, json=record, request=request)) as send:
                        result = await client.request("POST", "/mcp", json=rpc)
                        self.assertFalse(result.json()["result"].get("isError"), result.json()["result"].get("content"))
                        receipt = result.json()["result"]["structuredContent"]
                        self.assertEqual(receipt["entry_id"], record["entry_id"])
                        self.assertEqual(receipt["healthkit"], "unverified")
                        send.assert_awaited_once_with(str(request.url), json={k: v for k, v in record.items() if k != "entry_id"},
                                                      headers={"Authorization": "Bearer on_fixture"}, follow_redirects=False)
                    with patch("server.httpx.AsyncClient.post", side_effect=httpx.ReadTimeout("fixture")):
                        result = await client.request("POST", "/mcp", json=rpc)
                        self.assertTrue(result.json()["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
