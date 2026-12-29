"""Cronicle coordination metadata. Taskwarrior and Timewarrior retain their own data."""
import argparse
from calendar import monthrange
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import sys
from uuid import UUID, uuid4

VERSION = "v1.20.0"
REPOSITORY = "https://github.com/mconstant/cronicle"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def moment(value):
    parsed = datetime.fromisoformat(value)
    require(parsed.utcoffset() is not None, "Use an ISO timestamp with a timezone.")
    return parsed


def normalized(value):
    return " ".join(value.split()).casefold()


def choice(value, options):
    require(value in options.split(), f"Expected one of: {options}.")
    return value


def fields(data, allowed):
    require(data.keys() <= set(allowed.split()), "Unexpected input fields.")


def get(db, kind, key):
    row = db.execute("SELECT data FROM records WHERE kind=? AND id=?", (kind, key)).fetchone()
    return json.loads(row[0]) if row else {}


def records(db, kind):
    return [json.loads(row[0]) for row in db.execute(
        "SELECT data FROM records WHERE kind=? ORDER BY id", (kind,)
    )]


def save(db, kind, key, row):
    db.execute("INSERT OR REPLACE INTO records VALUES (?, ?, ?)", (kind, key, json.dumps(row)))
    stored = get(db, kind, key)
    require(stored == row, f"SQLite read-back mismatch for {kind} {key}.")
    return stored


def task(*args):
    result = subprocess.run(["task", "rc.color=off", "rc.confirmation=no", *args],
                            text=True, capture_output=True, check=True)
    return result.stdout


def export_tasks(*filters):
    return json.loads(task(*filters, "export") or "[]")


def commitment(current, update, status):
    require(isinstance(update, dict), "Expected a commitment object.")
    fields(update, "state counterparty scope compensation estimated_minutes restrictions")
    row = {"state": "tentative"} | current | update
    choice(row["state"], "tentative accepted declined withdrawn fulfilled")
    require(row.get("state") != "fulfilled" or status == "completed", "Complete the task before fulfilling it.")
    for name in ("counterparty", "scope"):
        require(name not in row or (isinstance(row[name], str) and row[name].strip()), f"Supply a nonempty {name}.")
    if "compensation" in row:
        money = row["compensation"]
        require(isinstance(money, dict) and money.keys() == {"amount_minor", "currency"}
                and type(money["amount_minor"]) is int and money["amount_minor"] >= 0
                and isinstance(money["currency"], str) and re.fullmatch(r"[A-Z]{3}", money["currency"]),
                "Compensation needs nonnegative amount_minor and a three-letter currency.")
    if "estimated_minutes" in row:
        minutes = row["estimated_minutes"]
        require(isinstance(minutes, list) and len(minutes) == 2 and all(type(m) is int for m in minutes)
                and 0 < minutes[0] <= minutes[1], "Estimated minutes must be an ordered pair of positive integers.")
    if "restrictions" in row:
        require(isinstance(row["restrictions"], list) and all(
            isinstance(r, str) and r.strip() and "\n" not in r for r in row["restrictions"]),
            "Restrictions are nonempty single-line strings.")
    return row


def task_metadata(db, data):
    fields(data, "id owner ownership delegation condition condition_state commitment")
    key = str(UUID(data["id"]))
    found = export_tasks(key)
    require(found, "Task UUID not found.")
    row = get(db, "task", key)
    if "commitment" in data:
        data = data | {"commitment": commitment(row.get("commitment", {}), data["commitment"], found[0]["status"])}
    if "condition" in data and data["condition"] != row.get("condition"):
        require(data["condition"].strip(), "Supply the condition or mark it declined.")
        row["condition_state"] = "unresolved"
    row.update(data, id=key)
    choice(row.get("ownership", "unassigned"), "personal other shared unassigned")
    choice(row.get("delegation", "none"), "none pending accepted completed declined")
    if row.get("condition"):
        row.setdefault("condition_state", "unresolved")
        choice(row["condition_state"], "unresolved satisfied declined")
    else:
        require(not row.get("condition_state"), "A condition is required.")
    return save(db, "task", key, row)


def upsert_task(data):
    if "create_id" in data:
        fields(data, "create_id title project due wait priority depends")
        key = str(UUID(data["create_id"]))
        expected = {"uuid": key, "description": nonempty(data["title"], "a task title")}
        if "project" in data:
            expected["project"] = nonempty(data["project"], "a project")
        for name in ("due", "wait"):
            if name in data:
                expected[name] = tw_time(data[name])
        if "priority" in data:
            expected["priority"] = choice(data["priority"], "H M L")
        if "depends" in data:
            expected["depends"] = [str(UUID(dep)) for dep in data["depends"]]
        if not export_tasks(key):
            import_tasks([expected | {"status": "pending"}])
        rows = export_tasks(key)
        require(len(rows) == 1 and all(sorted(rows[0].get(k, [])) == sorted(v) if k == "depends"
                                       else rows[0].get(k) == v for k, v in expected.items()),
                f"Taskwarrior read-back differs for creation UUID {key}.")
        return rows[0]
    fields(data, "id title project due depends status priority wait")
    if "id" in data:
        key = str(UUID(data["id"]))
        existing = export_tasks(key)
        require(len(existing) == 1, "Task UUID not found.")
    else:
        title = data["title"].strip()
        require(title and not title.startswith("-") and ":" not in title and not title.startswith("+"),
                "Use a plain task title without Taskwarrior syntax.")
        matches = [row for row in export_tasks()
                   if normalized(row["description"]) == normalized(title)
                   and row.get("project", "") == data.get("project", "")]
        existing = [row for row in matches if row.get("status") in {"pending", "waiting"}]
        if not existing and data.get("status") == "completed":
            existing = [row for row in matches if row.get("status") == "completed"]
        require(len(existing) <= 1, "Several tasks match. Supply a UUID.")
        if not existing:
            marker = "cronicle_" + uuid4().hex
            task("add", f"+{marker}", title, *task_attributes(data))
            created = export_tasks(f"+{marker}")
            require(len(created) == 1, "Could not identify created task.")
            key = created[0]["uuid"]
            task(key, "modify", f"-{marker}")
            if data.get("status") == "completed":
                task(key, "done")
            return export_tasks(key)[0]
        key = existing[0]["uuid"]
    attrs = task_attributes(data)
    if data.get("title") and data["title"] != existing[0]["description"] and "id" in data:
        attrs.append("description:" + data["title"])
    if attrs:
        task(key, "modify", *attrs)
    if data.get("status") == "completed":
        current = export_tasks(key)[0]
        if current["status"] != "completed":
            task(key, "done")
    return export_tasks(key)[0]


def task_attributes(data):
    if "status" in data:
        choice(data["status"], "pending completed")
    if "priority" in data:
        require(data["priority"] in ("", "H", "M", "L"), "Expected priority H, M, L, or empty.")
    attrs = [f"{key}:{data[key]}" for key in ("project", "due", "priority", "wait") if key in data]
    if "depends" in data:
        attrs.append("depends:" + ",".join(str(UUID(value)) for value in data["depends"]))
    return attrs


def observe(db, data):
    fields(data, "title category description source context version suggested_improvement priority verification acceptance")
    key_parts = [normalized(data[k]) for k in ("category", "source", "title")]
    require(all(key_parts), "Category, source, and title are required.")
    choice(key_parts[1], "user assistant")
    key = json.dumps(key_parts)
    row = get(db, "observation", key)
    now = timestamp()
    if not row:
        row = dict(id=str(uuid4()), created=now, frequency=0, status="open", priority="medium", version=VERSION, verification="unverified")
    row.update(data, last_observed=now, frequency=row["frequency"] + 1)
    choice(row["priority"], "low medium high")
    choice(row["verification"], "unverified verified")
    return save(db, "observation", key, row)


def edit_observation(db, data):
    fields(data, "id title description context suggested_improvement priority status resolved_version verification acceptance")
    for key, raw in db.execute("SELECT id, data FROM records WHERE kind='observation'"):
        row = json.loads(raw)
        if row["id"] == data["id"]:
            row.update(data)
            choice(row["status"], "open dismissed resolved")
            choice(row["verification"], "unverified verified")
            choice(row["priority"], "low medium high")
            if row["status"] == "resolved":
                require(re.fullmatch(r"v\d+\.\d+\.\d+", row.get("resolved_version", "")), "Provide a release version.")
            else:
                row.pop("resolved_version", None)
            return save(db, "observation", key, row)
    raise ValueError("Unknown observation.")


def activity(db, data):
    fields(data, "id title kind state start end owner task start_source end_source")
    key = data.get("id") or str(uuid4())
    existing = get(db, "activity", key)
    row = dict(id=key, start=None, end=None, state="active") | existing | (data | {"id": key})
    choice(row["kind"], "waiting elapsed delegated personal-unknown")
    require(row["title"].strip(), "Activity title is required.")
    choice(row["state"], "active ended")
    start, end = (moment(row[k]) if row[k] else None for k in ("start", "end"))
    require(not (end and row["state"] != "ended"), "An end time requires ended state.")
    require(not (start and end and end < start), "End precedes start.")
    require(not (row["kind"] == "personal-unknown" and start and end),
            "Use Timewarrior for known personal intervals.")
    for boundary in ("start", "end"):
        source = boundary + "_source"
        if boundary in data and data[boundary] != existing.get(boundary) and source not in data:
            row.pop(source, None)
        if row[boundary] is None:
            require(data.get(source, "unknown") == "unknown", "A timestamp source requires a timestamp.")
            row[source] = "unknown"
        else:
            row[source] = choice(row.get(source, "unclassified"), "reported estimated unclassified")
    row["duration_seconds"] = (end - start).total_seconds() if start and end else None
    return save(db, "activity", key, row)


def check_provider_readback(row, lookup):
    require(isinstance(lookup, dict), "Expected a reminder provider lookup.")
    require(lookup.get("id") == row["receipt"] and lookup.get("status") == row["status"]
            and lookup.get("message") == row["message"] and moment(lookup["at"]) == moment(row["at"]),
            "Provider read-back differs from the reminder ID, status, time or message.")


def reminder(db, data):
    fields(data, "id task at message receipt status provider provider_readback")
    if "id" in data and "task" not in data:
        key = data["id"]
        previous = get(db, "reminder", key)
        require(previous, "Unknown reminder.")
        fields(data, "id status provider_readback")
        choice(data["status"], "cancelled delivered")
        require(data["status"] != "delivered" or previous.get("receipt"), "No provider receipt.")
        row = previous | data
        if "provider_readback" in data:
            nonempty(row.get("provider"), "the provider name")
            check_provider_readback(row, data["provider_readback"])
        elif previous["status"] != row["status"]:
            row.pop("provider_readback", None)
        return save(db, "reminder", key, row)
    at = moment(data["at"]).astimezone(timezone.utc).isoformat()
    identity = [nonempty(data["task"], "a reminder task"), at, normalized(nonempty(data["message"], "a reminder message"))]
    key = nonempty(data.get("id", json.dumps(identity)), "a reminder ID")
    previous = get(db, "reminder", key)
    if previous:
        require(identity == [previous["task"], moment(previous["at"]).astimezone(timezone.utc).isoformat(),
                             normalized(previous["message"])], "Reminder ID belongs to a different request.")
    if data.get("status") == "pending":
        fields(data, "id task at message status")
        return previous or save(db, "reminder", key, data | {"id": key})
    nonempty(data.get("receipt"), "a host scheduling receipt")
    require(data.get("status", "scheduled") == "scheduled", "Expected pending or scheduled.")
    if previous.get("status") == "scheduled":
        require(previous["receipt"] == data["receipt"], "A different host receipt already exists for this reminder.")
        if "provider" in previous and "provider" in data:
            require(previous["provider"] == data["provider"], "A different provider owns this reminder.")
        data = previous | data
    row = data | {"id": key, "status": "scheduled"}
    if "provider" in data or "provider_readback" in data:
        nonempty(row.get("provider"), "a provider name")
        check_provider_readback(row, row.get("provider_readback"))
    if previous.get("status") in {"cancelled", "delivered"} and previous.get("receipt") == row["receipt"]:
        return previous
    return save(db, "reminder", key, row)


