"""Reject unbound receipts before forwarding any verification to the Site."""

import unittest
from uuid import uuid4

import httpx

from diary import DiaryFailure, nutrition_exchange
from poller import WorkerConfig


class NutritionReceiptTest(unittest.IsolatedAsyncioTestCase):
    async def test_readback_requires_matching_request_record_and_revision(self):
        config = WorkerConfig("https://site.test", "https://diary.test", "owner", "svc", "poll", "on_fixture")
        request_id, record_id = str(uuid4()), str(uuid4())
        args = {"request_id": request_id, "record_id": record_id, "expected_revision": 4}
        job = {"request_id": request_id, "payload": args, "operation": "revise_entry", "state": "diary_recorded"}
        receipt = {
            "request_id": request_id, "record_id": record_id, "operation": "revise_entry",
            "revision": 5, "state": "read_back_verified",
        }
        for change in ({"record_id": str(uuid4())}, {"request_id": str(uuid4())}, {"revision": 4},
                       {"operation": "log_meal"}, {"state": "diary_recorded"}):
            with self.subTest(change=change):
                def respond(req):
                    self.assertEqual(req.url.path, "/api/v1/integration/nutrition/revise_entry")
                    self.assertEqual(req.headers["Authorization"], "Bearer on_fixture")
                    self.assertNotIn("X-Cronicle-Poller", req.headers)
                    return httpx.Response(200, json={**receipt, **change})

                async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
                    with self.assertRaises(ValueError):
                        await nutrition_exchange(client, config, job)

    async def test_day_result_and_conflict_are_bound_to_the_operation(self):
        config = WorkerConfig("https://site.test", "https://diary.test", "owner", "svc", "poll", "on_fixture")
        request_id = str(uuid4())
        args = {"request_id": request_id, "diary_date": "2026-01-01"}
        job = {"request_id": request_id, "payload": args, "operation": "get_nutrition_day", "state": "queued"}
        wrong_date = {
            "request_id": request_id, "operation": "get_nutrition_day", "state": "read_back_verified",
            "result": {"items": [], "diary_date": "2026-01-02"},
        }
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=wrong_date))) as client:
            with self.assertRaises(ValueError):
                await nutrition_exchange(client, config, job)
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(409))) as client:
            with self.assertRaises(DiaryFailure) as error:
                await nutrition_exchange(client, config, job)
            self.assertEqual(error.exception.outcome, "conflict")
