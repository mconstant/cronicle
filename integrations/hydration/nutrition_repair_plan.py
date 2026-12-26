"""Select missing, supported fields from matched nutrition evidence."""

from dataclasses import dataclass
from math import isclose, isfinite
import re
import unicodedata
from uuid import UUID


# Canonical OpenNutrition registry codes eligible for connector enrichment.
ENRICHABLE = frozenset("""
fibre sugars added_sugars starch saturated_fat monounsaturated_fat polyunsaturated_fat trans_fat
omega3_ala omega3_epa omega3_dha cholesterol sodium potassium calcium magnesium
phosphorus iron zinc copper manganese selenium iodine vitamin_a vitamin_b1
vitamin_b2 vitamin_b3 vitamin_b5 vitamin_b6 vitamin_b7 vitamin_b9 vitamin_b12
vitamin_c vitamin_d vitamin_e vitamin_k caffeine creatine
""".split())
INTAKE_FIELDS = ENRICHABLE | {"energy", "protein", "carbohydrate", "fat", "water", "alcohol"}
BASIS = {"g", "ml", "serving"}
GENERIC_ANCHORS = {"energy", "protein", "carbohydrate", "fat", "fibre", "sodium"}
BEVERAGE_REVIEW = re.compile(
    r"\b(coffee|espresso|latte|tea|matcha|cola|pre[ -]?workout|energy drink|smoothie|shake)\b",
    re.IGNORECASE,
)
OWNER_EVIDENCE = re.compile(r"\b(owner|user|self[ -]report|correction|corrected)\b", re.IGNORECASE)
STATES = {"confirmed", "sourced", "estimated", "declared_zero", "trace"}
MANUAL_KEYS = {
    "entry_id", "record_id", "name", "amount", "unit", "entry_basis",
    "source_basis", "source_units_per_entry_basis", "basis_evidence",
    "source", "method", "confidence", "nutrients",
}


@dataclass
class Proposal:
    records: list
    findings: list


def number(value, maximum=100_000):
    return (
        type(value) in (int, float)
        and 0 <= value <= maximum
        and isfinite(value)
    )


def same_number(left, right):
    return isclose(left, right, rel_tol=1e-7, abs_tol=1e-9)


def text(value, limit=120):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def canonical_uuid(value):
    try:
        identifier = UUID(value)
        return str(identifier) == value and identifier.version in range(1, 9)
    except (AttributeError, TypeError, ValueError):
        return False


def normalized(value):
    if not isinstance(value, str):
        return ""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def manual_matches(entry, selection):
    return (
        entry["record_id"] == selection["record_id"]
        and entry["name"] == selection["name"]
        and entry.get("amount") == selection["amount"]
        and entry.get("unit") == selection["unit"]
        and entry.get("basis") == selection["entry_basis"]
    )


def manual_fields(selection):
    factor = selection["source_units_per_entry_basis"]
    if (
        selection["source_basis"] not in BASIS or not number(factor) or factor <= 0
        or (selection["source_basis"] == selection["entry_basis"] and factor != 1
            and selection["source_basis"] != "serving")
        or not text(selection["source"]) or not text(selection["method"])
        or not text(selection["basis_evidence"])
        or selection["confidence"] not in {"low", "medium", "high"}
        or not isinstance(selection["nutrients"], dict)
    ):
        raise ValueError("Invalid private evidence basis, source or confidence.")
    method = selection["method"]
    if factor != 1 or selection["source_basis"] != selection["entry_basis"]:
        method = f"{method} [{selection['basis_evidence']}]"
        if not text(method):
            raise ValueError("Keep the combined source method and basis evidence within 120 characters.")
    for code, field in selection["nutrients"].items():
        if not isinstance(field, dict) or not {"amount", "state"} <= field.keys() <= {"amount", "state", "low", "high"}:
            raise ValueError("Invalid private evidence field.")
        confidence = selection["confidence"]
        if field["state"] not in STATES or not number(field["amount"]):
            raise ValueError("Supply a supported evidence state and a nonnegative finite amount.")
        if field["state"] == "declared_zero" and field["amount"] != 0:
            raise ValueError("Declared-zero evidence must supply zero.")
        if field["state"] == "trace" and field["amount"] != 0:
            raise ValueError("Trace evidence must supply zero as its recorded amount.")
        amount = field["amount"] * factor
        evidence = {"source": selection["source"], "method": method, "confidence": confidence, "state": field["state"]}
        if not number(amount):
            raise ValueError("Converted nutrient amount exceeds the diary range.")
        if "low" in field:
            if not number(field["low"]) or field["low"] > field["amount"] or not number(field["low"] * factor):
                raise ValueError("Invalid lower evidence bound.")
            evidence["low"] = field["low"] * factor
        if "high" in field:
            if not number(field["high"]) or field["high"] < field["amount"] or not number(field["high"] * factor):
                raise ValueError("Invalid upper evidence bound.")
            evidence["high"] = field["high"] * factor
        yield code, amount, evidence