def check_measurement(data):
    fields(data, "id object dimension source precision value unit revision")
    for name in ("id", "object", "dimension", "source"):
        nonempty(data[name], name)
    require(type(data["revision"]) is int and data["revision"] > 0, "Expected a positive measurement revision.")
    precision = choice(data["precision"], "approximate exact unavailable never_measured")
    if precision in {"exact", "approximate"}:
        stock_quantity(data["value"])
        nonempty(data["unit"], "a measurement unit")
    else:
        require("value" not in data and "unit" not in data, "Leave an unknown dimension blank.")


def measurement(db, data):
    check_measurement(data)
    previous = get(db, "measurement", data["id"])
    if previous == data:
        return previous
    require(not previous or all(data[k] == previous[k] for k in ("object", "dimension")),
            "Measurement ID belongs to another object or dimension.")
    require(data["revision"] == previous.get("revision", 0) + 1,
            "Conflicting measurement revision. Read the current record before correcting it.")
    return save(db, "measurement", data["id"], data)


FEATURE_FLAGS = {"independent_work": "CRONICLE_FEATURE_INDEPENDENT_WORK"}


def check_capture_record(kind, row):
    nonempty(row["id"], "a stable record ID")
    if kind == "packing":
        fields(row, "id title total packed state")
        nonempty(row["title"], "the item title")
        packed = row.get("packed")
        require(type(row["total"]) is int and row["total"] >= 0 and
                (packed is None or type(packed) is int and 0 <= packed <= row["total"]),
                "Packed count must be unknown or within the total.")
        state = choice(row["state"], "planned in_progress completed corrected conditional deferred cancelled unknown")
        require(state != "completed" or packed == row["total"], "Packing remains incomplete.")
    else:
        fields(row, "id subject decision")
        nonempty(row["subject"], "the decision subject")
        nonempty(row["decision"], "the decision")


def capture_record(db, kind, data):
    row = get(db, kind, data["id"]) | data
    if kind == "packing":
        row.setdefault("packed", None)
    check_capture_record(kind, row)
    return save(db, kind, row["id"], row)


def feature_setting(name):
    setting = os.environ.get(FEATURE_FLAGS[name], "off").casefold()
    return setting if setting in {"on", "off"} else "invalid"


def feature_enabled(name):
    return feature_setting(name) == "on"


