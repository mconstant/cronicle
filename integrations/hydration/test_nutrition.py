"""Reject unbound receipts before forwarding any verification to the Site."""

import unittest
from uuid import uuid4

import httpx

from diary import DiaryFailure, caffeine_lookup, nutrition_exchange
from poller import WorkerConfig


class CaffeineLookupTest(unittest.TestCase):
    def test_queries_require_matching_product_and_basis(self):
        for name, mg in (("brewed decaf coffee", 1), ("espresso", 212), ("tea green brewed", 12),
                         ("70–85% dark chocolate", 80), ("white chocolate", 0)):
            ref = caffeine_lookup(name, {"items": []}, "usda")["caffeine_reference"]
            self.assertEqual((ref["mg"], ref["per"], ref["basis"]), (mg, 100, "g"))
        for name in ("Trader Joe’s green tea mints", "Trader Joe's chai mints"):
            ref = caffeine_lookup(name, {"items": []}, None)["caffeine_reference"]
            self.assertEqual((ref["state"], ref["mg"]), ("unknown", None))
        for name in ("chocolate milk", "caffeine-free coffee", "Red Bull Sugarfree",
                     "Monster Energy Ultra", "tea", "coffee", "dark chocolate", "cold brew concentrate"):
            self.assertNotIn("caffeine_reference", caffeine_lookup(name, {"items": []}, None))
        self.assertNotIn("caffeine_reference", caffeine_lookup("Red Bull", {"items": []}, "usda"))
        self.assertNotIn("caffeine_reference", caffeine_lookup("espresso", {"items": []}, "recipes"))

    def test_substring_hits_do_not_stand_in_for_tea_or_energy_drinks(self):
        for query, wrong, right in (("tea", "Steak", "Black tea"), ("Red Bull", "Red pepper", "Red Bull Original")):
            result = caffeine_lookup(query, {"items": [{"name": wrong}, {"name": right}]}, "catalogue")
            self.assertEqual(result["items"], [{"name": right}])
        self.assertIn("brewed black tea", caffeine_lookup("tea", {"items": []}, None)["caffeine_queries"])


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

    async def test_draft_preview_reuses_field_planner_and_never_writes_diary(self):
        config = WorkerConfig("https://site.test", "https://diary.test", "owner", "svc", "poll", "on_fixture")
        rid, fid = str(uuid4()), str(uuid4())
        args = {"request_id": rid, "query": "Fixture beans", "name": "Fixture beans", "food_id": fid,
                "basis": "g", "known_nutrients": {"energy": 200}}
        job = {"request_id": rid, "payload": args, "operation": "preview_nutrition_enrichment", "state": "queued"}
        async def route(req):
            self.assertEqual(req.url.path, "/api/v1/integration/nutrition/search_foods")
            return httpx.Response(200, json={"request_id": rid, "operation": "search_foods",
                "state": "read_back_verified", "result": {"items": [
                    {"foodId": str(uuid4()), "name": "Fixture drink", "basisUnit": "g", "nutrients": {"caffeine": 999}},
                    {"foodId": fid, "name": "Fixture beans", "source": "usda", "sourceId": "fixture",
                     "basisUnit": "g", "nutrients": {"energy": 200, "caffeine": 32, "fibre": 10}}]}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(route)) as client:
            preview = await nutrition_exchange(client, config, job)
        self.assertEqual(preview["result"]["items"][0]["nutrients"], {"caffeine": 32, "fibre": 10})
        self.assertEqual(preview["result"]["items"][0]["field_evidence"]["caffeine"]["state"], "sourced")
        self.assertEqual(preview["result"]["basis"], "g")