def catalogue_matches(entry, match):
    if not isinstance(match, dict) or normalized(entry["name"]) != normalized(match.get("name")):
        return False
    if entry.get("brand") and normalized(entry["brand"]) != normalized(match.get("brand")):
        return False
    if entry.get("recipe_id"):
        return (
            entry["recipe_id"] == match.get("recipeId")
            and bool(entry.get("captured_from"))
            and entry["captured_from"] == match.get("capturedFrom")
        )
    anchors = []
    if entry.get("food_id") and match.get("foodId"):
        anchors.append(entry["food_id"] == match["foodId"])
    if entry.get("source") and match.get("source") != entry["source"]:
        return False
    if entry.get("source_id") and entry.get("source") and match.get("sourceId"):
        anchors.append(entry["source_id"] == match["sourceId"])
    return bool(anchors) and all(anchors)


def catalogue_fields(entry, match, note, *, inferred=False):
    if match.get("basisUnit") != entry["basis"]:
        note("catalogue_basis_requires_evidence")
        return
    if entry["basis"] == "serving" and (
        not entry.get("captured_from") or entry["captured_from"] != match.get("capturedFrom")
    ):
        note("catalogue_serving_requires_evidence")
        return
    source = f"{match.get('source') or 'catalogue'}: {match.get('sourceId') or match.get('foodId')}"
    if not text(source):
        note("catalogue_source_requires_evidence")
        return
    nutrients, flags = match.get("nutrients"), match.get("flags", {})
    if not isinstance(nutrients, dict) or not isinstance(flags, dict):
        note("invalid_catalogue_fields")
        return
    original = entry["basis_nutrients"]
    different = [
        code for code, amount in nutrients.items()
        if code in original and flags.get(code) not in {"partial", "trace", "estimated"}
        and number(original[code]) and number(amount)
        and not same_number(amount, original[code])
    ]
    if different:
        for code in sorted(different):
            note("catalogue_conflicts_with_recorded_value", code)
        return
    for code, amount in nutrients.items():
        flag = flags.get(code)
        if inferred and code == "caffeine":
            note("caffeine_requires_identity", code)
            continue
        if not number(amount) or flag == "partial" or (flag == "trace" and amount != 0):
            note("catalogue_field_incomplete", code)
            continue
        state = {
            "trace": "trace", "estimated": "estimated",
            "derived": "estimated", "calculated": "estimated",
        }.get(flag, "declared_zero" if amount == 0 else "sourced")
        if inferred:
            if amount == 0:
                note("inferred_zero_requires_identity", code)
                continue
            state = "estimated"
        yield code, amount, {
            "state": state,
            "source": source,
            "method": ("Inferred exact unbranded USDA name, preparation and matching original basis"
                       if inferred else "Exact catalogue identity and original nutrient basis"),
            "confidence": "medium" if inferred or state == "estimated" else "high",
        }


def generic_reference(entry, matches):
    exact = [
        match for match in matches if isinstance(match, dict)
        and normalized(match.get("name")) == normalized(entry["name"])
        and match.get("source") == "usda" and match.get("sourceId")
        and not match.get("brand")
    ]
    if len(exact) != 1:
        return None
    match = exact[0]
    values = match.get("nutrients", {})
    if (
        entry["basis"] != match.get("basisUnit") or not isinstance(values, dict)
        or not any(
            number(entry["basis_nutrients"].get(code)) and entry["basis_nutrients"][code] > 0
            and number(values.get(code)) and same_number(entry["basis_nutrients"][code], values[code])
            for code in GENERIC_ANCHORS
        )
    ):
        return None
    return match


def review_suggestions(matches):
    return [
        {"name": match.get("name"), "source": match.get("source"), "source_id": match.get("sourceId"),
         "basis": match.get("basisUnit")}
        for match in matches[:8] if isinstance(match, dict)
    ]