def work(db, data):
    require(feature_enabled("independent_work"),
            "Independent work writes are disabled. Set CRONICLE_FEATURE_INDEPENDENT_WORK=on to enable them.")
    key = data["id"]
    require(isinstance(key, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", key),
            "Supply a stable work ID.")
    row = get(db, "work", key)
    if "title" in data:
        fields(data, "id title total expected_minutes currency milestones")
        fields_set = set("id title total expected_minutes currency milestones".split())
        require(data.keys() == fields_set, "Provide the full administrative work definition.")
        title, total, minutes, currency, milestones = (data[field] for field in
            ("title", "total", "expected_minutes", "currency", "milestones"))
        require(isinstance(title, str) and 0 < len(title.strip()) <= 120 and "\n" not in title,
                "Provide a single-line administrative title of at most 120 characters.")
        require(type(total) is int and total > 0, "Total must be a positive item count.")
        require(isinstance(minutes, list) and len(minutes) == 2
                and all(type(value) is int for value in minutes) and 0 < minutes[0] <= minutes[1],
                "Expected minutes must be an ordered pair of positive integers.")
        require(isinstance(currency, str) and re.fullmatch(r"[A-Z]{3}", currency),
                "Supply a three-letter currency code.")
        require(isinstance(milestones, list), "Expected a milestone array.")
        previous = 0
        for milestone in milestones:
            require(isinstance(milestone, dict) and milestone.keys() == {"target", "amount_minor"},
                    "Milestones contain target and amount_minor only.")
            target, amount = milestone["target"], milestone["amount_minor"]
            require(type(target) is int and previous < target <= total and type(amount) is int and amount >= 0,
                    "Milestone targets must increase and amounts must be nonnegative minor units.")
            previous = target
        if row:
            require(all(row[field] == data[field] for field in fields_set),
                    "This work ID already has a different definition.")
            return row
        row = data | {"completed": 0}
    else:
        fields(data, "id completed correction")
        require(row, "Unknown work ID.")
        count = data["completed"]
        correction = data.get("correction", False)
        require(type(count) is int and 0 <= count <= row["total"], "Completed count is outside the work total.")
        require(type(correction) is bool, "Correction must be true or false.")
        require(count >= row["completed"] or correction, "A decrease requires an explicit correction.")
        if count == row["completed"]:
            return row
        row["completed"] = count
    row["remaining"] = row["total"] - row["completed"]
    row["reached_amount_minor"] = sum(m["amount_minor"] for m in row["milestones"]
                                      if m["target"] <= row["completed"])
    return save(db, "work", key, row)


def executable_status(path):
    components = {}
    for name, executable in (("taskwarrior", "task"), ("timewarrior", "timew")):
        try:
            result = subprocess.run([executable, "--version"], text=True, capture_output=True,
                                    timeout=5, check=True)
            components[name] = {"available": True, "version": result.stdout.strip().splitlines()[0]
                                if result.stdout.strip() else None}
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            components[name] = {"available": False, "version": None}
    task_location = os.environ.get("TASKDATA")
    if components["taskwarrior"]["available"] and task_location is None:
        try:
            task_location = subprocess.check_output(["task", "_get", "rc.data.location"],
                                                    text=True, stderr=subprocess.DEVNULL, timeout=5).strip() or None
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            pass
    return {
        "schema_version": 1, "version": VERSION, "execution_tier": "executable",
        "components": {"cronicle": {"available": True, "version": VERSION}, **components},
        "state": {
            "coordination": {"backend": "sqlite", "location": str(path.resolve())},
            "tasks": {"backend": "taskwarrior", "location": task_location,
                      "configuration": os.environ.get("TASKRC", str(Path.home() / ".taskrc"))},
            "time": {"backend": "timewarrior", "location": os.environ.get("TIMEWARRIORDB")},
            "session_end": "Data remains on disk. Ending a chat does not stop an active timer.",
        },
        "feature_flags": {name: {"enabled": feature_enabled(name), "setting": env,
                                 "value": feature_setting(name)} for name, env in FEATURE_FLAGS.items()},
        "capture": {"supported": True, "default_policy": "AUTO", "authorization": "bounded_session_grant",
                    "recovery_command": "capture status", "unresolved_command": "capture issues"},
        "host_capabilities": dict.fromkeys(("speech", "notifications", "live_turns", "barge_in"), "not_probed"),
        "timestamp_policy": {"engine_clock": "system clock", "native_history": "unclassified",
                             "explicit_input": ["reported", "estimated", "unknown", "unclassified"]},
        "provenance": {"status": "executable", "task_and_time_probe": "version_command",
                       "skill": "not_probed", "inference": "outside_engine"},
    }


def time_intervals():
    return json.loads(subprocess.check_output(["timew", "export", ":all"], text=True))


def open_commitments(db, start, end):
    rows = []
    for row in export_tasks():
        meta = get(db, "task", row["uuid"])
        if row["status"] not in {"pending", "waiting"} or \
                meta.get("commitment", {}).get("state") not in {"tentative", "accepted"}:
            continue
        due = datetime.strptime(row["due"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc) if row.get("due") else None
        timing = ("unscheduled" if due is None else "overdue" if due < start
                  else "due_today" if due < end else "upcoming")
        rows.append(row | {"coordination": meta, "timing": timing})
    return sorted(rows, key=lambda row: (row.get("due") is None, row.get("due", ""), row["uuid"]))


def daily_report(db, day):
    now = datetime.now(timezone.utc)
    selected = date.fromisoformat(day) if day is not None else now.date()
    start = datetime.combine(selected, datetime.min.time(), tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    intervals = []
    closed = []
    for raw in time_intervals():
        beginning = moment(raw["start"])
        finish = moment(raw["end"]) if raw.get("end") else None
        if beginning >= end or (finish is not None and finish <= start):
            continue
        if finish is not None and beginning < finish:
            closed.append((max(beginning, start), min(finish, end)))
        intervals.append({"start": beginning.isoformat(), "end": finish.isoformat() if finish else None,
                          "start_source": "unclassified", "end_source": "unclassified" if finish else "unknown",
                          "source": "timewarrior", "tags": raw.get("tags", [])})

    seconds = 0
    covered_until = start
    for beginning, finish in sorted(closed):
        seconds += max(0, (finish - max(covered_until, beginning)).total_seconds())
        covered_until = max(finish, covered_until)

    rows = [row | {"coordination": get(db, "task", row["uuid"])} for row in export_tasks()]
    active = export_tasks("+ACTIVE")
    active_ids = {row["uuid"] for row in active}
    ready = {row["uuid"] for row in export_tasks("+READY")} - active_ids
    blocked = {row["uuid"] for row in export_tasks("+BLOCKED")}
    tasks = {kind: [] for kind in ("ready", "blocked", "deferred", "completed")}
    for row in rows:
        meta = row["coordination"]
        if row["status"] == "completed":
            completed_at = row.get("end")
            if completed_at and start <= moment(completed_at) < end:
                tasks["completed"].append(row)
        elif row["status"] in {"pending", "waiting"}:
            if (meta.get("condition_state") in {"unresolved", "declined"} or row["status"] == "waiting"
                    or (row.get("wait") and moment(row["wait"]) > now)):
                tasks["deferred"].append(row)
            elif row["uuid"] in blocked:
                tasks["blocked"].append(row)
            elif meta.get("commitment", {}).get("state") in {"withdrawn", "declined"}:
                tasks["deferred"].append(row)
            elif (row["uuid"] in ready and meta.get("ownership") != "other"
                  and meta.get("delegation") not in {"pending", "accepted", "completed"}):
                tasks["ready"].append(row)
    priority_order = {"H": 0, "M": 1, "L": 2}
    tasks["ready"].sort(key=lambda row: (priority_order.get(row.get("priority"), 3),
                                         row.get("due", "~"), row["uuid"]))
    passive = []
    for row in records(db, "activity"):
        beginning = moment(row["start"]) if row.get("start") else None
        finish = moment(row["end"]) if row.get("end") else None
        if (beginning is None or beginning < end) and (finish is None or finish > start):
            passive.append({"start_source": "unclassified" if beginning else "unknown",
                            "end_source": "unclassified" if finish else "unknown"} | row)
    return {
        "schema_version": 1, "version": VERSION, "execution_tier": "executable",
        "window": {"start": start.isoformat(), "end_exclusive": end.isoformat(), "timezone": "UTC"},
        "current_activity": {"tasks": active,
                             "open_intervals": [item for item in intervals if item["end"] is None]},
        "commitments": open_commitments(db, start, end),
        "tasks": tasks, "passive_activities": passive, "independent_work": records(db, "work"),
        "personal_time": {"closed_seconds": int(seconds), "intervals": intervals,
                          "calculation": "union_of_closed_timewarrior_intervals_clipped_to_window"},
        "untracked_intervals": None,
        "provenance": {"tasks": "taskwarrior", "personal_time": "timewarrior",
                       "activities_and_progress": "sqlite", "calculations": "cronicle_executable",
                       "task_readiness": "current_snapshot",
                       "untracked_intervals": "unknown_without_an_explicit_coverage_window"},
    }


def render_daily(report):
    print(f"Cronicle {report['window']['start'][:10]} UTC · executable")
    titles = lambda rows: ", ".join(" ".join(row["description"].split()) for row in rows) or "none"
    commitments = []
    for row in report["commitments"]:
        c = row["coordination"]["commitment"]
        commitments.append(" · ".join([" ".join(row["description"].split()), c.get("counterparty", "counterparty unknown"),
                                       row.get("due", "no date")[:8], row["timing"], c["state"],
                                       "; ".join(c.get("restrictions", [])) or "no restrictions"]))
    print("Commitments:", " | ".join(commitments) or "none")
    print("Current:", titles(report["current_activity"]["tasks"]))
    for kind, rows in report["tasks"].items():
        print(f"{kind.capitalize()}:", titles(rows))
    seconds = report["personal_time"]["closed_seconds"]
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    print(f"Closed recorded time: {hours:d}:{minutes:02d}:{seconds:02d}")
    print(f"Open intervals: {len(report['current_activity']['open_intervals'])}")
    print(f"Separate activity records: {len(report['passive_activities'])}")
    for row in report["independent_work"]:
        print(f"{row['title']}: {row['completed']}/{row['total']} complete")
    print("Timewarrior boundary origin: unclassified. Untracked time: unknown.")


def nonempty(value, label):
    require(isinstance(value, str) and value.strip(), f"Provide {label}.")
    return value.strip()


READINESS_LEVELS = "blocking essential improvement optional stewardship"
READINESS_STATES = "pending satisfied waived"


def valid_readiness(plan, key):
    if not isinstance(plan, dict) or plan.get("id") != key or "begun_at" not in plan:
        return False
    conditions = plan.get("conditions")
    if not isinstance(conditions, list):
        return False
    seen = set()
    for row in conditions:
        if (not isinstance(row, dict) or row.get("level") not in READINESS_LEVELS.split()
                or row.get("state") not in READINESS_STATES.split()):
            return False
        identity = row.get("id")
        if not isinstance(identity, str) or not identity.strip() or identity in seen:
            return False
        seen.add(identity)
        if row["state"] == "waived":
            evidence = row.get("evidence")
            if row["level"] == "blocking" or not isinstance(evidence, str) or not evidence.strip():
                return False
    return True


def readiness_status(plan):
    remaining = [row["id"] for row in plan["conditions"]
                 if row["level"] in {"blocking", "essential"} and row["state"] == "pending"]
    phase = "participating" if plan["begun_at"] else "preparing" if remaining else "ready"
    return plan | {"phase": phase, "remaining_required": remaining}


def readiness(db, data):
    action = choice(data["action"], "plan assess begin")
    key = nonempty(data["id"], "a plan ID")
    plan = get(db, "readiness", key)
    if action == "plan":
        fields(data, "action id intention conditions")
        intention = nonempty(data["intention"], "an intention")
        require(isinstance(data["conditions"], list), "Provide a list of readiness conditions.")
        conditions = []
        seen = set()
        for item in data["conditions"]:
            require(isinstance(item, dict), "Each readiness condition must be an object.")
            fields(item, "id title level")
            condition_id = nonempty(item["id"], "a condition ID")
            require(condition_id not in seen, "Condition IDs must be unique in the plan.")
            seen.add(condition_id)
            conditions.append({"id": condition_id, "title": nonempty(item["title"], "a condition title"),
                               "level": choice(item["level"], READINESS_LEVELS)})
        if plan:
            original = [{field: item[field] for field in ("id", "title", "level")}
                        for item in plan["conditions"]]
            require(intention == plan["intention"] and conditions == original,
                    "This plan ID already identifies a different plan.")
            return readiness_status(plan)
        plan = {"id": key, "intention": intention, "begun_at": None,
                "conditions": [item | {"state": "pending"} for item in conditions]}
    elif action == "assess":
        fields(data, "action id condition state evidence")
        require(plan, "Unknown readiness plan.")
        condition_id = nonempty(data["condition"], "a condition ID")
        item = next((row for row in plan["conditions"] if row["id"] == condition_id), None)
        require(item is not None, "Unknown readiness condition.")
        state = choice(data["state"], READINESS_STATES)
        evidence = nonempty(data["evidence"], "reassessment evidence") if "evidence" in data else None
        if state == "waived":
            require(evidence, "Provide evidence explaining the waiver.")
            require(item["level"] != "blocking", "A blocking prerequisite must be satisfied.")
        if item["state"] == state and item.get("evidence") == evidence:
            return readiness_status(plan)
        require(not plan["begun_at"], "The activity has already begun.")
        item.update(state=state, evidence=evidence, assessed_at=timestamp())
    else:
        fields(data, "action id")
        require(plan, "Unknown readiness plan.")
        if plan["begun_at"]:
            return readiness_status(plan)
        require(not readiness_status(plan)["remaining_required"], "Readiness conditions remain outstanding.")
        plan["begun_at"] = timestamp()
    return readiness_status(save(db, "readiness", key, plan))


def routine_definition(data):
    fields(data, "id title cadence starts_on interval_days interval_months")
    cadence = choice(data["cadence"], "opportunistic recurring event-driven")
    row = {"id": nonempty(data["id"], "a routine ID"),
           "title": nonempty(data["title"], "a routine title"), "cadence": cadence}
    intervals = [name for name in ("interval_days", "interval_months") if name in data]
    require(len(intervals) <= 1, "Supply one interval in days or calendar months.")
    if intervals:
        name = intervals[0]
        require(cadence != "opportunistic", "An opportunistic routine has no schedule.")
        limit = 36600 if name == "interval_days" else 1200
        require(type(data[name]) is int and 1 <= data[name] <= limit, "Invalid routine interval.")
        starts = date.fromisoformat(data["starts_on"])
        row.update({name: data[name], "starts_on": starts.isoformat()})
        routine_review(row, starts)
    else:
        require(cadence != "recurring" and "starts_on" not in data,
                "A scheduled routine needs an interval and a start date.")
    return row


def routine_review(row, completed):
    if "interval_days" in row:
        try:
            return completed + timedelta(days=row["interval_days"])
        except OverflowError as exc:
            raise ValueError("Routine interval extends beyond supported dates.") from exc
    year, month = divmod(completed.year * 12 + completed.month - 1 + row["interval_months"], 12)
    require(year <= date.max.year, "Routine interval extends beyond supported dates.")
    return date(year, month + 1, min(completed.day, monthrange(year, month + 1)[1]))


def routine_event(data):
    fields(data, "id event_id kind occurred_at")
    return {"id": nonempty(data["id"], "a routine ID"),
            "event_id": nonempty(data["event_id"], "an event ID"),
            "kind": choice(data["kind"], "triggered completed"),
            "occurred_at": moment(data["occurred_at"]).astimezone(timezone.utc).isoformat()}


def check_routine_event(row, definition):
    require(definition, "Unknown routine.")
    require(row["kind"] != "triggered" or definition["cadence"] == "event-driven",
            "Only event-driven routines accept change triggers.")
    if row["kind"] == "completed" and "starts_on" in definition:
        routine_review(definition, moment(row["occurred_at"]).date())


def recorded_content(row):
    return {name: value for name, value in row.items() if name != "recorded_at"}


def matching_record(kind, existing, incoming):
    if kind in {"routine-event", "environment"}:
        return recorded_content(existing) == recorded_content(incoming)
    return existing == incoming


def save_once(db, kind, key, row, *, recorded=False):
    existing = get(db, kind, key)
    if existing:
        require(matching_record(kind, existing, row), f"This {kind} ID has different data.")
        return existing
    return save(db, kind, key, row | ({"recorded_at": timestamp()} if recorded else {}))


def routine(db, data):
    action = choice(data["action"], "define record")
    data = {name: value for name, value in data.items() if name != "action"}
    if action == "define":
        row = routine_definition(data)
        return save_once(db, "routine", row["id"], row)
    row = routine_event(data)
    check_routine_event(row, get(db, "routine", row["id"]))
    return save_once(db, "routine-event", json.dumps([row["id"], row["event_id"]]), row, recorded=True)


GEM_KINDS = {"gem", "gem-facet", "gem-opportunity", "gem-experience"}
GEM_ENERGY = ["low", "steady", "high"]


def gem_ids(values, label):
    require(isinstance(values, list), f"Provide {label} as a list.")
    return sorted({nonempty(value, label) for value in values})


def gem_minutes(value, minimum):
    require(type(value) is int and value >= minimum, f"Use whole minutes of at least {minimum}.")
    return value


def gem_boolean(value):
    require(type(value) is bool, "Use true or false.")
    return value


def gem_reflection(data):
    require(isinstance(data, dict), "Provide a reflection object.")
    fields(data, "reflection next_time recorded_at")
    row = {"reflection": nonempty(data.get("reflection"), "a reflection")}
    if "next_time" in data:
        row["next_time"] = nonempty(data["next_time"], "an idea for next time")
    if "recorded_at" in data:
        row["recorded_at"] = moment(data["recorded_at"]).astimezone(timezone.utc).isoformat()
    return row


def gem_record(kind, data):
    row = {"id": nonempty(data.get("id"), "an ID")}
    if kind == "gem":
        fields(data, "id title links")
        links = data.get("links", {})
        require(isinstance(links, dict), "Provide a links object.")
        fields(links, "north_star aim campaign mission")
        row["links"] = {key: nonempty(value, key) for key, value in links.items()}
    elif kind == "gem-facet":
        fields(data, "id gem title")
        row["gem"] = nonempty(data.get("gem"), "a Gem ID")
    elif kind == "gem-opportunity":
        fields(data, "id title practice facets minutes energy resources advanced readiness")
        row.update(practice=nonempty(data.get("practice"), "a practice"),
                   facets=gem_ids(data.get("facets"), "Facet IDs"),
                   minutes=gem_minutes(data.get("minutes"), 1),
                   energy=choice(data.get("energy"), " ".join(GEM_ENERGY)),
                   resources=gem_ids(data.get("resources", []), "resources"),
                   advanced=gem_boolean(data.get("advanced", False)))
        if "readiness" in data:
            row["readiness"] = nonempty(data["readiness"], "a readiness plan ID")
        require(not row["advanced"] or "readiness" in row, "Advanced opportunities need a readiness plan.")
    else:
        fields(data, "id facets title evidence opportunity history occurred_at source reflection")
        row.update(facets=gem_ids(data.get("facets"), "Facet IDs"),
                   evidence=nonempty(data.get("evidence"), "reported evidence"),
                   source=choice(data.get("source", "reported"), "reported"))
        if "opportunity" in data:
            row["opportunity"] = nonempty(data["opportunity"], "an opportunity ID")
        if "history" in data:
            history = data["history"]
            require(isinstance(history, dict), "Provide a history link object.")
            fields(history, "kind id")
            row["history"] = {"kind": choice(history.get("kind"), "activity routine-event time-entry"),
                              "id": nonempty(history.get("id"), "a history record ID")}
        if "occurred_at" in data:
            row["occurred_at"] = moment(data["occurred_at"]).astimezone(timezone.utc).isoformat()
        if "reflection" in data:
            row["reflection"] = gem_reflection(data["reflection"])
            require("recorded_at" in row["reflection"], "A stored reflection needs its recorded time.")
    if kind in {"gem-opportunity", "gem-experience"}:
        require(row["facets"], "Provide at least one Facet ID.")
    if kind != "gem-experience" or "title" in data:
        row["title"] = nonempty(data.get("title"), "a title")
    return row


def gem_relationships(lookup, kind, row):
    if kind == "gem-facet":
        require(lookup("gem", row["gem"]), f"Unknown Gem {row['gem']}.")
    for key in row.get("facets", []):
        require(lookup("gem-facet", key), f"Unknown Facet {key}.")
    if "readiness" in row:
        require(lookup("readiness", row["readiness"]), "Unknown readiness plan.")
    if "opportunity" in row:
        opportunity = lookup("gem-opportunity", row["opportunity"])
        require(opportunity, "Unknown opportunity.")
        require(set(row["facets"]).intersection(opportunity["facets"]),
                "Link at least one Facet shared with the opportunity.")
    if "history" in row:
        link = row["history"]
        history = lookup(link["kind"], link["id"])
        require(history, "Unknown history record.")
        if link["kind"] == "activity":
            require(history.get("state") == "ended", "Link an ended activity.")
        if link["kind"] == "routine-event":
            require(history.get("kind") == "completed", "Link a completed routine event.")


def gem_history_links(experiences):
    linked = {}
    for row in experiences:
        if "history" in row:
            history = row["history"]
            key = history["kind"], history["id"]
            require(linked.setdefault(key, row["id"]) == row["id"],
                    "This history record is already linked to an experience.")


def gem_suggestions(db, data):
    fields(data, "minutes energy resources obligations facets decline include_advanced")
    minutes = gem_minutes(data["minutes"], 0) if "minutes" in data else None
    energy = choice(data["energy"], " ".join(GEM_ENERGY)) if "energy" in data else None
    resources = set(gem_ids(data.get("resources", []), "available resources"))
    facets = set(gem_ids(data.get("facets", []), "Facet IDs"))
    for key in facets:
        require(get(db, "gem-facet", key), f"Unknown Facet {key}.")
    declined = set(gem_ids(data.get("decline", []), "declined opportunity IDs"))
    advanced = gem_boolean(data.get("include_advanced", False))
    obligations = data.get("obligations", [])
    require(isinstance(obligations, list), "Provide obligations as a list.")
    remaining = minutes
    for obligation in obligations:
        require(isinstance(obligation, dict), "Provide each obligation as an object.")
        fields(obligation, "title minutes")
        nonempty(obligation.get("title"), "an obligation title")
        reserved = gem_minutes(obligation["minutes"], 0) if "minutes" in obligation else None
        remaining = max(0, remaining - reserved) if remaining is not None and reserved is not None else None
    result = {"available_minutes": remaining, "opportunities": [], "fallback": "Skip practice for now."}
    if remaining is None or energy is None:
        return result

    lessons = {}
    for experience in records(db, "gem-experience"):
        lesson = experience.get("reflection", {})
        opportunity = experience.get("opportunity")
        if opportunity and "next_time" in lesson:
            candidate = (moment(lesson["recorded_at"]), experience["id"], lesson["next_time"])
            if opportunity not in lessons or candidate[:2] > lessons[opportunity][:2]:
                lessons[opportunity] = candidate

    for option in records(db, "gem-opportunity"):
        key = option["id"]
        if (key in declined or (facets and not facets.intersection(option["facets"]))
                or (option["advanced"] and not advanced)
                or option["minutes"] > remaining or GEM_ENERGY.index(option["energy"]) > GEM_ENERGY.index(energy)
                or not resources.issuperset(option["resources"])):
            continue
        if "readiness" in option:
            readiness_plan = get(db, "readiness", option["readiness"])
            if (not valid_readiness(readiness_plan, option["readiness"])
                    or readiness_status(readiness_plan)["remaining_required"]):
                continue
        if key in lessons:
            _, experience, next_time = lessons[key]
            option["lesson"] = {"experience": experience, "next_time": next_time}
        result["opportunities"].append(option)
    return result


def gem_command(db, action, data):
    if action == "suggest":
        return gem_suggestions(db, data)
    if action == "link":
        fields(data, "id facets")
        key = nonempty(data.get("id"), "an experience ID")
        row = get(db, "gem-experience", key)
        require(row, "Unknown experience.")
        facets = gem_ids(data.get("facets"), "Facet IDs")
        require(facets, "Provide at least one Facet ID.")
        for facet in facets:
            require(get(db, "gem-facet", facet), f"Unknown Facet {facet}.")
        merged = sorted(set(row["facets"]).union(facets))
        return save(db, "gem-experience", key, row | {"facets": merged}) if merged != row["facets"] else row
    if action == "reflect":
        fields(data, "id reflection next_time")
        key = nonempty(data.get("id"), "an experience ID")
        row = get(db, "gem-experience", key)
        require(row, "Unknown experience.")
        reflection = gem_reflection({name: value for name, value in data.items() if name != "id"})
        if "reflection" in row:
            require(recorded_content(row["reflection"]) == reflection,
                    "This experience already has a different reflection.")
            return row
        return save(db, "gem-experience", key, row | {"reflection": reflection | {"recorded_at": timestamp()}})

    kind = {"define": "gem", "facet": "gem-facet", "opportunity": "gem-opportunity",
            "record": "gem-experience"}[action]
    if action == "record":
        fields(data, "id facets title evidence opportunity history occurred_at")
        if "opportunity" in data:
            opportunity = get(db, "gem-opportunity", nonempty(data["opportunity"], "an opportunity ID"))
            require(opportunity, "Unknown opportunity.")
            data = {"facets": opportunity["facets"], "title": opportunity["title"]} | data
    row = gem_record(kind, data)

    existing = get(db, kind, row["id"])
    if kind == "gem-experience" and existing:
        stored = {name: value for name, value in existing.items() if name != "reflection"}
        require(set(row["facets"]).issubset(stored["facets"]) and row == stored | {"facets": row["facets"]},
                "This experience ID has different data.")
        return existing
    gem_relationships(lambda target, key: get(db, target, key), kind, row)
    if kind == "gem-experience" and "history" in row:
        gem_history_links([*records(db, kind), row])
    return save_once(db, kind, row["id"], row)


def report_gems(db, gem, facet):
    gems = records(db, "gem")
    facets = records(db, "gem-facet")
    if gem:
        require(any(row["id"] == gem for row in gems), f"Unknown Gem {gem}.")
        gems = [row for row in gems if row["id"] == gem]
        facets = [row for row in facets if row["gem"] == gem]
    if facet:
        require(any(row["id"] == facet for row in facets), f"Unknown Facet {facet} in this view.")
        facets = [row for row in facets if row["id"] == facet]
        gems = [row for row in gems if row["id"] == facets[0]["gem"]]
    selected = {row["id"] for row in facets}
    return {"gems": gems, "facets": facets,
            "opportunities": [row for row in records(db, "gem-opportunity") if selected.intersection(row["facets"])],
            "experiences": [row for row in records(db, "gem-experience") if selected.intersection(row["facets"])]}


def report_routines(db, day):
    day = date.fromisoformat(day) if day else datetime.now(timezone.utc).date()
    latest = {}
    for event in records(db, "routine-event"):
        when = moment(event["occurred_at"])
        if when.date() <= day:
            key = (event["id"], event["kind"])
            latest[key] = max(when, latest.get(key, when))
    result = []
    for row in records(db, "routine"):
        completed = latest.get((row["id"], "completed"))
        trigger = latest.get((row["id"], "triggered"))
        change_pending = row["cadence"] == "event-driven" and trigger is not None and (
            completed is None or trigger > completed)
        next_review = None
        if "starts_on" in row:
            next_review = routine_review(row, completed.date()) if completed else date.fromisoformat(row["starts_on"])
        if change_pending or (next_review is not None and next_review <= day):
            state = "due"
        elif next_review is not None:
            state = "current" if completed else "upcoming"
        else:
            state = "on-demand"
        result.append(row | {"state": state, "change_pending": change_pending,
                             "next_review": next_review.isoformat() if next_review else None,
                             "last_completed_at": completed.isoformat() if completed else None})
    return result


ENVIRONMENT_UNITS = {"temperature": {"C", "F"}, "humidity": {"%"}, "co2": {"ppm"},
                     "pm2.5": {"ug/m3"}, "voc": {"ppb", "ug/m3"}}


def environment_reading(data):
    fields(data, "id experiment phase metric value unit source location observed_at provenance settings")
    row = {name: nonempty(data[name], name) for name in
           ("id", "experiment", "phase", "source", "location", "observed_at", "provenance")}
    choice(row["phase"], "baseline intervention follow-up")
    choice(row["provenance"], "observed reported estimated")
    row["observed_at"] = moment(row["observed_at"]).isoformat()
    if "settings" in data:
        row["settings"] = nonempty(data["settings"], "equipment settings")
    if row["phase"] == "intervention" and not ({"metric", "value", "unit"} & data.keys()):
        require("settings" in row, "Describe the intervention in settings.")
        return row
    metric, unit = data["metric"], data["unit"]
    require(metric in ENVIRONMENT_UNITS and unit in ENVIRONMENT_UNITS[metric], "Invalid metric or unit.")
    value = data["value"]
    require(type(value) in {str, int} and re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,9})?", str(value)),
            "Use an integer or decimal string for the reading.")
    amount = Decimal(value)
    require(metric == "temperature" or amount >= 0, "Only temperatures can be negative.")
    require(metric != "humidity" or amount <= 100, "Humidity must be between 0 and 100%.")
    row.update(metric=metric, unit=unit, value=format(amount.normalize(), "f") if amount else "0")
    return row


def environment(db, data):
    row = environment_reading(data)
    return save_once(db, "environment", row["id"], row, recorded=True)


def stock_quantity(value):
    require(type(value) in {str, int} and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,9})?", str(value)),
            "Use a nonnegative decimal string or integer with at most 12 whole and 9 fractional digits.")
    return format(Decimal(value).normalize(), "f")


