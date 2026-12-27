"""One-time private nutrition enrichment, with fenced queue replay and day verification."""

import argparse
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from nutrition_repair_plan import canonical_uuid, number, plan_repairs, same_number, text


ENRICH = "enrich_nutrition_entry"
ROLLBACK = "rollback_nutrition_enrichment"
DAY = "get_nutrition_day"
SEARCH = "search_foods"
STATUS = "get_nutrition_status"
TOOLS = {DAY, SEARCH, STATUS, ENRICH}
WAITING = {"queued", "diary_recorded"}
VERIFIED = "read_back_verified"
UNRESOLVED = {"failed", "conflict", "needs_review", "expired", "result_expired"}
REPO = Path(__file__).resolve().parents[2]
UTC = timezone.utc


class RepairBlocked(Exception):
    """The operator must reconcile a safety gate or a private receipt."""


class VerificationError(RepairBlocked):
    """Observed diary state differs from the planned projection."""


class DayChanged(RepairBlocked):
    """A later page failed the Site's day version fence."""


def now():
    return datetime.now(UTC)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def read_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def private_path(value, *, exists=True, export=False):
    path = Path(value)
    if not path.is_absolute() or path != path.resolve() or path.is_relative_to(REPO):
        raise RepairBlocked("Use absolute, non-symlink paths outside the checkout.")
    parent = path.parent.stat()
    if parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise RepairBlocked("Use a directory owned by the operator with mode 0700.")
    if path.exists():
        if export:
            raise RepairBlocked("Choose a new report path.")
        info = path.stat()
        if (
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077 or info.st_nlink != 1
        ):
            raise RepairBlocked("Private input and state files must be owned regular files with mode 0600.")
    elif exists:
        raise RepairBlocked("A required private file is missing.")
    return path


def private_json(path):
    with private_path(path).open(encoding="utf-8") as stream:
        value = json.load(stream, parse_constant=lambda _: None)
    if not isinstance(value, dict):
        raise RepairBlocked("Expected a private JSON object.")
    return value


class Job:
    def __init__(self, path, *, create=True):
        self.path = private_path(path, exists=not create)

    def __enter__(self):
        self.lock = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise RepairBlocked("Another operator process holds this job.") from error
            self.db = sqlite3.connect(self.path)
            try:
                self.db.row_factory = sqlite3.Row
                self.db.executescript("""
                    PRAGMA journal_mode=DELETE;
                    PRAGMA synchronous=FULL;
                    CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS writes (
                        request_id TEXT PRIMARY KEY,
                        payload TEXT NOT NULL,
                        rollback_request_id TEXT NOT NULL,
                        state TEXT NOT NULL DEFAULT 'prepared',
                        issued_at TEXT
                    );
                    CREATE TABLE IF NOT EXISTS receipts (
                        id INTEGER PRIMARY KEY,
                        request_id TEXT NOT NULL REFERENCES writes(request_id),
                        observed_at TEXT NOT NULL,
                        receipt TEXT NOT NULL
                    );
                """)
            except BaseException:
                self.db.close()
                raise
        except BaseException:
            os.close(self.lock)
            raise
        return self

    def __exit__(self, *_):
        try:
            self.db.close()
        finally:
            os.close(self.lock)

    def get(self, key):
        row = self.db.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else None

    def store(self, key, value):
        self.db.execute("INSERT INTO metadata VALUES (?,?)", (key, canonical(value)))

    @property
    def plan_id(self):
        return self.get("plan_id")

    def prepare(self, identity, baseline, proposal):
        if self.plan_id:
            raise RepairBlocked("This one-time job already has a persisted plan.")
        plan_id = str(uuid4())
        payloads = [
            {"request_id": str(uuid4()), "diary_date": baseline["diary_date"], **record}
            for record in proposal.records
        ]
        if any(len(canonical(payload).encode()) > 32768 for payload in payloads):
            raise RepairBlocked("One planned record exceeds the repair payload limit. Review it before planning again.")
        with self.db:
            self.store("plan_id", plan_id)
            self.store("identity", identity)
            self.store("baseline", baseline)
            self.store("findings", proposal.findings)
            self.store("planned_at", now().isoformat())
            self.db.executemany(
                "INSERT INTO writes(request_id,payload,rollback_request_id) VALUES (?,?,?)",
                [(payload["request_id"], canonical(payload), str(uuid4())) for payload in payloads],
            )
        return plan_id

    def writes(self):
        return [
            {**dict(row), "payload": json.loads(row["payload"])}
            for row in self.db.execute("SELECT * FROM writes ORDER BY rowid")
        ]

    def mark_issued(self, request_id):
        with self.db:
            updated = self.db.execute(
                "UPDATE writes SET state='issued',issued_at=? WHERE request_id=? AND state='prepared'",
                (now().isoformat(), request_id),
            )
            if updated.rowcount != 1:
                raise RepairBlocked("Expected one prepared request.")

    def receipt(self, request_id, receipt, *, classify=True):
        state = receipt["state"]
        with self.db:
            self.db.execute(
                "INSERT INTO receipts(request_id,observed_at,receipt) VALUES (?,?,?)",
                (request_id, now().isoformat(), canonical(receipt)),
            )
            if classify and state in {VERIFIED} | UNRESOLVED:
                self.db.execute("UPDATE writes SET state=? WHERE request_id=?", (state, request_id))

    def receipts(self):
        return [
            {**dict(row), "receipt": json.loads(row["receipt"])}
            for row in self.db.execute("SELECT request_id,observed_at,receipt FROM receipts ORDER BY id")
        ]