def plan_repairs(day, search, manual=(), *, historical=True):
    """Group eligible additions by logical record while retaining existing entry IDs."""
    eligible = ENRICHABLE if historical else INTAKE_FIELDS
    findings = []
    selections = {}
    for selection in manual:
        if not isinstance(selection, dict) or selection.keys() != MANUAL_KEYS or not canonical_uuid(selection["entry_id"]):
            raise ValueError("Invalid private evidence row.")
        selection = selection, list(manual_fields(selection))
        selections.setdefault(selection[0]["entry_id"], []).append(selection)
    changes_by_record = {}
    revisions = {}
    blocked_records = set()
    search_cache = {}
    def lookup(name, source):
        query = name, source
        if query not in search_cache:
            search_cache[query] = search(*query)
        return search_cache[query]

    for entry in day["items"]:
        entry_id = entry["entry_id"]
        record_id = entry.get("record_id")

        def note(reason, code=None, *, suggestions=None):
            finding = {"entry_id": entry_id, "record_id": record_id, "reason": reason}
            if code is not None:
                finding["field"] = code
            if suggestions:
                finding["suggestions"] = suggestions
            findings.append(finding)

        selected = selections.pop(entry_id, [])
        if not canonical_uuid(record_id):
            note("unlinked_entry")
            continue
        revision = entry.get("revision")
        if type(revision) is not int or not 0 < revision <= 2_147_483_646:
            note("invalid_record_revision")
            blocked_records.add(record_id)
            continue
        if revisions.setdefault(record_id, revision) != revision:
            note("mixed_record_revision")
            blocked_records.add(record_id)
            continue
        if (entry.get("basis") not in BASIS or not number(entry.get("basis_factor"), maximum=1e9)
                or entry["basis_factor"] <= 0 or not isinstance(entry.get("basis_nutrients"), dict)
                or not isinstance(entry.get("nutrients"), dict) or not isinstance(entry.get("field_evidence"), dict)):
            note("original_basis_unavailable")
            continue

        candidates = []
        for selection, fields in selected:
            if manual_matches(entry, selection):
                candidates.extend(fields)
            else:
                note("stored_identity_differs_from_selected_evidence")
        if entry.get("food_id") or entry.get("recipe_id") or (entry.get("source") and entry.get("source_id")):
            source = "recipes" if entry.get("recipe_id") else ("usda" if entry.get("source") == "usda" else "catalogue")
            if text(entry.get("name")):
                results = lookup(entry["name"], source)
                matches = [m for m in results if catalogue_matches(entry, m)]
                if len(matches) == 1:
                    candidates.extend(catalogue_fields(entry, matches[0], note))
                else:
                    note("catalogue_ambiguous" if matches else "catalogue_identity_unmatched",
                         suggestions=review_suggestions(results))
        elif (
            not selected and entry.get("source") in {"cronicle", "custom"} and not entry.get("brand")
            and text(entry.get("name")) and len(normalized(entry["name"]).split()) >= 2
        ):
            results = lookup(entry["name"], "usda")
            unsafe_variant = (
                entry["basis"] not in {"g", "ml"} or entry.get("consumed_ml") is not None
                or entry.get("meal_slot") == "drinks" or BEVERAGE_REVIEW.search(entry["name"])
            )
            generic = None if unsafe_variant else generic_reference(entry, results)
            if generic is None:
                note("generic_match_requires_review", suggestions=review_suggestions(results))
            else:
                candidates.extend(catalogue_fields(entry, generic, note, inferred=True))

        if not candidates:
            note("no_usable_source")
            continue
        fields_by_code = {}
        for code, amount, evidence in candidates:
            if code not in eligible:
                continue
            if code in entry["basis_nutrients"] or code in entry["nutrients"]:
                recorded = entry["basis_nutrients"].get(code)
                if number(recorded) and not same_number(recorded, amount):
                    note("source_conflicts_with_recorded_value", code)
                continue
            if code == "caffeine" and (
                (amount > 0 and (entry.get("contains_caffeine") is False or entry.get("water_method") == "plain_water"))
                or (amount == 0 and entry.get("contains_caffeine") is True)
            ):
                note("existing_caffeine_classification", code)
                continue
            stored_evidence = entry["field_evidence"].get(code)
            if (
                stored_evidence and (
                    stored_evidence.get("state") != "unknown"
                    or OWNER_EVIDENCE.search(f"{stored_evidence.get('source', '')} {stored_evidence.get('method', '')}")
                )
            ) or entry.get("nutrient_flags", {}).get(code) == "trace":
                note("existing_evidence", code)
                continue
            fields_by_code.setdefault(code, []).append((amount, evidence))
        nutrients, field_evidence = {}, {}
        for code, offers in sorted(fields_by_code.items()):
            amount, evidence = offers[0]
            if any(
                not same_number(amount, value)
                or (value == 0 and (other["state"] == "trace") != (evidence["state"] == "trace"))
                or not other.get("low", value) <= amount <= other.get("high", value)
                or not evidence.get("low", amount) <= value <= evidence.get("high", amount)
                for value, other in offers[1:]
            ):
                note("source_conflict", code)
                continue
            nutrients[code], field_evidence[code] = amount, evidence
        if nutrients:
            changes_by_record.setdefault(record_id, []).append({
                "entry_id": entry_id, "nutrients": nutrients, "field_evidence": field_evidence,
            })
    findings.extend({"entry_id": entry_id, "reason": "selected_entry_not_in_day"} for entry_id in sorted(selections))

    return Proposal([
        {"record_id": record_id, "expected_revision": revisions[record_id], "changes": changes}
        for record_id, changes in sorted(changes_by_record.items()) if record_id not in blocked_records
    ], findings)