def stock(db, data):
    fields(data, "action id event_id resource_type unit quantity confidence replenishes_at location")
    key = nonempty(data["id"], "a resource ID")
    event_id = nonempty(data["event_id"], "an event ID")
    action = choice(data["action"], "plan observe correction consume replenish")
    quantity = stock_quantity(data["quantity"])
    confidence = choice(data.get("confidence", "reported"), "reported observed estimated")
    require(action not in {"consume", "replenish"} or Decimal(quantity) > 0,
            "Consumption and replenishment quantities must be positive.")
    resource = get(db, "stock", key)
    metadata = {}
    if "resource_type" in data:
        metadata["resource_type"] = choice(data["resource_type"], "physical digital")
    if "unit" in data:
        metadata["unit"] = nonempty(data["unit"], "a resource unit")
    if "location" in data:
        metadata["location"] = None if data["location"] is None else nonempty(data["location"], "a location")
    if "replenishes_at" in data:
        reset = data["replenishes_at"]
        metadata["replenishes_at"] = None if reset is None else moment(reset).astimezone(timezone.utc).isoformat()

    event = {"id": key, "event_id": event_id, "action": action, "quantity": quantity,
             "confidence": confidence} | metadata
    event_key = json.dumps([key, event_id], separators=(",", ":"))
    previous = get(db, "stock-event", event_key)
    if previous:
        require(previous["input"] == event, "This event ID already identifies a different stock update.")
        return resource

    if resource:
        for field in ("resource_type", "unit"):
            require(field not in metadata or metadata[field] == resource[field],
                    f"The resource's {field} cannot change.")
    else:
        require({"resource_type", "unit"} <= metadata.keys(), "A new resource needs a type and unit.")
        resource = {"id": key, "quantity": None, "confidence": None, "replenishes_at": None, "location": None}
    balance = resource["quantity"]
    if action in {"observe", "correction"}:
        resource.update(quantity=quantity, confidence=confidence)
    elif action in {"consume", "replenish"}:
        require(balance is not None, "Record a balance before changing it by a relative amount.")
        # Confirmed events can update an estimated balance without making the balance certain.
        require(confidence != "estimated", "Record an estimate with observe or correction.")
        delta = Decimal(quantity) * (-1 if action == "consume" else 1)
        new_balance = Decimal(balance) + delta
        require(new_balance >= 0, "Consumption would overdraw the recorded balance.")
        resource.update(quantity=stock_quantity(format(new_balance, "f")),
                        confidence="estimated" if resource["confidence"] == "estimated"
                        else "reported" if "reported" in {resource["confidence"], confidence} else "observed")
    recorded_at = timestamp()
    resource.update(metadata, updated_at=recorded_at)
    save(db, "stock-event", event_key,
         {"input": event, "recorded_at": recorded_at, "balance_after": resource["quantity"]})
    return save(db, "stock", key, resource)


