"""Shared v1.15 water-only operation and receipt validation."""

import os
import re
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


TARGET_READS = {"get_nutrition_targets", "get_nutrition_trends"}
NUTRITION_READS = TARGET_READS | {"search_supplements", "preview_nutrition_enrichment", "search_foods", "get_nutrition_day"}
NUTRITION_WRITES = {"log_supplement", "revise_supplement", "undo_supplement", "apply_nutrition_adjustment", "rollback_nutrition_adjustment", "log_meal", "log_beverage", "revise_entry", "remove_entry", "enrich_nutrition_entry", "rollback_nutrition_enrichment"}


# Public references are lookup evidence, never diary entries or automatic estimates.
# USDA SR Legacy nutrient 1057, mg per 100 g (including brewed liquids).
_CAFFEINE_USDA = {
    "brewed coffee": (171890, 40),
    "brewed decaf coffee": (171889, 1),
    "espresso": (171891, 212),
    "brewed black tea": (173227, 20),
    "brewed green tea": (171917, 12),
    "milk chocolate": (167587, 20),
    "white chocolate": (167571, 0),
    "dark chocolate 45 59": (170271, 43),
    "dark chocolate 60 69": (170272, 86),
    "dark chocolate 70 85": (170273, 80),
}
_CAFFEINE_ALIASES = {
    "coffee brewed": "brewed coffee", "regular brewed coffee": "brewed coffee",
    "decaf coffee brewed": "brewed decaf coffee", "decaffeinated brewed coffee": "brewed decaf coffee",
    "tea black brewed": "brewed black tea", "tea green brewed": "brewed green tea",
    "chocolate white": "white chocolate",
    "black tea brewed": "brewed black tea", "green tea brewed": "brewed green tea",
    "espresso coffee": "espresso", "coffee espresso": "espresso",
    "red bull": "red bull energy drink", "red bull original": "red bull energy drink",
    "red bull energy drink 250 ml": "red bull energy drink", "red bull 250ml": "red bull energy drink",
    "monster energy": "monster energy original green", "monster energy original": "monster energy original green",
    "monster energy original green 16 fl oz": "monster energy original green",
    "trader joes chai mints": "trader joes chai tea mints",
    "trader joes green tea mints": "trader joes green tea infused mints",
}
_CAFFEINE_LABELS = {
    "red bull energy drink": (80, 250, "https://www.redbull.com/int-en/energydrink/products/red-bull-energy-drink"),
    "monster energy original green": (160, 16 * 29.5735295625,
                                      "https://www.monsterenergy.com/en-us/energy-drinks/monster-energy/original-green/"),
}
_TEA_MINTS = {
    "trader joes chai tea mints": "https://www.traderjoes.com/home/products/pdp/chai-tea-mints-074888",
    "trader joes green tea infused mints": "https://www.aldireviewer.com/trader-joes-chai-tea-mints-and-green-tea-infused-mints/",
}


def _words(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower().replace("’", "").replace("'", "")))


def caffeine_lookup(query, result, source):
    """Keep matching catalogue items separate from public preparation/label references."""
    if source == "recipes":
        return result
    words = _words(query)
    key = _CAFFEINE_ALIASES.get(words, words)
    if query.strip().lower() == "chocolate, milk":
        key = "milk chocolate"
    for band in ("45 59", "60 69", "70 85"):
        if words in (f"{band} dark chocolate", f"{band} cacao dark chocolate",
                     f"dark chocolate {band} cacao", f"dark chocolate {band} cacao solids", f"chocolate dark {band} cacao solids"):
            key = f"dark chocolate {band}"
    if key in _CAFFEINE_USDA:
        fdc, mg = _CAFFEINE_USDA[key]
        ref = dict(mg=mg, basis="g", per=100, state="sourced", confidence="high",
                   method="USDA SR Legacy reference per 100 g. Mark any proxy for another product estimated.",
                   source=f"https://fdc.nal.usda.gov/food-details/{fdc}/nutrients")
    elif key in _CAFFEINE_LABELS and source != "usda":
        mg, ml, url = _CAFFEINE_LABELS[key]
        ref = dict(mg=mg, basis="serving", per=1, serving_ml=ml, state="sourced", confidence="high",
                   method="Manufacturer serving. Verify original formula, market and size before scaling.", source=url)
    elif key in _TEA_MINTS and source != "usda":
        ref = dict(mg=None, state="unknown", confidence="low", source=_TEA_MINTS[key],
                   method="Tea ingredient only. No verified mg per mint. Omit caffeine unless better evidence is available.")
    elif key in ("coffee", "tea", "chocolate", "dark chocolate", "energy drink", "black tea", "green tea"):
        choices = [name for name in _CAFFEINE_USDA if key in name]
        if key == "coffee":
            choices.append("espresso")
        if key == "energy drink" and source != "usda":
            choices.extend(_CAFFEINE_LABELS)
        return {**result, "items": _matching_items(result["items"], words),
                "caffeine_queries": choices,
                "caffeine_guidance": "Specify preparation, cocoa percentage or exact product. No default dose."}
    else:
        return result
    return {**result, "items": _matching_items(result["items"], words),
            "caffeine_reference": {"name": key, **ref}}


