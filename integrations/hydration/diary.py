"""Shared v1.15 water-only operation and receipt validation."""

import os
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import httpx


def https_setting(name):
    value = os.environ[name]
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError(f"{name} must be a fixed HTTPS URL")
    return value


def private_token(path):
    if path.stat().st_mode & 0o077:
        raise ValueError("Make the credential file private (chmod 600)")
    value = path.read_text().strip()
    if not value or any(ch.isspace() for ch in value):
        raise ValueError("Invalid credential file")
    return value


def water_token():
    token = private_token(Path(os.environ["WATER_TOKEN_FILE"]))
    if not token.startswith("on_"):
        raise ValueError("Enter an OpenNutrition token in the private file")
    return token


def validate_date(day, zone):
    today = datetime.now(zone).date()
    if not today - timedelta(days=6) <= day <= today:
        raise ValueError("Choose a local date within the past six days or today")


class DiaryFailure(ValueError):
    def __init__(self, message, outcome):
        super().__init__(message)
        self.outcome = outcome


async def record_water(client, origin, token, payload):
    try:
        response = await client.post(
            origin + "/api/v1/integration/hydration",
            json=payload,
            headers={"Authorization": "Bearer " + token},
            follow_redirects=False,
        )
        response.raise_for_status()
        receipt = response.json()
        if (
            not isinstance(receipt, dict)
            or type(receipt.get("amount_ml")) is not int
            or any(receipt.get(k) != v for k, v in payload.items())
        ):
            raise ValueError
        UUID(receipt["entry_id"])
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        if code in (400, 401, 403, 404, 422):
            outcome = "failed"
        elif code >= 500 or code in (408, 429):
            outcome = "retry"
        else:
            outcome = "needs_review"
        raise DiaryFailure(f"Diary returned HTTP {code}. Retain the request ID.", outcome) from None
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise DiaryFailure(
            "Diary receipt unconfirmed. Retry with the same request ID and values.", "retry"
        ) from None
    return {"diary": "recorded", **payload, "entry_id": receipt["entry_id"], "healthkit": "unverified"}


NUTRITION_READS = {"preview_nutrition_enrichment", "search_foods", "get_nutrition_day"}
NUTRITION_WRITES = {"log_meal", "log_beverage", "revise_entry", "remove_entry", "enrich_nutrition_entry", "rollback_nutrition_enrichment"}


async def nutrition_exchange(client, config, job):
    """Accept only a response bound to this operation, record, revision and phase."""
    op, phase, args = job["operation"], job["state"], job["payload"]
    if op not in NUTRITION_READS | NUTRITION_WRITES or phase not in {"queued", "diary_recorded"}:
        raise ValueError("Unknown nutrition job")
    if args["request_id"] != job["request_id"]:
        raise ValueError("Mismatched request")
    preview = op == "preview_nutrition_enrichment"
    if op in NUTRITION_READS and phase != "queued":
        raise ValueError("Invalid read phase")
    diary_op = "search_foods" if preview else op
    diary_args = args
    if preview:
        diary_args = {key: args[key] for key in ("request_id", "query", "source") if key in args}
    response = await client.post(
        config.diary + "/api/v1/integration/nutrition/" + diary_op,
        json={"phase": phase, "args": diary_args}, headers={"Authorization": "Bearer " + config.token},
        follow_redirects=False,
    )
    if response.status_code == 409:
        raise DiaryFailure("Revision or request conflict", "conflict")
    if response.status_code in (400, 401, 403, 404, 422):
        raise DiaryFailure("Diary declined operation", "failed" if phase == "queued" else "needs_review")
    response.raise_for_status()
    r = response.json()
    expected = "read_back_verified" if op in NUTRITION_READS or phase == "diary_recorded" else "diary_recorded"
    if r.get("operation") != diary_op or r.get("request_id") != args["request_id"] or r.get("state") != expected:
        raise ValueError("Unconfirmed receipt")
    if op in NUTRITION_READS:
        result = r["result"]
        if not isinstance(result, dict) or not isinstance(result.get("items"), list):
            raise ValueError("Invalid read result")
        if op == "get_nutrition_day" and result.get("diary_date") != args["diary_date"]:
            raise ValueError("Mismatched day")
        if preview:
            result = preview_fields(args, result["items"])
        return {"outcome": expected, "result": result}
    rev = args.get("expected_revision", 0) + 1
    if r.get("record_id") != args["record_id"] or type(r.get("revision")) is not int or r["revision"] != rev:
        raise ValueError("Mismatched record or revision")
    return {"outcome": expected, "revision": rev}


def preview_fields(args, matches):
    """Use the historical planner on an unsaved, single-basis draft. No diary write."""
    from nutrition_repair_plan import plan_repairs

    draft_id = args["request_id"]
    entry = {
        "record_id": draft_id, "entry_id": draft_id, "revision": 1,
        "name": args["name"], "brand": args.get("brand"), "amount": 1, "unit": args["basis"],
        "basis": args["basis"], "basis_factor": 1, "basis_nutrients": args["known_nutrients"],
        "nutrients": args["known_nutrients"], "field_evidence": {}, "food_id": args.get("food_id"),
        "recipe_id": args.get("recipe_id"), "captured_from": args.get("captured_from"),
    }
    proposed = plan_repairs({"items": [entry]}, lambda *_: matches, historical=False)
    return {
        "basis": args["basis"],
        "items": [{"nutrients": change["nutrients"], "field_evidence": change["field_evidence"]}
                  for record in proposed.records for change in record["changes"]],
        "findings": [{k: v for k, v in finding.items() if k in {"reason", "field"}} for finding in proposed.findings],
    }