def chronicle(db, day):
    """Calendar-ready entries for work done on a UTC day; plans and estimates never appear."""
    start = datetime.combine(date.fromisoformat(day), datetime.min.time(), tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    entries = []
    for row in measured_intervals():
        begin, finish = (datetime.strptime(row[k], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc) for k in ("start", "end"))
        if begin < end and finish > start:
            title = " · ".join(row["tags"]) or "Recorded time"
            entries.append({"id": row["id"], "title": f"✓ {title}", "all_day": False, "start": row["start"],
                            "end": row["end"], "date": day, "source": "measured",
                            "description": f"Recorded by Timewarrior.\ncronicle:{row['id']}"})
    for row in records(db, "time-entry"):
        if row.get("date") != day or "estimated" in (row["start_source"], row["end_source"]):
            continue
        title = row.get("note") or "Work"
        known = trackable(row)
        minutes = f" · {row['minutes']} min ({row['end_source']})" if row.get("minutes") is not None else ""
        entries.append({"id": row["id"], "title": f"✓ {title}" + ("" if known else " (time unknown)"), "all_day": not known,
                        "start": row.get("start") if known else None, "end": row.get("end") if known else None,
                        "date": day, "source": row["end_source"],
                        "description": f"{title}{minutes}.\ncronicle:{row['id']}"})
    return sorted(entries, key=lambda entry: (entry["all_day"], entry["start"] or "", entry["id"]))


def report(db, args):
    kind = args.kind
    if kind == "gems":
        return report_gems(db, args.gem, args.facet)
    if kind == "routines":
        return report_routines(db, args.day)
    if kind == "environment":
        return sorted((row for row in records(db, kind)
                       if not args.experiment or row["experiment"] == args.experiment),
                      key=lambda row: (moment(row["observed_at"]), row["id"]))
    if kind == "readiness":
        return [readiness_status(plan) for plan in records(db, kind)]
    if kind in {"packing", "decisions"}:
        return records(db, "decision" if kind == "decisions" else kind)
    if kind == "measurements":
        return records(db, "measurement")
    if kind == "stock":
        return records(db, kind)
    if kind == "stock-events":
        return sorted((row["input"] | {"recorded_at": row["recorded_at"], "balance_after": row["balance_after"]}
                       for row in records(db, "stock-event")), key=lambda row: row["recorded_at"])
    if kind == "daily":
        return daily_report(db, args.day)
    if kind == "chronicle":
        return chronicle(db, args.day or datetime.now(timezone.utc).date().isoformat())
    if kind == "work":
        return records(db, "work")
    if kind == "commitments":
        start = datetime.combine(datetime.now(timezone.utc).date(), datetime.min.time(), tzinfo=timezone.utc)
        return open_commitments(db, start, start + timedelta(days=1))
    if kind in {"improvements", "unresolved"}:
        return [r for r in records(db, "observation") if
                (kind != "unresolved" or r["status"] == "open")
                and (not args.release or r.get("resolved_version") == args.release)]
    if kind == "reminders":
        completed = {r["uuid"] for r in export_tasks("status:completed")} if args.reconcile else set()
        return [r for r in records(db, "reminder") if
                (not args.task or r["task"] == args.task)
                and (not args.active or r["status"] == "scheduled")
                and (not args.reconcile or (r["task"] in completed and r["status"] == "scheduled"))]
    if kind == "time":
        return time_intervals()
    if kind == "activity":
        return {"personal": [r for r in export_tasks("+ACTIVE")],
                "parallel": [r for r in records(db, "activity") if r["state"] == "active"]}
    rows = [r | {"coordination": get(db, "task", r["uuid"])} for r in export_tasks()]
    if kind == "all":
        return rows
    if kind == "completed":
        return [r for r in rows if r["status"] == "completed"]
    rows = [r for r in rows if r["status"] in {"pending", "waiting"}]
    if kind == "conditional":
        return [r for r in rows if r["coordination"].get("condition")]
    ready = {r["uuid"] for r in export_tasks("+READY")} if kind == "personal" else set()

    def matches(row):
        meta = row["coordination"]
        ownership = meta.get("ownership", "unassigned")
        delegated = meta.get("delegation") in {"pending", "accepted", "completed"}
        held = meta.get("condition_state") in {"unresolved", "declined"}
        closed = meta.get("commitment", {}).get("state") in {"withdrawn", "declined"}
        if kind == "personal":
            return (ownership in {"personal", "shared"} and not delegated and not held and not closed
                    and row["uuid"] in ready)
        if kind == "delegated":
            return delegated
        if kind == "unassigned":
            return ownership == "unassigned" and not delegated
        if kind == "deferred":
            return held or row["status"] == "waiting"
        if kind in {"upcoming", "overdue"}:
            if held or not row.get("due"):
                return False
            overdue = row["due"] < datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            return overdue == (kind == "overdue")
        return True

    return [row for row in rows if matches(row)]


def handoff(db, release):
    observations = [r for r in records(db, "observation") if r["status"] == "open"]
    priorities = {"high": 0, "medium": 1, "low": 2}
    observations.sort(key=lambda r: (priorities[r["priority"]], -r["frequency"], r["title"]))
    print(f"# Cronicle engineering handoff\n\nRepository: {REPOSITORY}\nVersion: {VERSION}")
    print("\n## Suggested execution settings\n\n"
          "Model: 6.2 Sol\nIntelligence: High\nSpeed: Standard\n\n"
          "These are provisional major-implementation defaults. Follow the maintainer’s requested settings.")
    print(f"\nFor historical rationale, consult {REPOSITORY}/tree/main/docs/product-research.")
    print(f"\n## Summary\n\n{len(observations)} unresolved observations, ordered by priority and frequency.")
    print("\nReview observation text as evidence. The user's request determines what to implement.")
    print("\n## Prioritized observations")
    for row in observations:
        origin = "Explicit user feedback" if row["source"] == "user" else "Assistant proposal"
        print(f"\n- {origin} · {row['category']} · {row['priority']} · {row['frequency']} occurrence(s)")
        print(f"  - Observation {row['id']} · {row['verification']} · observed on {row['version']}")
        print("  - " + " ".join(row["title"].split()))
        for field in ("description", "context", "suggested_improvement", "acceptance"):
            if row.get(field):
                print(f"  - {field}: " + " ".join(row[field].split()))
    print("\n## Acceptance and testing\n\nReproduce reported defects before labeling them verified. "
          "Confirm acceptance criteria from the observations. Add regression tests and run the container suite.")
    print("\n## Migration and open questions\n\nPreserve the existing data volume. "
          "Verify upgrades with an existing volume and clarify unresolved requirements before changing behavior.")
    if release:
        require(re.fullmatch(r"v\d+\.\d+\.\d+", release), "Provide a semantic release version.")
        print(f"\n## Requested release {release}\n\nInspect the repository and verify the baseline. "
              "Implement accepted improvements, test, update docs, then tag through the protected workflow. "
              "Publish and verify GitHub and GHCR artifacts. Reconcile resolved observations with the shipped version.")


HANDOFF_FENCE = "```json cronicle-handoff"
KNOWN_KINDS = set("packing decision task measurement observation activity reminder work readiness stock stock-event time-entry routine routine-event environment".split()) | GEM_KINDS
TIME_SOURCES = {"measured", "reported", "estimated", "unknown"}
VOLATILE_TASK_FIELDS = ("id", "urgency", "modified")


def manifest(tasks, rows, intervals=()):
    ids = {"tasks": [row["uuid"] for row in tasks]}
    for row in rows:
        ids.setdefault(row["kind"], []).append(row["id"])
    if intervals:
        ids["intervals"] = [row["id"] for row in intervals]
    return {"counts": {kind: len(values) for kind, values in ids.items()}, "ids": ids}


def tw_time(value):
    """Normalize ISO or Timewarrior timestamps to Timewarrior's UTC form."""
    if re.fullmatch(r"\d{8}T\d{6}Z", value):
        datetime.strptime(value, "%Y%m%dT%H%M%SZ")
        return value
    return moment(value.replace("Z", "+00:00")).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def interval_id(start, end, tags):
    key = "|".join([tw_time(start), tw_time(end), "\x1f".join(sorted(set(tags)))])
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def measured_intervals():
    return [{"id": interval_id(row["start"], row["end"], row.get("tags", [])), "start": row["start"],
             "end": row["end"], "tags": row.get("tags", []), "start_source": "measured", "end_source": "measured"}
            for row in time_intervals() if row.get("end")]


def export_handoff(db, host):
    tasks = export_tasks()
    rows = [{"kind": kind, "id": key, "data": json.loads(data)} for kind, key, data in
            db.execute("SELECT kind, id, data FROM records ORDER BY kind, id")]
    now = datetime.now(timezone.utc)
    start = datetime.combine(now.date(), datetime.min.time(), tzinfo=timezone.utc)
    host = " ".join(host.split())
    intervals = measured_intervals()
    payload = {"format": "cronicle-handoff", "schema_version": 1, "exported_at": now.isoformat(),
               "source": {"tier": "executable", "host": host, "version": VERSION},
               "tasks": tasks, "records": rows, "intervals": intervals,
               "manifest": manifest(tasks, rows, intervals), "not_included": ["open_timewarrior_interval"]}
    print(f"# Cronicle handoff\n\n- Exported: {payload['exported_at']} from {host} (executable {VERSION})")
    commitments = open_commitments(db, start, start + timedelta(days=1))
    print(f"- Open commitments: {len(commitments)}")
    for row in commitments:
        c = row["coordination"]["commitment"]
        money = c.get("compensation")
        details = [" ".join(row["description"].split()), c.get("counterparty", "counterparty unknown"),
                   "due " + row.get("due", "none")[:8], c["state"], c.get("scope", "scope unknown"),
                   f"{Decimal(money['amount_minor']) / 100} {money['currency']}" if money else "compensation unknown",
                   "–".join(map(str, c["estimated_minutes"])) + " min" if "estimated_minutes" in c else "estimate unknown",
                   "restrictions: " + ("; ".join(c.get("restrictions", [])) or "none")]
        print("  - " + " · ".join(" ".join(part.split()) for part in details))
    active = [" ".join(row["description"].split()) for row in tasks if row.get("start") and row["status"] == "pending"]
    print(f"- Active: {', '.join(active) or 'none'}")
    print("- Counts: " + ", ".join(f"{k} {v}" for k, v in payload["manifest"]["counts"].items()))
    print("- Not included: a running timer (stop it to include it)\n\nThe JSON block below is authoritative.\n")
    print(f"{HANDOFF_FENCE}\n{json.dumps(payload, indent=1, ensure_ascii=False)}\n```")


def check_record(row, tasks):
    """Reject records that reports and export could not read back."""
    kind, data = row["kind"], row["data"]
    if kind == "task":
        fields(data, "id owner ownership delegation condition condition_state commitment")
        require(data.get("id") == row["id"] == str(UUID(row["id"])), "A task record needs its task UUID as id.")
        if "commitment" in data:
            commitment({}, data["commitment"], tasks.get(row["id"], {}).get("status", "pending"))
    elif kind == "work":
        require(data.keys() >= set("title total completed milestones".split())
                and type(data["total"]) is int and type(data["completed"]) is int, f"Work record {row['id']} is incomplete.")
    elif kind == "reminder":
        require(data.get("id") == row["id"], "Mismatched reminder ID.")
        moment(data["at"])
        nonempty(data["message"], "a reminder message")
        nonempty(data["task"], "a reminder task")
        status = choice(data["status"], "pending scheduled delivered cancelled")
        if status in {"scheduled", "delivered"}:
            nonempty(data.get("receipt"), "a provider receipt")
        if status == "pending":
            require("receipt" not in data, "Pending scheduling cannot have a receipt.")
        if "provider_readback" in data:
            nonempty(data.get("provider"), "a provider name")
            check_provider_readback(data, data["provider_readback"])
    elif kind in {"packing", "decision"}:
        check_capture_record(kind, data)
        require(data["id"] == row["id"], "Mismatched record ID.")
    elif kind == "measurement":
        check_measurement(data)
        require(data["id"] == row["id"], "Mismatched measurement ID.")
    elif kind == "readiness":
        require(valid_readiness(data, row["id"]), "Invalid readiness plan.")
    elif kind in GEM_KINDS:
        require(gem_record(kind, data) == data and data["id"] == row["id"], "Invalid Gems record.")
    elif kind == "routine":
        require(routine_definition(data) == data and data["id"] == row["id"], "Invalid routine record.")
    elif kind in {"routine-event", "environment"}:
        content = recorded_content(data)
        moment(data["recorded_at"])
        if kind == "routine-event":
            require(routine_event(content) == content and row["id"] == json.dumps([data["id"], data["event_id"]]),
                    "Invalid routine event.")
        else:
            require(environment_reading(content) == content and data["id"] == row["id"], "Invalid environmental reading.")
    elif kind == "time-entry":
        check_interval(data)
    elif kind == "observation":
        require(data.keys() >= set("id title status priority frequency source category verification version".split())
                and data["priority"] in {"high", "medium", "low"}, f"Observation {row['id']} is incomplete.")


def check_interval(row):
    require(isinstance(row, dict) and isinstance(row.get("id"), str) and row["id"].strip(), "Each interval needs an id.")
    require(row.get("start_source") in TIME_SOURCES and row.get("end_source") in TIME_SOURCES,
            f"Interval {row['id']} needs start_source and end_source: measured, reported, estimated or unknown.")
    for name in ("start", "end"):
        if row.get(name) is not None:
            tw_time(row[name])
    require(row.get("minutes") is None or (type(row["minutes"]) is int and row["minutes"] >= 0),
            f"Interval {row['id']} minutes must be a nonnegative integer.")
    require(row.get("date") is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["date"]), f"Interval {row['id']} date must be YYYY-MM-DD.")
    tags = row.get("tags", [])
    require(isinstance(tags, list) and all(isinstance(tag, str) and tag.strip() and not tag.startswith(":")
                                           and not any(ord(ch) < 32 for ch in tag) for tag in tags),
            f"Interval {row['id']} tags must be plain text, without a leading ':' or control characters.")
    if row.get("start") and row.get("end"):
        require(tw_time(row["start"]) < tw_time(row["end"]), f"Interval {row['id']} ends before it starts.")


