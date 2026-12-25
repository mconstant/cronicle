"""Exercise a crash between the diary write and lease acknowledgment with fixtures."""

import unittest
from datetime import datetime
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
from poller import cycle, WorkerConfig


class PollerTest(unittest.IsolatedAsyncioTestCase):
    def test_unit_loads_private_runtime_credentials(self):
        from diary import private_token

        unit = Path(__file__).parent / "sites/cronicle-water-worker.service"
        directives = [line.split("=", 1) for line in unit.read_text().splitlines() if "=" in line]
        runtime_dir = dict(directives)["RuntimeDirectory"]
        self.assertEqual(dict(directives)["RuntimeDirectoryMode"], "0700")
        expected = {
            "WATER_TOKEN_FILE": "diary-token",
            "WATER_POLLER_FILE": "site-poller",
            "WATER_SERVICE_FILE": "site-service",
        }
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / runtime_dir).mkdir(mode=0o700)
            credentials = base / "credentials"
            credentials.mkdir()
            for name in expected.values():
                source = credentials / name
                source.write_text("fixture-" + name)
                source.chmod(0o440)
                with self.assertRaises(ValueError):
                    private_token(source)

            env = {}
            for key, value in directives:
                expanded = value.replace("%d/", str(credentials) + "/").replace("%t/", tmp + "/")
                if key == "ExecStartPre":
                    subprocess.run(shlex.split(expanded), check=True)
                elif key == "Environment":
                    env.update(item.split("=", 1) for item in shlex.split(expanded))
            for variable, name in expected.items():
                path = Path(env[variable])
                self.assertEqual(path.parent, base / runtime_dir)
                self.assertEqual(private_token(path), "fixture-" + name)

    async def test_lost_ack_reuses_upstream_key(self):
        import json
        from time import time

        rid, entry = str(uuid4()), str(uuid4())
        leases, upstream, attempts, acknowledgments = [], {}, [], []
        local = datetime.now(ZoneInfo("America/New_York")).date().isoformat()

        def respond(request):
            body = json.loads(request.content)
            if request.url.host == "site.example.test":
                self.assertEqual(request.headers["X-Cronicle-Poller"], "poll-fixture")
                self.assertEqual(request.headers["OAI-Sites-Authorization"], "Bearer service-fixture")
                self.assertNotIn("Authorization", request.headers)
                if request.url.path == "/worker/claim":
                    leases.append(str(uuid4()))
                    return httpx.Response(
                        200,
                        json={
                            "job": {
                                "amount_ml": 296,
                                "diary_date": local,
                                "request_id": rid,
                                "lease_id": leases[-1],
                                "expires_at": int(time() * 1000) + 900000,
                                "lease_until": int(time() * 1000) + 60000,
                            }
                        },
                    )
                self.assertEqual(request.url.path, "/worker/ack")
                if len(leases) == 1:
                    raise httpx.ReadTimeout("synthetic lost ack")
                acknowledgments.append(body)
                return httpx.Response(200, json={"state": "diary_recorded"})
            self.assertEqual(str(request.url), "https://diary.example.test/api/v1/integration/hydration")
            self.assertNotIn("X-Cronicle-Poller", request.headers)
            self.assertNotIn("OAI-Sites-Authorization", request.headers)
            self.assertEqual(request.headers["Authorization"], "Bearer on_fixture")
            attempts.append(body)
            return httpx.Response(
                201, json=upstream.setdefault(body["request_id"], {**body, "entry_id": entry})
            )

        config = WorkerConfig(
            "https://site.example.test",
            "https://diary.example.test",
            "owner",
            "service-fixture",
            "poll-fixture",
            "on_fixture",
        )
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            with self.assertRaises(httpx.ReadTimeout):
                await cycle(config, client)
            await cycle(config, client)
        self.assertEqual(len(upstream), 1)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0], attempts[1])
        self.assertEqual(
            acknowledgments,
            [
                {
                    "request_id": rid,
                    "lease_id": leases[-1],
                    "outcome": "diary_recorded",
                    "entry_id": entry,
                }
            ],
        )

    async def test_untrusted_receipts_and_redirects(self):
        from diary import DiaryFailure, record_water

        payload = {"request_id": str(uuid4()), "amount_ml": 1, "date": "2026-11-01"}
        for status, body, outcome in [
            (200, {**payload, "entry_id": "not-an-id"}, "retry"),
            (201, {**payload, "amount_ml": True, "entry_id": str(uuid4())}, "retry"),
            (201, {**payload, "date": "2026-11-02", "entry_id": str(uuid4())}, "retry"),
            (307, {}, "needs_review"),
            (409, {}, "needs_review"),
            (403, {}, "failed"),
            (503, {}, "retry"),
        ]:
            with self.subTest(status=status, outcome=outcome):

                def respond(req):
                    self.assertEqual(req.url.host, "diary.invalid")
                    return httpx.Response(
                        status, json=body, headers={"Location": "https://other.invalid/"}
                    )

                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(respond), follow_redirects=True
                ) as client:
                    with self.assertRaises(DiaryFailure) as error:
                        await record_water(client, "https://diary.invalid", "on_fixture", payload)
                    self.assertEqual(error.exception.outcome, outcome)

    def test_worker_validation(self):
        from time import time
        from poller import normalized_id, water_payload

        now = int(time() * 1000)
        day = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
        job = {
            "amount_ml": 1,
            "diary_date": day,
            "request_id": str(uuid4()),
            "lease_id": str(uuid4()),
            "expires_at": now + 900000,
            "lease_until": now + 60000,
        }
        for extra in (
            {"amount_ml": True},
            {"amount_ml": 5001},
            {"amount_ml": 0},
            {"diary_date": "20000101"},
            {"diary_date": "2000-01-01"},
            {"lease_until": now + 100},
            {"expires_at": now},
            {"origin": "https://other.invalid"},
            {"expires_at": now + 86400000},
        ):
            with self.subTest(fields=list(extra)), self.assertRaises(ValueError):
                water_payload({**job, **extra}, now)
        with self.assertRaises(ValueError):
            normalized_id("not-a-uuid")