def validate_receipt(receipt, op, request_id, payload=None):
    if not isinstance(receipt, dict):
        raise RepairBlocked("Invalid Site receipt.")
    state = receipt.get("state")
    if state == "unknown" and set(receipt) == {"state"}:
        return state
    if state not in WAITING | UNRESOLVED | {VERIFIED}:
        raise RepairBlocked("Invalid Site receipt state.")
    if receipt.get("operation") != op or receipt.get("request_id") != request_id:
        raise RepairBlocked("The Site returned a receipt for a different request.")
    if payload and receipt.get("record_id") != payload["record_id"]:
        raise RepairBlocked("The Site receipt refers to a different record.")
    if payload and state in {"diary_recorded", VERIFIED} and (
        type(receipt.get("revision")) is not int or receipt["revision"] != payload["expected_revision"] + 1
    ):
        raise RepairBlocked("The Site receipt has an unexpected record revision.")
    return state


class DayReader:
    def __init__(self, call, pause=time.sleep, timeout=100):
        self.call = call
        self.pause = pause
        self.timeout = timeout

    def read(self, op, args):
        request_id = str(uuid4())
        deadline = time.monotonic() + self.timeout
        response = self.call(op, {"request_id": request_id, **args})
        validate_receipt(response, op, request_id)
        while True:
            receipt = self.call(STATUS, {"request_id": request_id})
            state = validate_receipt(receipt, op, request_id)
            if state == VERIFIED and isinstance(receipt.get("result"), dict):
                return receipt["result"]
            if state == "conflict" and op == DAY and "expected_day_version" in args:
                raise DayChanged("The day changed during pagination.")
            if state not in WAITING or time.monotonic() >= deadline:
                raise RepairBlocked("A fresh Site read did not verify.")
            self.pause(2)

    def search(self, name, source):
        items = self.read(SEARCH, {"query": name, "source": source}).get("items")
        if not isinstance(items, list):
            raise RepairBlocked("Invalid catalogue search result.")
        return items

    def day(self, diary_date):
        for _ in range(3):
            try:
                result = self.read_day_once(diary_date)
            except DayChanged:
                continue
            if result is not None:
                return result
        raise RepairBlocked("The day changed across three paginated attempts.")

    def read_day_once(self, diary_date):
        offset = 0
        summaries = None
        entries = {}
        supplements = {}
        while True:
            args = {"diary_date": diary_date, "offset": offset}
            if summaries is not None:
                args["expected_day_version"] = summaries["day_version"]
            page = deepcopy(self.read(DAY, args))
            if page.get("diary_date") != diary_date or not text(page.get("day_version")):
                raise RepairBlocked("The Site returned an invalid or differently scoped day.")
            items = page.pop("items", None)
            if "next_offset" not in page:
                raise RepairBlocked("The Site omitted the day pagination cursor.")
            next_offset = page.pop("next_offset")
            reconciliation = page.get("supplement_reconciliation")
            if not isinstance(reconciliation, dict):
                raise RepairBlocked("The deployed Site did not return supplement reconciliation.")
            intakes = reconciliation.pop("items", None)
            if not isinstance(items, list) or not isinstance(intakes, list):
                raise RepairBlocked("Invalid diary or supplement page.")
            if summaries is None:
                summaries = page
            elif summaries != page:
                return None
            for collection, rows, key in ((entries, items, "entry_id"), (supplements, intakes, "intake_id")):
                for row in rows:
                    if not isinstance(row, dict) or not text(row.get(key)) or row[key] in collection:
                        raise RepairBlocked("A day page returned a missing or duplicate row ID.")
                    collection[row[key]] = row
            if next_offset is None:
                total_count = summaries.get("totals", {}).get("count")
                counted = reconciliation.get("counted_intakes")
                excluded = reconciliation.get("excluded_intakes")
                if (
                    type(total_count) is not int or total_count != len(entries)
                    or type(counted) is not int or type(excluded) is not int or min(counted, excluded) < 0
                    or counted + excluded != len(supplements)
                ):
                    raise RepairBlocked("Diary or supplement pagination counts do not reconcile.")
                summaries["items"] = list(entries.values())
                summaries["supplement_reconciliation"]["items"] = list(supplements.values())
                return summaries
            if type(next_offset) is not int or not offset < next_offset <= 1_000_000:
                raise RepairBlocked("Invalid day page offset.")
            if next_offset != offset + len(items) + len(intakes):
                raise RepairBlocked("The Site skipped rows during pagination.")
            offset = next_offset