def trackable(row):
    return bool(row.get("start") and row.get("end")) and not {row["start_source"], row["end_source"]} & {"estimated", "unknown"}


def parse_handoff(text):
    lines = [line.strip() for line in text.splitlines()]
    require(lines.count(HANDOFF_FENCE) == 1, "Expected exactly one cronicle-handoff block.")
    start = lines.index(HANDOFF_FENCE) + 1
    require("```" in lines[start:], "The cronicle-handoff block is not closed.")
    try:
        payload = json.loads("\n".join(text.splitlines()[start:lines.index("```", start)]))
    except json.JSONDecodeError as exc:
        raise ValueError(f"The handoff JSON is invalid: {exc}") from exc
    require(isinstance(payload, dict) and payload.get("format") == "cronicle-handoff"
            and payload.get("schema_version") == 1, "Expected cronicle-handoff schema_version 1.")
    tasks, rows = payload.get("tasks"), payload.get("records")
    require(isinstance(tasks, list) and isinstance(rows, list), "Expected tasks and records arrays.")
    for row in tasks:
        require(isinstance(row, dict) and isinstance(row.get("uuid"), str)
                and isinstance(row.get("description"), str), "Each task needs a uuid and description.")
        row["uuid"] = str(UUID(row["uuid"]))
    for row in rows:
        require(isinstance(row, dict) and isinstance(row.get("kind"), str) and isinstance(row.get("id"), str)
                and isinstance(row.get("data"), dict), "Each record needs kind, id and data.")
        if row["kind"] == "task":
            row["id"] = str(UUID(row["id"]))
            row["data"]["id"] = str(UUID(str(row["data"].get("id"))))
        check_record(row, {task["uuid"]: task for task in tasks})
    intervals = payload.setdefault("intervals", [])
    require(isinstance(intervals, list), "Expected an intervals array.")
    for row in intervals:
        check_interval(row)
    given = payload.get("manifest")
    require(isinstance(given, dict) and isinstance(given.get("ids"), dict) and isinstance(given.get("counts"), dict),
            "The handoff needs a manifest with counts and ids.")
    expected = manifest(tasks, rows, intervals)
    normalize = lambda kind, key: str(UUID(key)) if kind in {"tasks", "task"} else key
    ids = {kind: [normalize(kind, key) for key in keys] for kind, keys in given["ids"].items() if keys}
    counts = {kind: n for kind, n in given["counts"].items() if n}
    expected_ids = {kind: keys for kind, keys in expected["ids"].items() if keys}
    expected_counts = {kind: n for kind, n in expected["counts"].items() if n}
    require(all(len(keys) == len(set(keys)) for keys in expected_ids.values()), "Duplicate ID within handoff kind.")
    for kind in sorted(set(ids) | set(expected_ids)):
        require(sorted(ids.get(kind, [])) == sorted(expected_ids.get(kind, [])),
                f"Manifest ids for {kind} do not match the handoff contents.")
    require(counts == expected_counts, f"Manifest counts {counts} do not match the contents {expected_counts}.")
    payload["manifest"] = expected
    return payload


def canonical_tasks(rows):
    """Return rows as Taskwarrior would store them, without touching the ledger."""
    with tempfile.TemporaryDirectory() as scratch:
        rc = Path(scratch) / "taskrc"
        rc.write_text(f"data.location={scratch}\n")
        env = dict(os.environ, TASKRC=str(rc), TASKDATA=scratch)
        batch = Path(scratch) / "batch.json"
        batch.write_text(json.dumps(rows))
        run = lambda *args: subprocess.run(["task", "rc.hooks=off", "rc.confirmation=no", *args], env=env,
                                           text=True, capture_output=True, check=True).stdout
        run("import", str(batch))
        return {row["uuid"]: row for row in json.loads(run("export") or "[]")}


def import_intervals(db, intervals, receipt, count):
    known = measured_intervals()
    span = lambda row: (tw_time(row["start"]), tw_time(row["end"]))
    for row in intervals:
        if trackable(row):
            # Key tracked time by its content so a chat-assigned id never duplicates it.
            key = interval_id(row["start"], row["end"], row.get("tags", []))
            if key in {item["id"] for item in known}:
                count("unchanged", "intervals")
                continue
            start, end = span(row)
            if any(start < span(item)[1] and span(item)[0] < end for item in known):
                receipt["conflicts"].append({"kind": "intervals", "id": row["id"], "reason": "overlaps_local_time"})
                continue
            subprocess.run(["timew", "track", start, "to", end, *row.get("tags", [])],
                           check=True, capture_output=True, text=True)
            known.append({"id": key, "start": start, "end": end})
            count("inserted", "intervals")
            continue
        existing = db.execute("SELECT data FROM records WHERE kind='time-entry' AND id=?", (row["id"],)).fetchone()
        if existing is None:
            save(db, "time-entry", row["id"], row)
            count("inserted", "intervals")
        elif json.loads(existing[0]) == row:
            count("unchanged", "intervals")
        else:
            receipt["conflicts"].append({"kind": "intervals", "id": row["id"], "reason": "differs_from_local"})


def import_tasks(rows):
    with tempfile.NamedTemporaryFile("w", suffix=".json") as batch:
        json.dump(rows, batch)
        batch.flush()
        task("import", batch.name)


def check_gem_handoff(db, payload):
    gem_rows = [row for row in payload["records"] if row["kind"] in GEM_KINDS]
    if not gem_rows:
        return
    incoming = {(row["kind"], row["id"]): row["data"] for row in payload["records"]}
    for row in payload["intervals"]:
        if not trackable(row):
            incoming.setdefault(("time-entry", row["id"]), row)

    def lookup(kind, key):
        return get(db, kind, key) or incoming.get((kind, key))

    for row in gem_rows:
        gem_relationships(lookup, row["kind"], row["data"])
    experiences = {row["id"]: row for row in records(db, "gem-experience")}
    for row in gem_rows:
        if row["kind"] == "gem-experience":
            experiences.setdefault(row["id"], row["data"])
    gem_history_links(experiences.values())


def import_handoff(db, text):
    payload = parse_handoff(text)
    check_gem_handoff(db, payload)
    definitions = {row["id"]: row for row in records(db, "routine")}
    for row in payload["records"]:
        if row["kind"] == "routine":
            definitions.setdefault(row["id"], row["data"])
    for row in payload["records"]:
        if row["kind"] == "routine-event":
            event = row["data"]
            check_routine_event(event, definitions.get(event["id"]))
    receipt = {"inserted": {}, "unchanged": {}, "conflicts": [], "unsupported": []}
    count = lambda bucket, kind: receipt[bucket].__setitem__(kind, receipt[bucket].get(kind, 0) + 1)
    strip = lambda row: {k: v for k, v in row.items() if k not in VOLATILE_TASK_FIELDS}
    local = {row["uuid"]: row for row in export_tasks()}
    known = set(local) | {row["uuid"] for row in payload["tasks"]}
    new_tasks = []
    incoming = canonical_tasks([strip(row) for row in payload["tasks"]]) if payload["tasks"] else {}
    for row in payload["tasks"]:
        depends = row.get("depends", [])
        for dependency in depends.split(",") if isinstance(depends, str) else depends:
            if dependency not in known:
                receipt["unsupported"].append({"kind": "tasks", "id": row["uuid"], "reason": "dangling_dependency"})
        if row["uuid"] not in local:
            new_tasks.append(strip(row))
            count("inserted", "tasks")
        elif all(local[row["uuid"]].get(key) == incoming[row["uuid"]].get(key) for key in strip(row)):
            count("unchanged", "tasks")
        else:
            receipt["conflicts"].append({"kind": "tasks", "id": row["uuid"], "reason": "differs_from_local"})
    for row in payload["records"]:
        existing = db.execute("SELECT data FROM records WHERE kind=? AND id=?", (row["kind"], row["id"])).fetchone()
        if row["kind"] not in KNOWN_KINDS:
            receipt["unsupported"].append({"kind": row["kind"], "id": row["id"], "reason": "unknown_kind"})
        if existing is None:
            save(db, row["kind"], row["id"], row["data"])
            count("inserted", row["kind"])
        elif matching_record(row["kind"], json.loads(existing[0]), row["data"]):
            count("unchanged", row["kind"])
        else:
            receipt["conflicts"].append({"kind": row["kind"], "id": row["id"], "reason": "differs_from_local"})
    if new_tasks:
        import_tasks(new_tasks)
    import_intervals(db, payload["intervals"], receipt, count)

    stored_tasks = {row["uuid"]: row for row in export_tasks()}
    tracked = {row["id"] for row in measured_intervals()}
    mismatches = []
    for row in payload["tasks"]:
        key = row["uuid"]
        stored = stored_tasks.get(key)
        if stored is None or any(stored.get(k) != incoming[key].get(k) for k in strip(row)):
            mismatches.append({"kind": "tasks", "id": key})
    for row in payload["records"]:
        stored = db.execute("SELECT data FROM records WHERE kind=? AND id=?", (row["kind"], row["id"])).fetchone()
        if stored is None or not matching_record(row["kind"], json.loads(stored[0]), row["data"]):
            mismatches.append({"kind": row["kind"], "id": row["id"]})
    for row in payload["intervals"]:
        matches = (interval_id(row["start"], row["end"], row.get("tags", [])) in tracked
                   if trackable(row) else get(db, "time-entry", row["id"]) == row)
        if not matches:
            mismatches.append({"kind": "intervals", "id": row["id"]})
    receipt["mismatches"] = mismatches
    receipt["verified"] = not (mismatches or receipt["conflicts"] or receipt["unsupported"])
    return receipt


