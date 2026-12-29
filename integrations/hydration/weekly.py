"""Optional private weekly timer. No write without separate target authorization."""
import asyncio
import os
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4, uuid5, NAMESPACE_URL
from zoneinfo import ZoneInfo

import httpx

from diary import https_setting, private_token, nutrition_exchange


async def weekly(client, config, day, timezone, approved_record):
    async def call(op, args, phase="queued"):
        return await nutrition_exchange(client, config, dict(
            operation=op, request_id=args["request_id"], state=phase, payload=args))

    period = dict(diary_date=day, timezone=timezone)
    result = (await call("get_nutrition_targets", dict(period, request_id=str(uuid4()))))["result"]
    if not approved_record or not result["eligible"] or not result["proposal"]:
        return "recommendation_only"
    # Each manual target creates a new row. Require renewed approval after manual changes.
    if result["record_id"] != approved_record or result["paused"]:
        return "review_required"
    last = result["last_change"]
    if last and (last["after"] != result["base"] or last["reason"].startswith("Reverted")):
        return "review_required"
    args = dict(period, request_id=str(uuid5(NAMESPACE_URL, result["preview_hash"])),
                record_id=approved_record, expected_revision=result["revision"], preview_hash=result["preview_hash"])
    await call("apply_nutrition_adjustment", args)
    return (await call("apply_nutrition_adjustment", args, "diary_recorded"))["outcome"]


async def main():
    timezone = os.environ["NUTRITION_TIMEZONE"]
    day = datetime.now(ZoneInfo(timezone)).date().isoformat()
    config = SimpleNamespace(owner=os.getenv("WATER_OWNER_ID"), diary=https_setting("WATER_DIARY_URL"),
                             token=private_token(Path(os.environ["TARGET_TOKEN_FILE"])))
    async with httpx.AsyncClient(trust_env=False) as client:
        print(await weekly(client, config, day, timezone, os.getenv("AUTO_APPROVED_RECORD")))


if __name__ == "__main__":
    asyncio.run(main())