def verify_day(before, after, payloads):
    """Verify IDs, unmodified fields, supplement baseline and the precise additive totals."""
    for field in ("diary_date", "goal_ml", "water_ml", "unknown_water_entries", "meal_slots",
                  "supplement_reconciliation"):
        if field not in before or field not in after or before[field] != after[field]:
            raise VerificationError(f"Day readback changed an invariant ({field}).")
    original = {item["entry_id"]: item for item in before["items"]}
    expected = deepcopy(original)
    observed = {item["entry_id"]: item for item in after["items"]}
    if expected.keys() != observed.keys():
        raise VerificationError("The entry ID set changed.")
    totals = deepcopy(before["totals"])
    touched = {}
    for payload in payloads:
        record_id = payload["record_id"]
        for item in expected.values():
            if item.get("record_id") == record_id:
                item["revision"] = payload["expected_revision"] + 1
        for change in payload["changes"]:
            item = expected[change["entry_id"]]
            item["field_evidence"].update(change["field_evidence"])
            item["field_evidence_version"] = "1"
            for code, amount in change["nutrients"].items():
                scaled = amount * item["basis_factor"]
                item["basis_nutrients"][code] = amount
                item["nutrients"][code] = scaled
                evidence = change["field_evidence"][code]
                if evidence["state"] in {"trace", "estimated", "partial"}:
                    item["nutrient_flags"][code] = evidence["state"]
                else:
                    item["nutrient_flags"].pop(code, None)
                totals["totals"][code] = totals["totals"].get(code, 0) + scaled
                touched.setdefault(code, []).append((item, evidence))
                if code == "caffeine":
                    item["caffeine_mg"] = scaled
                    item["contains_caffeine"] = scaled > 0
                    item["unresolved_caffeine"] = evidence["state"] == "partial"
                    if scaled > 0 and item.get("water_method"):
                        item["possible_diuretic"] = True
    for entry_id, item in expected.items():
        actual = observed[entry_id]
        if actual.keys() != item.keys():
            raise VerificationError("An entry readback changed its field set.")
        for field in item:
            if field in {"basis_nutrients", "nutrients"}:
                same = numeric_map_matches(item[field], actual[field])
            else:
                same = item[field] == actual[field]
            if not same:
                raise VerificationError(f"An entry readback changed an unexpected field ({field}).")
    for code in touched:
        missing = sum(
            code not in item["nutrients"] or item["nutrient_flags"].get(code) == "partial"
            for item in expected.values()
        )
        estimated = any(item["nutrient_flags"].get(code) == "estimated" for item in expected.values())
        totals["missing"].pop(code, None)
        totals["flags"].pop(code, None)
        if missing:
            totals["missing"][code] = missing
            totals["flags"][code] = "partial"
        elif estimated:
            totals["flags"][code] = "estimated"
    actual_totals = after["totals"]
    if (
        not numeric_map_matches(totals.pop("totals"), actual_totals.get("totals"))
        or totals != {key: value for key, value in actual_totals.items() if key != "totals"}
    ):
        raise VerificationError("Day totals, flags or missing counts differ from the additive projection.")
    old_coverage, new_coverage = before.get("coverage", {}), after.get("coverage", {})
    if old_coverage.keys() != new_coverage.keys():
        raise VerificationError("The coverage nutrient set changed.")
    for code, previous in old_coverage.items():
        actual = new_coverage[code]
        if code not in touched:
            if actual != previous:
                raise VerificationError("Coverage changed for a nutrient outside the repair.")
            continue
        additions = touched[code]
        newly_applicable = sum(
            (not original[item["entry_id"]].get("unresolved_caffeine", True)
             if code == "caffeine" and "other_sourced_contribution" in previous
             else item.get("water_method") == "plain_water" and code != "water")
            for item, _ in additions
        )
        if (
            actual["contributors"] != previous["contributors"] + len(additions)
            or actual["applicable"] != previous["applicable"] + newly_applicable
            or actual["unresolved"] != previous["unresolved"] - len(additions) + newly_applicable
                + sum(ev["state"] == "partial" for _, ev in additions)
        ):
            raise VerificationError("Coverage contributor and unresolved counts do not match the filled fields.")
    if not payloads and before["day_version"] != after["day_version"]:
        raise VerificationError("The day version changed since planning.")