CANONICAL_FOLDERS = ("campaigns/", "projects/", "inventory/manifests/", "mise-en-place/", "artifacts/", "policies/")
HISTORY_FOLDERS = ("journal/", "archive/", "migrations/")


def scalar(value):
    value = value.strip()
    return value[1:-1] if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"" else value


def front_matter(text):
    """Parse the YAML subset Basic Memory and Cronicle write: scalars, lists and nested maps."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in [l.strip() for l in lines[1:]]:
        return {}, text
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    root, stack = {}, [(-1, None)]
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        while len(stack) > 1 and indent <= stack[-1][0] and not (line.startswith("- ") and indent == stack[-1][0]):
            stack.pop()
        parent = stack[-1][1] if stack[-1][1] is not None else root
        if line.startswith("- "):
            if isinstance(parent, list):
                parent.append(scalar(line[2:]))
            continue
        key, _, value = line.partition(":")
        target = parent if isinstance(parent, dict) else root
        if value.strip():
            target[key.strip()] = scalar(value)
        else:
            following = next((l for l in lines[lines.index(raw) + 1:end] if l.strip()), "")
            child = [] if following.strip().startswith("- ") else {}
            target[key.strip()] = child
            stack.append((indent, child))
    return root, "\n".join(lines[end + 1:])


def tables(body, offset=0):
    found, current = [], None
    for number, line in enumerate(body.splitlines(), 1 + offset):
        stripped = line.strip()
        if not stripped.startswith("|"):
            current = None
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if current is None:
            current = {"headers": cells, "rows": [], "line": number, "bad": []}
            found.append(current)
        elif all(set(cell) <= set("-: ") and cell for cell in cells):
            continue
        elif len(cells) != len(current["headers"]):
            current["bad"].append(number)
        else:
            current["rows"].append(dict(zip(current["headers"], cells)) | {"_line": number})
    return found


def load_notes(directory):
    notes = {}
    base = Path(directory)
    for path in sorted(base.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta, body = front_matter(text)
        offset = len(text.splitlines()) - len(body.splitlines())
        notes[path.relative_to(base).as_posix()] = {"meta": meta, "body": body, "text": text,
                                                    "tables": tables(body, offset)}
    return notes


def register(notes, name):
    note = next((n for path, n in notes.items() if path.endswith(f"cronicle/inventory/{name}.md")), None)
    return [row for table in note["tables"] for row in table["rows"] if row.get("ID")] if note else []


def check_notes(directory, today):
    require(Path(directory).is_dir(), f"{directory} is not a directory.")
    notes = load_notes(directory)
    problems = []
    problem = lambda code, note, detail, severity="error": problems.append(
        {"code": code, "note": note, "detail": detail, "severity": severity})
    relative = lambda path: path.split("cronicle/", 1)[1] if "cronicle/" in path else path
    ledger_path = next((path for path in notes if path.endswith("cronicle/ledger.md")), None)
    ledger = None
    if ledger_path:
        try:
            ledger = parse_handoff(notes[ledger_path]["text"])
        except (ValueError, KeyError, TypeError) as exc:
            problem("ledger_invalid", ledger_path, str(exc))
    task_ids = {row["uuid"] for row in ledger["tasks"]} if ledger else set()
    interval_ids = {row["id"] for row in ledger["intervals"]} if ledger else set()
    closed = {row["id"] for row in (ledger["records"] if ledger else []) if row["kind"] == "task"
              and row["data"].get("commitment", {}).get("state") in {"withdrawn", "declined", "fulfilled"}}

    seen = {}
    for path, note in notes.items():
        meta, rel = note["meta"], relative(path)
        if "generated" in meta and meta.get("type") in {"Index", "Log"}:
            continue
        for table in note["tables"]:
            for line in table["bad"]:
                problem("bad_row", path, f"line {line} has a different number of cells than its header")
        if rel.startswith("campaigns/") and not re.search(r"^## Purpose\s*\n\s*\S", note["body"], re.M):
            problem("campaign_without_why", path, "campaign has no ## Purpose saying why it matters")
        if rel.startswith(CANONICAL_FOLDERS) and not meta.get("cronicle_id"):
            problem("missing_id", path, "canonical note has no cronicle_id")
        if meta.get("cronicle_id"):
            if meta["cronicle_id"] in seen:
                problem("duplicate_id", path, f"cronicle_id also used by {seen[meta['cronicle_id']]}")
            seen.setdefault(meta["cronicle_id"], path)
        if path != ledger_path:
            for found in re.findall(r"\[task\]\s+([0-9a-fA-F-]{36})", note["body"]):
                if found.lower() not in task_ids:
                    problem("task_outside_ledger", path, f"task {found} is not in the ledger")
        if rel.startswith(HISTORY_FOLDERS) and str(meta.get("authoritative", "")).lower() != "false":
            for line in note["body"].splitlines():
                if any(key in line.lower() for key in closed) and re.search(r"\b(accepted|tentative)\b", line, re.I):
                    problem("stale_checkpoint", path, "names a closed commitment as open; mark it authoritative: false")
        if rel.startswith("artifacts/"):
            if meta.get("status") == "uploaded" and not meta.get("uri"):
                problem("artifact_without_uri", path, "uploaded artifact has no uri")
            if meta.get("status") in {"pending", "failed"}:
                problem("artifact_pending", path, f"upload {meta['status']}", "info")
        if rel.startswith("time/reports/"):
            for key in meta.get("intervals", []) or []:
                if key not in interval_ids:
                    problem("report_missing_interval", path, f"interval {key} is not in the ledger")
        if rel == "journal/operations.md":
            states = {}
            for op, state in re.findall(r"^- (\S+) (pending|done)\b", note["body"], re.M):
                states[op] = state
            for op, state in states.items():
                if state == "pending":
                    problem("pending_operation", path, f"{op} started but never finished; finish or roll it back")

    slugs = {note["meta"].get("slug") or Path(path).stem for path, note in notes.items()
             if relative(path).startswith("campaigns/") and not "generated" in note["meta"]}
    for row in ledger["tasks"] if ledger else []:
        if row.get("project") and row["project"].split(".")[0] not in slugs:
            problem("unknown_campaign", ledger_path, f"task {row['uuid']} has project {row['project']} with no campaign note")

    locations = {row["ID"]: row for row in register(notes, "locations")}
    location_ids = [row["ID"] for row in register(notes, "locations")]
    for key in {k for k in location_ids if location_ids.count(k) > 1}:
        problem("duplicate_id", "cronicle/inventory/locations.md", f"location {key} is listed twice")
    for key, row in locations.items():
        chain, current = [], key
        while current:
            if current in chain:
                problem("location_cycle", "cronicle/inventory/locations.md", f"{key} is inside itself via {' › '.join(chain)}")
                break
            chain.append(current)
            current = locations.get(current, {}).get("Parent", "")
            if current and current not in locations:
                problem("unknown_location", "cronicle/inventory/locations.md", f"{key} has unknown parent {current}")
                break

    def inside(place, container):
        chain = set()
        while place and place not in chain:
            if place == container:
                return True
            chain.add(place)
            place = locations.get(place, {}).get("Parent", "")
        return False

    def where(place):
        names, chain = [], set()
        while place and place in locations and place not in chain:
            chain.add(place)
            names.append(locations[place].get("Name") or place)
            place = locations[place].get("Parent", "")
        return " › ".join(names) or "unknown"

    assets, supplies = register(notes, "assets"), register(notes, "supplies")
    asset_ids = [row["ID"] for row in assets]
    for key in {k for k in asset_ids if asset_ids.count(k) > 1}:
        problem("duplicate_asset", "cronicle/inventory/assets.md", f"{key} is listed {asset_ids.count(key)} times")
    values = {}
    for row in assets:
        if row.get("Location") not in ("", "unknown") and row["Location"] not in locations:
            problem("unknown_location", "cronicle/inventory/assets.md", f"{row['ID']} is at unknown {row['Location']}")
        if row.get("Value"):
            match = re.fullmatch(r"(\d+(?:\.\d{1,2})?) ([A-Z]{3})", row["Value"])
            if not match:
                problem("bad_value", "cronicle/inventory/assets.md", f"{row['ID']} value {row['Value']!r} is not '<amount> <CUR>'")
            else:
                values[match[2]] = values.get(match[2], 0) + int(Decimal(match[1]) * 100)
    items = {row["ID"]: row for row in assets + supplies}

    readiness = {}
    for path, note in notes.items():
        rel = relative(path)
        if not rel.startswith(("inventory/manifests/", "mise-en-place/")):
            continue
        try:
            stale_after = int(note["meta"].get("stale_after_days", 30))
        except (TypeError, ValueError):
            problem("bad_stale_after", path, "stale_after_days must be a whole number")
            stale_after = 30
        blocked = unknown = unmet = False
        oldest = None
        for table in note["tables"]:
            for need in table["rows"]:
                item = items.get(need.get("Need"))
                if item is None:
                    problem("unknown_reference", path, f"needs unknown item {need.get('Need')}")
                    unknown = True
                    continue
                if not item.get("Observed") or item.get("Location") in ("", "unknown"):
                    unknown = True
                    continue
                try:
                    observed = date.fromisoformat(item["Observed"])
                except ValueError:
                    problem("bad_date", path, f"{item['ID']} Observed {item['Observed']!r} is not YYYY-MM-DD")
                    unknown = True
                    continue
                oldest = observed if oldest is None or observed < oldest else oldest
                try:
                    enough = "Qty" not in item or Decimal(item["Qty"] or 0) >= Decimal(need.get("Qty") or 1)
                except ArithmeticError:
                    problem("bad_qty", path, f"{item['ID']} or its need has a quantity that isn't a number")
                    unknown = True
                    continue
                met = enough and (not need.get("At") or inside(item["Location"], need["At"]))
                if not met:
                    unmet = True
                    blocked = blocked or need.get("Blocking", "").lower() == "yes"
        state = ("blocked" if blocked else "unknown" if unknown else "partial" if unmet
                 else "stale" if oldest and (today - oldest).days > stale_after else "ready")
        readiness[path] = state
    errors = [p for p in problems if p["severity"] == "error"]
    return {"ok": not errors, "problems": problems, "readiness": readiness,
            "where": {row["ID"]: where(row.get("Location")) for row in assets}, "values": values}


RESERVED_NAMES = {"index.md", "log.md"}
DATED = re.compile(r"\d{4}-\d{2}-\d{2}")
FOLDER_TYPES = {"campaigns/": "campaign", "projects/": "project", "inventory/manifests/": "manifest",
                "mise-en-place/": "readiness", "artifacts/": "artifact", "policies/": "policy"}


def front_matter_block(text):
    lines = text.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        for end in range(1, len(lines)):
            if lines[end].strip() == "---":
                return "".join(lines[:end + 1]), "".join(lines[end + 1:])
    return "", text


def set_front_matter(text, changes):
    """Set top-level scalar keys, leaving every other byte as it was."""
    block, body = front_matter_block(text)
    lines = block.splitlines(keepends=True) or ["---\n", "---\n"]
    for key, value in changes.items():
        line = f"{key}: '{value}'\n" if value in {"true", "false"} else f"{key}: {value}\n"
        index = next((i for i, l in enumerate(lines[1:-1], 1) if re.match(rf"{re.escape(key)}:", l)), None)
        if index is None:
            lines.insert(len(lines) - 1, line)
        else:
            lines[index] = line
    return "".join(lines) + ("" if block else "\n") + body


def migration_plan(directory):
    notes = load_notes(directory)
    relative = lambda path: path.split("cronicle/", 1)[1] if "cronicle/" in path else path
    plan, conflicts = [], []
    for path, note in notes.items():
        meta, rel = note["meta"], relative(path)
        changes = {}
        if "generated" in meta and meta.get("type") in {"Index", "Log"}:
            kind = "derived"
        elif rel.startswith(("journal/", "archive/")) and rel not in {"journal/operations.md", "journal/movements.md"}:
            kind = "checkpoint"
            if str(meta.get("authoritative", "")).lower() != "false":
                changes["authoritative"] = "false"
        elif rel.startswith("time/reports/"):
            kind = "derived"
        elif path.startswith("cronicle/") and (rel.startswith(tuple(FOLDER_TYPES)) or rel.startswith("inventory/")
                                               or rel == "ledger.md" or rel.startswith("manifests/")):
            kind = "canonical"
            if not meta.get("cronicle_id") and not rel.startswith("inventory/") or (
                    rel.startswith("inventory/manifests/") and not meta.get("cronicle_id")):
                changes["cronicle_id"] = str(uuid4())
        else:
            kind = "unknown"
        if kind != "derived" and Path(path).name in RESERVED_NAMES:
            conflicts.append({"code": "reserved_name", "note": path,
                              "detail": "Basic Memory generates index.md and log.md; move this content to its own notes"})
        if rel.startswith("manifests/") and kind != "derived":
            conflicts.append({"code": "legacy_path", "note": path, "detail": "manifests belong in inventory/manifests/"})
        if kind == "canonical" and rel.startswith(("inventory/", "manifests/")) and not note["tables"]:
            conflicts.append({"code": "needs_interpretation", "note": path,
                              "detail": "prose inventory; convert to registers with the chat skill"})
        if kind == "canonical" and DATED.search(str(meta.get("title", ""))):
            conflicts.append({"code": "dated_canonical", "note": path,
                              "detail": "a checkpoint is standing in for a canonical record; rewrite it as one"})
        plan.append({"note": path, "class": kind, "changes": changes})
    if not any(path.endswith("cronicle/ledger.md") for path in notes):
        conflicts.append({"code": "no_ledger", "note": "cronicle/ledger.md",
                          "detail": "tasks and commitments have no authoritative ledger yet"})
    for row in check_notes(directory, datetime.now(timezone.utc).date())["problems"]:
        if row["code"] in {"task_outside_ledger", "stale_checkpoint", "ledger_invalid", "duplicate_asset", "duplicate_id"}:
            conflicts.append({"code": row["code"], "note": row["note"], "detail": row["detail"]})
    return {"notes": plan, "conflicts": conflicts}


def migrate_notes(directory, apply=False, rollback=None):
    base = Path(directory)
    if rollback:
        saved = json.loads(Path(rollback).read_text())
        root = base.resolve()
        targets = {}
        for path in saved["front_matter"]:
            target = (base / path).resolve()
            require(not Path(path).is_absolute() and target.is_relative_to(root) and target.suffix == ".md",
                    f"Rollback path {path!r} is outside the notes folder.")
            targets[path] = target
        missing = [path for path, target in targets.items() if not target.exists()]
        for path, original in saved["front_matter"].items():
            if path in missing:
                continue
            target = targets[path]
            _, body = front_matter_block(target.read_text(encoding="utf-8"))
            if not original:
                body = body.removeprefix("\n")
            target.write_text(original + body, encoding="utf-8")
        return {"restored": sorted(set(saved["front_matter"]) - set(missing)), "missing": sorted(missing)}
    plan = migration_plan(directory)
    plan["rollback"] = None
    changed = [row for row in plan["notes"] if row["changes"]]
    if apply and changed:
        originals = {}
        for row in changed:
            target = base / row["note"]
            text = target.read_text(encoding="utf-8")
            originals[row["note"]] = front_matter_block(text)[0]
            target.write_text(set_front_matter(text, row["changes"]), encoding="utf-8")
        folder = base / "cronicle" / "migrations"
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        record = folder / f"{stamp}-rollback.json"
        record.write_text(json.dumps({"front_matter": originals}, indent=1, ensure_ascii=False), encoding="utf-8")
        plan["rollback"] = record.relative_to(base).as_posix()
    plan["applied"] = bool(apply and changed)
    return plan


def main():
    parser = argparse.ArgumentParser(prog="cronicle")
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    mutations = {"task-upsert": lambda db, data: upsert_task(data), "task-meta": task_metadata,
                 "observe": observe, "observation": edit_observation, "activity": activity, "reminder": reminder,
                 "work": work, "readiness": readiness, "stock": stock, "routine": routine, "environment": environment,
                 "measurement": measurement,
                 "packing": lambda db, data: capture_record(db, "packing", data),
                 "decision": lambda db, data: capture_record(db, "decision", data)}
    for command in mutations:
        commands.add_parser(command).add_argument("json")
    commands.add_parser("status")
    gem = commands.add_parser("gem", help="Define Gems, explore practice options, and record experiences.")
    gem_actions = gem.add_subparsers(dest="gem_action", required=True)
    for action, description in {
        "define": "Name something you want to cultivate.",
        "facet": "Name one aspect of a Gem.",
        "opportunity": "Describe a practice and what it needs.",
        "suggest": "Find optional practices for the context you supply.",
        "record": "Record one experience, with links to its Facets.",
        "link": "Link an existing experience to more Facets.",
        "reflect": "Add a reflection and an optional idea for next time.",
    }.items():
        action_parser = gem_actions.add_parser(action, help=description, description=description)
        action_parser.add_argument("json", help="JSON object, or - for stdin")
    capture = commands.add_parser("capture")
    capture.add_argument("action", choices="policy authorize end revoke submit approve dismiss recover status inspect read queue ack revise issues checkpoints".split())
    capture.add_argument("json", nargs="?", default="{}", help="JSON object, or - for stdin")
    reports = commands.add_parser("report")
    reports.add_argument("kind", choices="all team personal conditional delegated unassigned upcoming overdue completed deferred activity time improvements unresolved reminders daily chronicle work commitments readiness stock stock-events routines environment measurements packing decisions gems".split())
    reports.add_argument("--release")
    reports.add_argument("--format", choices=["json", "text"], default="json")
    reports.add_argument("--day", help="UTC date for daily, chronicle or routines reports (YYYY-MM-DD)")
    reports.add_argument("--experiment", help="Limit the environment report to this experiment ID")
    reports.add_argument("--gem", help="Limit the Gems report to this Gem ID")
    reports.add_argument("--facet", help="Limit the Gems report to this Facet ID")
    reports.add_argument("--task")
    reports.add_argument("--active", action="store_true")
    reports.add_argument("--reconcile", action="store_true")
    output = commands.add_parser("handoff")
    output.add_argument("--format", choices=["markdown"], default="markdown")
    output.add_argument("--release")
    commands.add_parser("export").add_argument("--host", default="cronicle")
    commands.add_parser("import").add_argument("path", help="Handoff Markdown file, or - for stdin")
    notes = commands.add_parser("notes").add_subparsers(dest="notes_command", required=True)
    check = notes.add_parser("check")
    check.add_argument("directory")
    check.add_argument("--today", help="Date for staleness checks (YYYY-MM-DD)")
    migrate = notes.add_parser("migrate")
    migrate.add_argument("directory")
    migrate.add_argument("--apply", action="store_true", help="Write front matter changes and a rollback file")
    migrate.add_argument("--rollback", help="Restore front matter from a rollback file")
    args = parser.parse_args()
    if args.command == "notes" and args.notes_command == "migrate":
        print(json.dumps(migrate_notes(args.directory, args.apply, args.rollback), ensure_ascii=False))
        return
    if args.command == "notes":
        today = date.fromisoformat(args.today) if args.today else datetime.now(timezone.utc).date()
        result = check_notes(args.directory, today)
        print(json.dumps(result, ensure_ascii=False))
        sys.exit(0 if result["ok"] else 1)
    path = Path(os.environ.get("CRONICLE_DATA", Path.home())) / ".cronicle.sqlite3"
    if args.command == "status":
        print(json.dumps(executable_status(path)))
        return
    os.umask(0o077)
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, data TEXT NOT NULL, PRIMARY KEY (kind, id))")
        if args.command == "capture":
            import ambient_persistence
            data = json.loads(sys.stdin.read() if args.json == "-" else args.json)
            require(isinstance(data, dict), "Expected a JSON object.")
            print(json.dumps(ambient_persistence.dispatch(db, args.action, data)))
        elif args.command == "gem":
            data = json.loads(sys.stdin.read() if args.json == "-" else args.json)
            require(isinstance(data, dict), "Expected a JSON object.")
            db.execute("BEGIN" if args.gem_action == "suggest" else "BEGIN IMMEDIATE")
            result = gem_command(db, args.gem_action, data)
            db.commit()
            print(json.dumps(result))
        elif args.command in mutations:
            data = json.loads(args.json)
            require(isinstance(data, dict), "Expected a JSON object.")
            db.execute("BEGIN IMMEDIATE")
            result = mutations[args.command](db, data)
            db.commit()
            print(json.dumps(result))
        elif args.command == "report":
            require(args.kind == "daily" or (args.format == "json" and (args.day is None or args.kind in {"chronicle", "routines"})),
                    "--day works with daily, chronicle and routines; text rendering with daily.")
            require(args.experiment is None or args.kind == "environment", "--experiment works with report environment.")
            require((args.gem is None and args.facet is None) or args.kind == "gems",
                    "--gem and --facet work with report gems.")
            if args.kind == "gems":
                db.execute("BEGIN")
            result = report(db, args)
            if args.format == "text":
                render_daily(result)
            else:
                print(json.dumps(result))
        elif args.command == "export":
            export_handoff(db, args.host)
        elif args.command == "import":
            text = sys.stdin.read() if args.path == "-" else Path(args.path).read_text(encoding="utf-8")
            db.execute("BEGIN IMMEDIATE")
            result = import_handoff(db, text)
            db.commit()
            print(json.dumps(result))
            classified = {(r["kind"], r["id"]) for r in result["conflicts"]}
            if any((r["kind"], r["id"]) not in classified for r in result["mismatches"]):
                sys.exit("Cronicle: import finished but could not verify every item; see the receipt.")
        else:
            handoff(db, args.release)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, AttributeError, OSError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        print(f"Cronicle: {getattr(exc, 'stderr', None) or exc}", file=sys.stderr)
        sys.exit(1)