def _matching_items(items, words):
    # The catalogue uses fuzzy substring search (e.g. 'tea' can match 'steak').
    required = set(words.split()) & {"coffee", "tea", "chocolate", "espresso", "red", "bull", "monster", "energy", "mints"}
    return [item for item in items
            if required <= set(_words(f"{item.get('brand') or ''} {item.get('name') or ''}").split())]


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
        if op in TARGET_READS and result.get("timezone") != args["timezone"]:
            raise ValueError("Mismatched timezone")
        if op in TARGET_READS | {"get_nutrition_day"} and result.get("diary_date") != args["diary_date"]:
            raise ValueError("Mismatched day")
        if op in TARGET_READS:
            target_context(result, config.owner)
        if preview:
            result = preview_fields(args, result["items"])
        elif op == "search_foods":
            result = caffeine_lookup(args["query"], result, args.get("source"))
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


def activity_context(rows, day, zone):
    """One aggregate per local day. Never sum overlapping devices or add burn to targets."""
    limits = {"active_kcal": 6000, "resting_kcal": 5000, "weight_kg": 500,
              "exercise_minutes": 1440, "walking_steps": 100000, "completed_workouts": 30}
    values = {k: set() for k in limits}
    partial = False
    for row in rows:
        if row.get("date") != day or row.get("timezone") != zone:
            continue
        if row.get("complete") is not True:
            partial = True
            continue
        for key, limit in limits.items():
            value = row.get(key)
            if value is None:
                continue
            if type(value) not in (int, float) or not 0 <= value <= limit or (
                key in ("weight_kg", "resting_kcal") and value == 0
            ) or (key in ("completed_workouts", "walking_steps") and type(value) is not int):
                partial = True
                continue
            values[key].add(value)
    return {"values": {k: next(iter(v)) for k, v in values.items() if len(v) == 1},
            "conflicts": [k for k, v in values.items() if len(v) > 1], "partial": partial}


def target_context(result, owner):
    import json
    profile = {}
    if path := os.environ.get("NUTRITION_PROFILE_FILE"):
        source = Path(path)
        if source.is_symlink() or not source.is_file() or source.stat().st_mode & 0o077:
            raise ValueError("Use a private regular nutrition profile")
        profile = json.loads(source.read_text())
        if not owner or profile.get("owner_id") != owner:
            raise ValueError("Wrong profile owner")
    day = result["day"]
    effective = day["targets"] or {}
    defaults = profile.get("baseline", {})
    allowed = ("energy", "protein", "carbohydrate", "fat", "fibre", "fibre_max", "water", "caffeine")
    result["provisional"] = {k: defaults[k] for k in allowed if k in defaults and k not in effective
                             and type(defaults[k]) in (int, float) and 0 <= defaults[k] < float("inf") and (defaults[k] or k == "caffeine")
                             and not (k == "fibre_max" and "fibre" in effective)}
    rows = profile.get("activity", [])
    result["activity"] = activity_context(rows, result["diary_date"], result["timezone"])
    for item in result["items"]:
        item["activity"] = activity_context(rows, item["diary_date"], result["timezone"])

    completed = [item["kcal"] for item in result["items"] if item["complete"] and item["kcal"] is not None]
    weights = [item["trend_kg"] for item in result["items"] if item.get("trend_kg") is not None]
    if result["items"]:
        result["week" if len(result["items"]) <= 7 else "period"] = {
            "days": len(result["items"]), "complete_days": len(completed),
            "mean_kcal": sum(completed) / len(completed) if completed else None,
            "trend_change_kg": weights[-1] - weights[0] if len(weights) > 1 else None,
            "weigh_ins": sum(item.get("weight_kg") is not None for item in result["items"]),
        }
    delta = day.get("delta", 0)
    reason = "manual day override" if day.get("swapped") else "configured daily schedule"
    explanation = [f"The {reason} changes the base by {delta:+g} kcal." if delta
                   else "No daily calorie adjustment applies."]
    explanation.append("Workout energy is not added again.")
    if result.get("paused"):
        explanation.append("Adjustments are paused.")
    elif not result["ready"]:
        explanation.append("Insufficient complete intake or weight evidence. Keep the current target.")
    elif result["eligible"]:
        explanation.append("The maintenance estimate and selected pace support a preview. No change is automatic.")
    else:
        explanation.append("Keep the current target until the next eligible check-in.")
    result["explanation"] = " ".join(explanation)