def numeric_map_matches(expected, observed):
    return (
        isinstance(expected, dict) and isinstance(observed, dict) and expected.keys() == observed.keys()
        and all(number(value, maximum=1e12) and number(observed[key], maximum=1e12)
                and same_number(value, observed[key]) for key, value in expected.items())
    )


def credential(value):
    token = private_path(value).read_text(encoding="utf-8").strip()
    if not token or any(char.isspace() for char in token):
        raise RepairBlocked("Invalid private Site credential file.")
    return token


class SiteTransport:
    def __init__(self, config):
        import httpx

        self.httpx = httpx
        origin = urlsplit(config["site_origin"])
        if (
            origin.scheme != "https" or not origin.hostname or origin.username or origin.password
            or origin.path not in ("", "/") or origin.query or origin.fragment
        ):
            raise RepairBlocked("Set a fixed HTTPS Site origin.")
        service, repair = credential(config["site_service_file"]), credential(config["site_repair_file"])
        self.headers = {
            "OAI-Sites-Authorization": f"Bearer {service}",
            "X-Cronicle-Owner": config["owner_id"],
            "X-Cronicle-Repair": repair,
        }
        self.url = config["site_origin"].rstrip("/") + "/worker/nutrition/repair"
        self.client = httpx.Client(trust_env=False, follow_redirects=False, timeout=20)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.client.close()

    def call(self, name, args):
        if name not in TOOLS | {"capabilities"}:
            raise RepairBlocked("Operation outside the selected repair scope.")
        try:
            response = self.client.post(self.url, headers=self.headers, json={"name": name, "arguments": args})
            response.raise_for_status()
            result = response.json()
        except (self.httpx.HTTPError, ValueError):
            raise RepairBlocked("The private Site call was unconfirmed. Retain the job and original UUIDs.") from None
        if not isinstance(result, dict) or result.get("isError") or not isinstance(result.get("structuredContent"), dict):
            raise RepairBlocked("The private Site declined the scoped repair operation.")
        return result["structuredContent"]


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise RepairBlocked("Private timestamps must include a time zone.")
    return parsed.astimezone(UTC)


def settings(path):
    config = private_json(path)
    required = {
        "owner_id", "timezone", "diary_date", "site_origin", "site_version",
        "site_service_file", "site_repair_file", "deployment_attestation", "backup_attestation",
    }
    if not required <= config.keys() <= required | {"evidence", "job"} or any(
        not isinstance(value, str) or not value for value in config.values()
    ):
        raise RepairBlocked("Missing or invalid protected configuration settings.")
    try:
        zone = ZoneInfo(config["timezone"])
        day = date.fromisoformat(config["diary_date"])
    except (ValueError, ZoneInfoNotFoundError):
        raise RepairBlocked("Set the approved local date and IANA time zone.") from None
    if day.isoformat() != config["diary_date"] or day > now().astimezone(zone).date():
        raise RepairBlocked("The approved date must be an already reached local date.")
    return config


