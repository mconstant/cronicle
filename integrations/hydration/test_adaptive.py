import unittest
from diary import activity_context


class Adaptive(unittest.TestCase):
    def test_synthetic_macros(self):
        self.assertEqual(4 * (120 + 225) + 9 * 80, 2100)

    def test_optional_aggregates(self):
        day, zone = "2025-11-02", "America/New_York"
        def context(*rows):
            return activity_context(rows, day, zone)
        self.assertEqual(context()["values"], {})
        row = dict(date=day, timezone=zone, complete=True, walking_steps=0, completed_workouts=1)
        self.assertEqual(context(row, row)["values"]["completed_workouts"], 1)
        self.assertEqual(context(row)["values"]["walking_steps"], 0)
        self.assertEqual(context(dict(row, complete=False))["values"], {})
        self.assertEqual(context(dict(row, date="2025-11-03"))["values"], {})
        self.assertEqual(context(dict(row, timezone="UTC"))["values"], {})
        self.assertEqual(context(row, dict(row, completed_workouts=2))["conflicts"], ["completed_workouts"])
        self.assertTrue(context(dict(row, active_kcal=100000))["partial"])


class Weekly(unittest.IsolatedAsyncioTestCase):
    async def test_separate_grant_and_readback(self):
        from unittest.mock import patch
        from weekly import weekly
        state = dict(eligible=True, proposal={"energy": 2200}, record_id="approved", paused=False,
                     last_change=None, revision=1, preview_hash="a"*64)
        with patch("weekly.nutrition_exchange") as exchange:
            exchange.return_value = {"result": state}
            args = (None, None, "2025-03-09", "America/New_York")
            self.assertEqual(await weekly(*args, None), "recommendation_only")
            self.assertEqual(await weekly(*args, "other"), "review_required")
            self.assertEqual(exchange.await_count, 2)
            exchange.side_effect = [{"result": state}, {"outcome": "diary_recorded"},
                                    {"outcome": "read_back_verified"}]
            self.assertEqual(await weekly(*args, "approved"), "read_back_verified")
            write, verify = [c.args[2] for c in exchange.await_args_list[-2:]]
            self.assertEqual(write["payload"], verify["payload"])
            self.assertEqual(verify["state"], "diary_recorded")