def deployment(config, call):
    proof_path = private_path(config["deployment_attestation"])
    proof = private_json(proof_path)
    required = {key: config[key] for key in ("owner_id", "timezone", "diary_date", "site_origin", "site_version")}
    if (
        any(proof.get(key) != value for key, value in required.items())
        or proof.get("verified") != {
            "diary_migration": "0024_nutrition_health_refresh", "site_migration": "0002_repair_jobs",
            "private_health_ok": True, "compatible_worker": True, "scoped_owner_grant": True,
        }
        or proof.get("owner_private") is not True
        or not text(proof.get("owner_approval"), 500)
        or not text(proof.get("deployment_id"))
        or not text(proof.get("app_image_digest"))
        or not text(proof.get("release_commit"))
        or timestamp(proof.get("activated_at", "")) > now()
    ):
        raise RepairBlocked("The private deployment attestation has not bound this approved release and date.")
    discovered = call("capabilities", {})
    expected = {key: required[key] for key in ("owner_id", "timezone", "diary_date", "site_version")}
    if (any(discovered.get(key) != value for key, value in expected.items())
            or discovered.get("version") != "1"
            or not isinstance(discovered.get("tools"), list)
            or set(discovered["tools"]) != TOOLS):
        raise RepairBlocked("The live repair scope differs from the approved owner, date, zone, release or tools.")
    return read_digest(proof_path)


def backup(config):
    proof_path = private_path(config["backup_attestation"])
    proof = private_json(proof_path)
    if any(proof.get(key) != config[key] for key in ("owner_id", "diary_date", "site_version")):
        raise RepairBlocked("The backup attestation does not match this repair.")
    backup_path = private_path(proof["backup_path"])
    restored = timestamp(proof["restore_verified_at"])
    created = timestamp(proof["created_at"])
    if not created <= restored <= now():
        raise RepairBlocked("The backup needs a completed restore rehearsal.")
    restored_evidence = private_json(proof["restore_evidence"])
    digest = read_digest(backup_path)
    if (
        digest != proof.get("sha256") or digest != restored_evidence.get("sha256")
        or restored_evidence.get("disposable_restore_verified") is not True
        or restored_evidence.get("owner_id") != config["owner_id"]
        or restored_evidence.get("verified_at") != proof["restore_verified_at"]
        or not text(restored_evidence.get("operator"), 200)
        or not text(restored_evidence.get("verification_record"), 500)
    ):
        raise RepairBlocked("The real backup and private restore evidence have not been verified together.")
    try:
        listed = subprocess.run(
            ["pg_restore", "--list", str(backup_path)],
            capture_output=True, check=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        raise RepairBlocked("The protected backup is not a readable PostgreSQL archive.") from None
    archived = {
        fields[6] for line in listed.stdout.splitlines()
        if len(fields := line.split()) >= 7 and fields[3:5] == [b"TABLE", b"DATA"]
    }
    if not {b"diary_entries", b"supplement_intakes", b"cronicle_records", b"cronicle_requests"} <= archived:
        raise RepairBlocked("The backup archive is missing required diary and reconciliation tables.")
    return read_digest(proof_path)


def evidence(config):
    if "evidence" not in config:
        return [], None
    path = private_path(config["evidence"])
    document = private_json(path)
    if (
        document.keys() != {"owner_id", "diary_date", "selections"}
        or any(document[key] != config[key] for key in ("owner_id", "diary_date"))
        or not isinstance(document["selections"], list)
    ):
        raise RepairBlocked("The private source selections must match the approved owner and date.")
    return document["selections"], read_digest(path)


def runtime_identity(config, call):
    deployment_digest = deployment(config, call)
    selections, evidence_digest = evidence(config)
    identity = {key: config[key] for key in ("owner_id", "diary_date", "timezone", "site_origin", "site_version")}
    return {
        **identity, "deployment_sha256": deployment_digest, "evidence_sha256": evidence_digest,
    }, selections


def status(call, job, payload):
    request_id = payload["request_id"]
    receipt = call(STATUS, {"request_id": request_id})
    state = validate_receipt(receipt, ENRICH, request_id, payload)
    job.receipt(request_id, receipt)
    return state


def issue(call, job, payload):
    receipt = call(ENRICH, payload)
    request_id = payload["request_id"]
    state = validate_receipt(receipt, ENRICH, request_id, payload)
    if state == "unknown":
        raise RepairBlocked("The Site did not acknowledge the exact write request.")
    job.receipt(request_id, receipt, classify=False)


def wait_for_write(call, job, payload, state=None, *, timeout=100, pause=time.sleep):
    deadline = time.monotonic() + timeout
    while True:
        if state is None:
            state = status(call, job, payload)
        if state == VERIFIED:
            return
        if state not in WAITING or time.monotonic() >= deadline:
            raise RepairBlocked("An enrichment receipt needs private reconciliation before any further writes.")
        pause(2)
        state = None


def compare_remaining(remaining, proposal):
    expected = [
        {key: value for key, value in row["payload"].items() if key not in {"request_id", "diary_date"}}
        for row in remaining
    ]
    if expected != proposal.records:
        raise RepairBlocked("An independent replan differs from the approved pending payloads.")


def apply(job, identity, selections, call, attestation_digest, *, reader=None, pause=time.sleep):
    if job.get("identity") != identity:
        raise RepairBlocked("The approved scope, deployment or source evidence changed since planning.")
    reader = reader or DayReader(call)
    baseline = job.get("baseline")
    rows = job.writes()
    diary_date = baseline["diary_date"]
    if any(row["state"] in UNRESOLVED for row in rows):
        raise RepairBlocked("Resolve the recorded terminal receipt before any further writes.")
    completed = [row["payload"] for row in rows if row["state"] == VERIFIED]
    for row in rows:
        if row["state"] != "issued":
            continue
        payload = row["payload"]
        state = status(call, job, payload)
        if state == "unknown":
            if now() - timestamp(row["issued_at"]) >= timedelta(days=6):
                raise RepairBlocked("An old issued request is no longer discoverable. Reconcile it privately.")
            verify_day(baseline, reader.day(diary_date), completed)
            issue(call, job, payload)
            state = None
        wait_for_write(call, job, payload, state, pause=pause)
        completed.append(payload)

    remaining = [row for row in rows if row["state"] == "prepared"]
    current = reader.day(diary_date)
    verify_day(baseline, current, completed)
    compare_remaining(remaining, plan_repairs(current, reader.search, selections))

    for row in remaining:
        payload = row["payload"]
        job.mark_issued(payload["request_id"])
        issue(call, job, payload)
        wait_for_write(call, job, payload, pause=pause)
        completed.append(payload)

    final = reader.day(diary_date)
    verify_day(baseline, final, completed)
    rerun = plan_repairs(final, reader.search, selections)
    if rerun.records:
        raise VerificationError("A new read and evidence replan still produced proposed writes.")
    if not job.get("verification"):
        with job.db:
            job.store("verification", {
                "verified_at": now().isoformat(),
                "backup_attestation_sha256": attestation_digest,
                "day_version": final["day_version"],
                "records_verified": len(completed),
                "fields_verified": sum(len(change["nutrients"]) for x in completed for change in x["changes"]),
                "rerun_proposals": len(rerun.records),
                "rerun_findings": rerun.findings,
                "projected_totals": final["totals"],
                "coverage": final.get("coverage", {}),
                "unresolved_caffeine_sources": [
                    row for row in [*final["items"], *final["supplement_reconciliation"]["items"]]
                    if row.get("unresolved_caffeine")
                ],
                "hydration_delta_ml": final["water_ml"] - baseline["water_ml"],
                "supplement_baseline": final["supplement_reconciliation"],
            })


def report(job):
    rows = job.writes()
    receipts = job.receipts()
    findings = job.get("findings") or []
    verified = job.get("verification")
    baseline = job.get("baseline")
    entries = {item["entry_id"]: item for item in baseline["items"]} if baseline else {}
    deltas = {}
    for row in rows:
        for change in row["payload"]["changes"]:
            factor = entries[change["entry_id"]]["basis_factor"]
            for code, value in change["nutrients"].items():
                deltas[code] = deltas.get(code, 0) + value * factor
    verified_rows = [row for row in rows if row["state"] == VERIFIED]
    return {
        "plan_id": job.plan_id,
        "records": len(rows),
        "components_inspected": len(entries),
        "records_inspected": len({item.get("record_id") or key for key, item in entries.items()}),
        "expected_nutrient_deltas": deltas,
        "expected_hydration_delta_ml": 0 if baseline else None,
        "verified_receipts": len(verified_rows),
        "fields_planned": sum(len(change["nutrients"]) for row in rows for change in row["payload"]["changes"]),
        "finding_counts": {reason: sum(f["reason"] == reason for f in findings)
                           for reason in sorted({f["reason"] for f in findings})},
        "day_verified": bool(verified),
        "rerun_proposals": verified["rerun_proposals"] if verified else None,
    }, {
        "identity": job.get("identity"), "baseline": job.get("baseline"), "writes": rows,
        "receipts": receipts, "findings": findings, "verification": verified,
        "owner_mcp_rollback_drafts": [
            {"name": ROLLBACK, "arguments": {
                "request_id": row["rollback_request_id"], "record_id": row["payload"]["record_id"],
                "expected_revision": row["payload"]["expected_revision"] + 1,
                "target_request_id": row["request_id"],
            }} for row in reversed(verified_rows)
        ],
    }


def write_report(path, data):
    path = private_path(path, exists=False, export=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(canonical(data) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def state_path(config, config_file):
    identifier = hashlib.sha256(config["owner_id"].encode()).hexdigest()[:20]
    expected = private_path(config_file).parent / f"nutrition-repair-{config['diary_date']}-v1-{identifier}.sqlite"
    if "job" in config and Path(config["job"]) != expected:
        raise RepairBlocked("The job path must match the fixed owner, date and enrichment protocol.")
    return expected


def plan_job(job, config, identity, selections, reader):
    day = reader.day(config["diary_date"])
    return job.prepare(identity, day, plan_repairs(day, reader.search, selections))


def automatic_report(path, summary, detail, *, outcome):
    path = private_path(path, exists=False)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=".nutrition-repair-", delete=False
    ) as stream:
        pending = Path(stream.name)
        try:
            stream.write(canonical({**detail, "summary": summary, "outcome": outcome}) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(pending, path)
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            pending.unlink(missing_ok=True)


def automatic_run(job, config, *, transport=SiteTransport, read_backup=backup, reader_factory=DayReader):
    """Resume or finish the owner's single preapproved repair without another approval step."""
    outcome = "blocked"
    reason = None
    try:
        proof = private_json(config["deployment_attestation"])
        if proof.get("automatic_repair_approved") is not True:
            raise RepairBlocked("The deployment attestation must explicitly approve automatic repair.")
        if job.get("verification"):
            outcome = "already_verified"
            return
        backup_digest = read_backup(config)
        with transport(config) as site:
            identity, selections = runtime_identity(config, site.call)
            reader = reader_factory(site.call)
            if not job.plan_id:
                plan_job(job, config, identity, selections, reader)
            preview = job.path.with_suffix(".plan.json")
            if not preview.exists():
                automatic_report(preview, *report(job), outcome="dry_run")
            elif private_json(preview).get("summary", {}).get("plan_id") != job.plan_id:
                raise RepairBlocked("The published private dry run belongs to a different job.")
            apply(job, identity, selections, site.call, backup_digest, reader=reader)
        outcome = "verified"
    except RepairBlocked as error:
        reason = str(error)
        raise
    finally:
        summary, detail = report(job)
        automatic_report(job.path.with_suffix(".run.json"), summary, {**detail, "blocker": reason}, outcome=outcome)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan")
    commands.add_parser("run")
    commands.add_parser("apply").add_argument("--plan-id", required=True)
    commands.add_parser("report").add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        config = settings(args.config)
        with Job(state_path(config, args.config), create=args.command in {"plan", "run"}) as job:
            if args.command == "plan":
                if job.plan_id:
                    raise RepairBlocked("This job already has a plan. Review its private report.")
                with SiteTransport(config) as site:
                    identity, selections = runtime_identity(config, site.call)
                    plan_job(job, config, identity, selections, DayReader(site.call))
            elif args.command == "run":
                automatic_run(job, config)
            elif not job.plan_id:
                raise RepairBlocked("This protected job does not have a saved plan.")
            elif args.command == "apply":
                if args.plan_id != job.plan_id or not canonical_uuid(args.plan_id):
                    raise RepairBlocked("Pass the reviewed plan ID before any mutation.")
                backup_digest = backup(config)
                with SiteTransport(config) as site:
                    identity, selections = runtime_identity(config, site.call)
                    apply(job, identity, selections, site.call, backup_digest)
            summary, detail = report(job)
            if args.command == "report" and args.output:
                write_report(args.output, {**detail, "summary": summary})
        print(canonical(summary))
        return 0
    except RepairBlocked as error:
        print(f"Repair blocked. {error}", file=sys.stderr)
    except (KeyError, ValueError, TypeError, OSError, sqlite3.Error, sqlite3.Warning):
        print("Repair blocked. Check protected configuration, state and deployment inputs.",
              file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
