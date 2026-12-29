"""Durable admission and delivery of normalized ambient updates to local Cronicle stores."""
import hashlib
import json
import re
import subprocess
import time
from uuid import UUID, uuid4

import ledger as L

CHECKPOINT_FIELDS = {
    "decision": "decision",
    "development": "summary next_step verification repository branch commit model intelligence speed",
}
CHANGE_FIELDS = {
    "packing": "title total packed state", "decision": "subject decision", "task": "title project status due wait priority depends",
    "task-meta": "owner ownership delegation condition condition_state commitment",
    "stock": "action resource_type unit quantity confidence location",
    "readiness": "action intention conditions condition state evidence",
    "measurement": "object dimension source precision value unit revision",
    "activity": "title kind state start end owner task start_source end_source",
    "reminder": "task at message status", "work": "title total expected_minutes currency milestones completed correction",
    "checkpoint": "type subject " + " ".join(CHECKPOINT_FIELDS.values()),
}
KINDS = set(CHANGE_FIELDS)
PENDING = ("queued", "applying", "retry")
SCHEMA = """
CREATE TABLE IF NOT EXISTS capture_policy(mode TEXT NOT NULL);
INSERT INTO capture_policy SELECT 'AUTO' WHERE NOT EXISTS(SELECT 1 FROM capture_policy);
CREATE TABLE IF NOT EXISTS capture_grants(
    id TEXT PRIMARY KEY, session TEXT NOT NULL UNIQUE, expires REAL NOT NULL, kinds TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS capture_ops(
    id TEXT PRIMARY KEY, session TEXT NOT NULL, grant_id TEXT NOT NULL, kind TEXT NOT NULL, target TEXT NOT NULL,
    payload TEXT NOT NULL, fingerprint TEXT NOT NULL, state TEXT NOT NULL, reason TEXT, held_state TEXT,
    proposal_revision INTEGER NOT NULL DEFAULT 1, native_preflight INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0, admitted REAL NOT NULL, finished REAL, revision TEXT);
CREATE TABLE IF NOT EXISTS capture_events(
    session TEXT NOT NULL, event TEXT NOT NULL, item TEXT NOT NULL, op TEXT NOT NULL,
    PRIMARY KEY(session,event,item));
CREATE INDEX IF NOT EXISTS capture_events_by_op ON capture_events(op);
CREATE TABLE IF NOT EXISTS capture_steps(
    op TEXT NOT NULL, step TEXT NOT NULL, occurred REAL NOT NULL, PRIMARY KEY(op,step));
CREATE TABLE IF NOT EXISTS capture_admission_times(op TEXT PRIMARY KEY, seconds REAL NOT NULL);
CREATE TABLE IF NOT EXISTS capture_metrics(name TEXT PRIMARY KEY, count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS capture_ack_counts(allowed INTEGER PRIMARY KEY, count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS capture_checkpoints(
    session TEXT NOT NULL,id TEXT NOT NULL,version INTEGER NOT NULL,op TEXT NOT NULL UNIQUE,
    snapshot TEXT NOT NULL,PRIMARY KEY(session,id,version));
CREATE TABLE IF NOT EXISTS capture_versions(
    kind TEXT NOT NULL,id TEXT NOT NULL,version INTEGER NOT NULL,PRIMARY KEY(kind,id));
CREATE TRIGGER IF NOT EXISTS capture_version_insert AFTER INSERT ON records BEGIN
    INSERT INTO capture_versions VALUES(NEW.kind,NEW.id,1)
    ON CONFLICT(kind,id) DO UPDATE SET version=version+1;
END;
CREATE TRIGGER IF NOT EXISTS capture_version_update AFTER UPDATE ON records BEGIN
    INSERT INTO capture_versions VALUES(NEW.kind,NEW.id,1)
    ON CONFLICT(kind,id) DO UPDATE SET version=version+1;
END;
CREATE INDEX IF NOT EXISTS capture_recovery ON capture_ops(state, admitted);
"""


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def identifier(value):
    L.require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_:.\-]{0,127}", value),
              "Supply a stable ID of up to 128 characters.")
    return value


def policy(db):
    return db.execute("SELECT mode FROM capture_policy").fetchone()[0]


def read(db, kind, key, session=None):
    L.require(kind in KINDS, "Unsupported local destination.")
    L.nonempty(key, "a destination record ID")
    if kind == "checkpoint":
        row = db.execute("SELECT snapshot FROM capture_checkpoints WHERE session=? AND id=? ORDER BY version DESC LIMIT 1",
                         (session, key)).fetchone()
        return json.loads(row[0]) if row else {"record": {}, "revision": 0}
    if kind == "task":
        rows = L.export_tasks(str(UUID(key)))
        record = next((r for r in rows if r["uuid"] == key), {})
        if "depends" in record:
            deps = record["depends"]
            record["depends"] = sorted(deps.split(",") if isinstance(deps, str) else deps)
        revision = digest({k: v for k, v in record.items() if k not in ("id", "urgency")}) if record else 0
    else:
        store = "task" if kind == "task-meta" else kind
        record = L.get(db, store, key)
        version = db.execute("SELECT version FROM capture_versions WHERE kind=? AND id=?", (store, key)).fetchone()
        revision = f"{version[0] if version else 0}-{digest(record)}" if record else 0
    return {"record": record, "revision": revision}


def result(db, op):
    row = db.execute("SELECT o.id,o.kind,o.target,o.state,o.reason,o.attempts,o.revision,o.proposal_revision,s.step "
                     "FROM capture_ops o LEFT JOIN capture_steps s ON s.op=o.id AND s.step='ISSUE_DISMISSED' "
                     "WHERE o.id=?", (op,)).fetchone()
    L.require(row, "Unknown capture operation.")
    keys = ("operation_id", "kind", "record_id", "state", "reason", "attempts", "revision", "proposal_revision")
    receipt = dict(zip(keys, row[:-1])) | {"destination": "Taskwarrior" if row[1] == "task" else "Cronicle SQLite"}
    if row[-1]:
        receipt["issue_resolution"] = "dismissed"
    return receipt


def authorized(db, grant, kind):
    row = db.execute("SELECT kinds FROM capture_grants WHERE id=? AND expires>?", (grant, time.time())).fetchone()
    return row is not None and kind in json.loads(row[0])


def checkpoint_session(db, grant):
    L.require(authorized(db, identifier(grant), "checkpoint"), "Inactive checkpoint grant.")
    return db.execute("SELECT session FROM capture_grants WHERE id=?", (grant,)).fetchone()[0]


def checkpoints(db, session, key=None):
    if key is None:
        rows = db.execute("SELECT snapshot FROM capture_checkpoints WHERE session=? AND (id,version) IN "
                          "(SELECT id,max(version) FROM capture_checkpoints WHERE session=? GROUP BY id) ORDER BY id",
                          (session, session))
    else:
        rows = db.execute("SELECT snapshot FROM capture_checkpoints WHERE session=? AND id=? ORDER BY version",
                          (session, identifier(key)))
    snapshots = [json.loads(row[0]) for row in rows]
    operations = db.execute(
        "SELECT id FROM capture_ops WHERE session=? AND kind='checkpoint' AND (? IS NULL OR target=?) "
        "AND state NOT IN ('verified','dismissed') AND NOT EXISTS "
        "(SELECT 1 FROM capture_steps WHERE op=capture_ops.id AND step='ISSUE_DISMISSED') ORDER BY admitted,id",
        (session, key, key),
    )
    return {"schema_version": 1, "checkpoints": snapshots, "issues": [result(db, op) for (op,) in operations]}


def metric(db, name):
    db.execute("INSERT INTO capture_metrics VALUES(?,1) ON CONFLICT(name) DO UPDATE SET count=count+1", (name,))


def step(db, op, name):
    db.execute("INSERT OR IGNORE INTO capture_steps VALUES(?,?,?)", (op, name, time.time()))


def stop_pending(db, session=None, reason="revoked"):
    sql = ("UPDATE capture_ops SET state='blocked',reason=?,held_state=NULL,payload='{}' "
           "WHERE state IN ('queued','retry','applying','review','provisional','held')")
    if session is None:
        db.execute(sql, (reason,))
    else:
        db.execute(sql + " AND session=?", (reason, session))
    db.execute("UPDATE capture_ops SET payload='{}' WHERE state IN ('failed','conflict') "
               "AND (? IS NULL OR session=?)", (session, session))


def hold_pending(db, grant):
    db.execute("UPDATE capture_ops SET held_state=state,state='held',reason='fresh_authorization_required' "
               "WHERE grant_id=? AND state IN ('queued','retry','applying','review','provisional')", (grant,))


def resume_held(db, grant, session, kinds):
    pending = []
    for op, kind, previous in db.execute(
        "SELECT id,kind,held_state FROM capture_ops WHERE session=? AND state='held' ORDER BY admitted",
        (session,)
    ).fetchall():
        if kind in kinds:
            state = previous
            if previous in PENDING:
                state = "review" if policy(db) == "REVIEW" else "queued"
            db.execute("UPDATE capture_ops SET grant_id=?,state=?,held_state=NULL,reason=NULL WHERE id=?",
                       (grant, state, op))
            if state == "queued":
                pending.append((op,))
    return pending


def recover_operations(db, ops):
    db.commit()
    for (op,) in ops:
        deliver(db, op)
        metric(db, "recovery_" + result(db, op)["state"])
        db.commit()


def proposal_data(kind, key, data):
    certainty = L.choice(data["certainty"], "clear uncertain")
    changes = data["changes"]
    L.require(isinstance(changes, dict) and changes and "id" not in changes, "Supply normalized changed fields.")
    L.fields(changes, CHANGE_FIELDS[kind])
    if kind in ("task", "task-meta"):
        L.require(key == str(UUID(key)), "Use a canonical task UUID.")
    base = data["base_revision"]
    L.require((type(base) is int and base == 0) or isinstance(base, str), "Use a read-back revision.")
    inferred = data.get("inferred_fields", [])
    L.require(isinstance(inferred, list) and all(isinstance(name, str) and name in changes for name in inferred)
              and len(inferred) == len(set(inferred)), "Mark inferred fields by their names in changes.")
    proposal = {"base_revision": base, "changes": changes, "certainty": certainty,
                "reported_fields": sorted(changes.keys() - set(inferred)), "inferred_fields": sorted(inferred)}
    if kind == "checkpoint":
        identifier(key)
        proposal["intent"] = data["turn"]["intent"]
    return proposal


def eligible_checkpoint(data):
    turn = data.get("turn")
    return (isinstance(turn, dict) and turn.get("final") is True and turn.get("addressee") == "cronicle"
            and turn.get("intent") in ("finalize", "advance", "correct") and data.get("certainty") == "clear"
            and not data.get("inferred_fields"))


def admit(db, data):
    allowed = "event_id operation_id grant_id kind record_id base_revision changes certainty inferred_fields item_id"
    L.fields(data, allowed + (" turn" if data["kind"] == "checkpoint" else ""))
    if data["kind"] == "checkpoint":
        L.fields(data["turn"], "final addressee intent")
    grant, event, op = (identifier(data[k]) for k in ("grant_id", "event_id", "operation_id"))
    key = data["record_id"]
    L.nonempty(key, "a destination record ID")
    kind = data["kind"]
    L.require(authorized(db, grant, kind) and policy(db) != "PAUSED", "Capture is inactive or outside grant scope.")
    item = identifier(data.get("item_id", "0"))
    envelope = proposal_data(kind, key, data)
    session = db.execute("SELECT session FROM capture_grants WHERE id=?", (grant,)).fetchone()[0]
    fingerprint = digest([session, kind, key, envelope])
    found = db.execute("SELECT op FROM capture_events WHERE session=? AND event=? AND item=?",
                       (session, event, item)).fetchone()
    original = found[0] if found else op
    previous = db.execute("SELECT fingerprint FROM capture_ops WHERE id=?", (original,)).fetchone()
    if previous:
        L.require(previous[0] == fingerprint and (original == op or not db.execute(
            "SELECT 1 FROM capture_ops WHERE id=?", (op,)).fetchone()), "Callback or operation ID collision.")
        metric(db, "deduplicated_callbacks")
    else:
        state = "queued"
        if envelope["certainty"] != "clear" or envelope["inferred_fields"]:
            state = "provisional"
        elif policy(db) == "REVIEW":
            state = "review"
        db.execute("INSERT INTO capture_ops(id,session,grant_id,kind,target,payload,fingerprint,state,admitted) VALUES(?,?,?,?,?,?,?,?,?)",
                   (op, session, grant, kind, key, encode(envelope), fingerprint, state, time.time()))
        for name in ("CAPTURED", "CLASSIFIED", "AUTHORIZED"):
            step(db, op, name)
        if state == "queued":
            step(db, op, "PENDING")
    db.execute("INSERT OR IGNORE INTO capture_events VALUES(?,?,?,?)", (session, event, item, original))
    return original


def task_expectations(key, changes):
    L.fields(changes, CHANGE_FIELDS["task"])
    expected = {"uuid": str(UUID(key))}
    if "title" in changes:
        expected["description"] = L.nonempty(changes["title"], "a task title")
    if "project" in changes:
        expected["project"] = L.nonempty(changes["project"], "a project")
    if "status" in changes:
        expected["status"] = L.choice(changes["status"], "completed")
    for name in ("due", "wait"):
        if name in changes:
            expected[name] = L.tw_time(changes[name])
    if "priority" in changes:
        expected["priority"] = L.choice(changes["priority"], "H M L")
    if "depends" in changes:
        deps = changes["depends"]
        L.require(isinstance(deps, list) and deps and len(set(deps)) == len(deps), "Use distinct dependency UUIDs.")
        expected["depends"] = sorted(str(UUID(dep)) for dep in deps)
        L.require(key not in expected["depends"], "A task cannot depend on itself.")
    return expected


def matches(record, expected):
    return all(k in record and encode(record[k]) == encode(v) for k, v in expected.items())


def append_checkpoint(db, op, session, key, before, envelope):
    previous = before["record"]
    changes = envelope["changes"]
    record = previous | changes | {"id": key}
    intent = envelope["intent"]
    version = before.get("version", 0) + 1
    L.require("type" in record and "subject" in record, "Supply the checkpoint type and subject.")
    kind = L.choice(record["type"], "decision development")
    L.fields(record, "id type subject " + CHECKPOINT_FIELDS[kind])
    required = "decision" if kind == "decision" else "summary"
    L.nonempty(record["subject"], "the checkpoint subject")
    L.require(required in record, "Supply the checkpoint content.")
    L.nonempty(record[required], f"the checkpoint {required}")
    for field in CHECKPOINT_FIELDS[kind].split():
        if record.get(field) is not None:
            L.nonempty(record[field], field)
    L.require((intent == "finalize") == (not previous), "Use a new checkpoint ID or update an existing checkpoint.")
    L.require(not previous or (kind == previous["type"] and record != previous),
              "A checkpoint update needs changed fields and the original checkpoint type.")
    L.require(intent != "advance" or kind == "development", "A decision update must be a correction.")
    event, item = db.execute("SELECT event,item FROM capture_events WHERE op=? ORDER BY rowid LIMIT 1", (op,)).fetchone()
    source = envelope.get("source_turn", {"event_id": event, "item_id": item})
    snapshot = {
        "schema_version": 1, "record": record, "version": version, "revision": f"{version}-{digest([session, record])}",
        "base_revision": before["revision"],
        "changed_fields": sorted(field for field in changes if field not in previous or previous[field] != changes[field]),
        "source": source | {"operation_id": op, "intent": intent},
        "recorded_at": L.timestamp(),
    }
    db.execute("INSERT INTO capture_checkpoints VALUES(?,?,?,?,?)", (session, key, version, op, encode(snapshot)))
    return snapshot


def apply_local(db, op, kind, key, changes, before):
    data = changes | {"id": key}
    expected = data.copy()
    if kind in {"packing", "decision"}:
        L.capture_record(db, kind, data)
    elif kind == "activity":
        L.activity(db, data)
    elif kind == "measurement":
        L.measurement(db, data)
    elif kind == "task-meta":
        if "commitment" in changes:
            expected["commitment"] = before.get("commitment", {"state": "tentative"}) | changes["commitment"]
        L.task_metadata(db, data)
    elif kind == "work":
        expected.pop("correction", None)
        L.work(db, data)
    elif kind == "reminder":
        L.fields(changes, "task at message status")
        L.require(changes.get("status") == "pending", "Only local pending reminders are supported.")
        L.reminder(db, data)
    elif kind == "stock":
        L.fields(changes, "action resource_type unit quantity confidence location")
        L.choice(data["action"], "observe correction")
        expected.pop("action")
        expected["quantity"] = L.stock_quantity(data["quantity"])
        expected["confidence"] = data.get("confidence", "reported")
        L.stock(db, data | {"event_id": op})
    elif kind == "readiness":
        L.readiness(db, data)
        expected = {"id": key}
        stored = L.get(db, kind, key)
        if data["action"] == "plan":
            expected["intention"] = data["intention"].strip()
            definitions = [{k: c[k] for k in ("id", "title", "level")} for c in stored["conditions"]]
            L.require(definitions == data["conditions"], "Readiness definition read-back mismatch.")
        elif data["action"] == "assess":
            cond = next((c for c in stored["conditions"] if c["id"] == data["condition"]), {})
            L.require(cond.get("state") == data["state"] and cond.get("evidence") == data.get("evidence"),
                      "Readiness assessment read-back mismatch.")
        else:
            L.require(stored.get("begun_at"), "Readiness start read-back mismatch.")
    else:
        raise ValueError("Unsupported local write.")
    return expected


def deliver(db, op):
    # Admission is durable before any side effect. An interrupted Taskwarrior command
    # can complete outside SQLite; its stable UUID and intended fields reconcile it.
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT grant_id,kind,target,payload,state,native_preflight,proposal_revision,session FROM capture_ops WHERE id=?", (op,)).fetchone()
    grant, kind, key, raw, state, native_preflight, proposal_revision, session = row
    if state not in PENDING:
        db.commit()
        return
    if not authorized(db, grant, kind) or policy(db) == "PAUSED":
        hold_pending(db, grant)
        db.commit()
        return
    envelope = json.loads(raw)
    if kind == "task" and not native_preflight:
        try:
            current = read(db, kind, key)
        except (OSError, subprocess.SubprocessError):
            db.execute("UPDATE capture_ops SET state='retry',reason='destination_unavailable',attempts=attempts+1 WHERE id=?", (op,))
            db.commit()
            return
        if current["revision"] != envelope["base_revision"]:
            db.execute("UPDATE capture_ops SET state='conflict',reason='base_revision_changed' WHERE id=?", (op,))
            db.commit()
            return
        db.execute("UPDATE capture_ops SET native_preflight=1 WHERE id=?", (op,))
    db.execute("UPDATE capture_ops SET state='applying',attempts=attempts+1 WHERE id=?", (op,))
    db.commit()
    db.execute("BEGIN IMMEDIATE")
    # Serialize mode changes and revoke with the actual destination write.
    current = db.execute("SELECT state,grant_id,payload,proposal_revision FROM capture_ops WHERE id=?", (op,)).fetchone()
    if current != ("applying", grant, raw, proposal_revision):
        db.commit()
        return
    if not authorized(db, grant, kind) or policy(db) == "PAUSED":
        hold_pending(db, grant)
        db.commit()
        return
    changes = envelope["changes"]
    db.execute("SAVEPOINT domain_write")
    try:
        before = read(db, kind, key, session)
        expected = task_expectations(key, changes) if kind == "task" else {}
        checkpoint = None
        if kind == "task" and envelope["base_revision"] == 0:
            L.require("title" in changes and "status" not in changes, "Task creation needs a title and pending state.")
            expected["status"] = "pending"
        if before["revision"] != envelope["base_revision"]:
            if kind != "task" or not native_preflight or not matches(before["record"], expected):
                db.execute("UPDATE capture_ops SET state='conflict',reason='base_revision_changed' WHERE id=?", (op,))
                db.commit()
                return
        elif kind == "task":
            changes = changes | {k: expected[k] for k in ("due", "wait", "depends") if k in expected}
            for dep in changes.get("depends", []):
                L.require(L.export_tasks(dep), "Unknown dependency UUID.")
            if before["record"]:
                L.upsert_task(changes | {"id": key})
            else:
                L.upsert_task(changes | {"create_id": key})
        elif kind == "checkpoint":
            checkpoint = append_checkpoint(db, op, session, key, before, envelope)
            expected = changes | {"id": key}
        else:
            expected = apply_local(db, op, kind, key, changes, before["record"])
        step(db, op, "WRITTEN")
        after = read(db, kind, key, session)
        L.require(matches(after["record"], expected), "Changed-field read-back mismatch.")
        L.require(checkpoint is None or after == checkpoint, "Checkpoint read-back mismatch.")
        step(db, op, "VERIFIED")
        step(db, op, "COMMITTED")
        db.execute("UPDATE capture_ops SET state='verified',reason=NULL,finished=?,revision=? WHERE id=?",
                   (time.time(), after["revision"], op))
    except (ValueError, KeyError, TypeError, AttributeError):
        db.execute("ROLLBACK TO domain_write")
        db.execute("UPDATE capture_ops SET state='failed',reason='invalid_or_readback_mismatch' WHERE id=?", (op,))
    except (OSError, subprocess.SubprocessError):
        db.execute("ROLLBACK TO domain_write")
        db.execute("UPDATE capture_ops SET state='retry',reason='destination_unavailable' WHERE id=?", (op,))
    db.commit()


def dispatch(db, action, data):
    started = time.monotonic()
    db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nCOMMIT;")
    db.execute("BEGIN IMMEDIATE")
    if action == "policy":
        L.fields(data, "mode")
        if "mode" in data:
            mode = L.choice(data["mode"], "AUTO REVIEW PAUSED")
            db.execute("UPDATE capture_policy SET mode=?", (mode,))
            if mode == "PAUSED":
                stop_pending(db, reason="paused")
                db.execute("DELETE FROM capture_grants")
            elif mode == "REVIEW":
                db.execute("UPDATE capture_ops SET state='review' WHERE state IN ('queued','retry','applying')")
                db.execute("UPDATE capture_ops SET held_state='review' WHERE state='held' AND held_state IN ('queued','retry','applying')")
        value = {"mode": policy(db)}
    elif action == "authorize":
        L.fields(data, "session_id ttl_seconds kinds")
        session = identifier(data["session_id"])
        ttl = data["ttl_seconds"]
        kinds = data["kinds"]
        L.require(type(ttl) is int and 0 < ttl <= 3600, "Choose a session lifetime of 1 to 3600 seconds.")
        L.require(policy(db) != "PAUSED" and isinstance(kinds, list) and kinds and set(kinds) <= KINDS,
                  "Choose active, supported destination kinds.")
        old = db.execute("SELECT id FROM capture_grants WHERE session=?", (session,)).fetchone()
        if old:
            hold_pending(db, old[0])
        grant = str(uuid4())
        expires = time.time() + ttl
        db.execute("INSERT OR REPLACE INTO capture_grants VALUES(?,?,?,?)", (grant, session, expires, encode(kinds)))
        recover_operations(db, resume_held(db, grant, session, kinds))
        value = {"session_id": session, "grant_id": grant, "expires_at_unix": expires, "kinds": kinds}
    elif action == "end":
        L.fields(data, "session_id grant_id")
        session = identifier(data["session_id"])
        L.require("grant_id" in data, "Session end requires the issuing grant_id.")
        grant = identifier(data["grant_id"])
        if db.execute("SELECT 1 FROM capture_grants WHERE session=? AND id=?", (session, grant)).fetchone():
            hold_pending(db, grant)
            db.execute("DELETE FROM capture_grants WHERE id=?", (grant,))
        value = {"session_active": db.execute(
            "SELECT 1 FROM capture_grants WHERE session=? AND expires>?", (session, time.time())).fetchone() is not None}
    elif action == "revoke":
        L.fields(data, "session_id")
        session = identifier(data["session_id"])
        stop_pending(db, session)
        db.execute("DELETE FROM capture_grants WHERE session=?", (session,))
        value = {"authorized": False}
    elif action in ("status", "recover"):
        L.fields(data, "")
        for (grant,) in db.execute("SELECT id FROM capture_grants WHERE expires<=?", (time.time(),)).fetchall():
            hold_pending(db, grant)
        ops = db.execute("SELECT id FROM capture_ops WHERE state IN ('queued','applying','retry') ORDER BY admitted").fetchall()
        recover_operations(db, ops)
        counts = dict(db.execute("SELECT state,count(*) FROM capture_ops GROUP BY state"))
        attempts, elapsed = db.execute("SELECT coalesce(sum(attempts),0),avg(finished-admitted) FROM capture_ops").fetchone()
        metrics = dict(db.execute("SELECT name,count FROM capture_metrics"))
        admission_latency = db.execute("SELECT avg(seconds) FROM capture_admission_times").fetchone()[0]
        ack = dict(db.execute("SELECT allowed,count FROM capture_ack_counts"))
        return {"mode": policy(db), "active_grants": db.execute("SELECT count(*) FROM capture_grants WHERE expires>?", (time.time(),)).fetchone()[0],
                "eligible_operations": sum(counts.values()),
                "deduplicated_callbacks": metrics.get("deduplicated_callbacks", 0),
                "recovery_outcomes": {k[9:]: v for k, v in metrics.items() if k.startswith("recovery_")},
                "mean_admission_seconds": admission_latency,
                "states": counts, "attempts": attempts, "mean_verified_seconds": elapsed,
                "acknowledgments_allowed": ack.get(1, 0), "unverified_acknowledgments_prevented": ack.get(0, 0),
                "host_false_save_acknowledgments": None}
    elif action == "read":
        kind = data["kind"]
        L.fields(data, "kind record_id grant_id" if kind == "checkpoint" else "kind record_id")
        session = checkpoint_session(db, data["grant_id"]) if kind == "checkpoint" else None
        value = read(db, kind, data["record_id"], session)
    elif action == "checkpoints":
        L.fields(data, "grant_id record_id")
        value = checkpoints(db, checkpoint_session(db, data["grant_id"]), data.get("record_id"))
    elif action == "ack":
        op = identifier(data["operation_id"])
        receipt = result(db, op)
        session = None
        if receipt["kind"] == "checkpoint":
            L.fields(data, "operation_id grant_id")
            session = checkpoint_session(db, data["grant_id"])
            L.require(db.execute("SELECT 1 FROM capture_ops WHERE id=? AND session=?", (op, session)).fetchone(),
                      "Inactive checkpoint grant.")
        else:
            L.fields(data, "operation_id")
        allowed = receipt["state"] == "verified" and receipt["revision"] == read(
            db, receipt["kind"], receipt["record_id"], session)["revision"]
        db.execute("INSERT INTO capture_ack_counts VALUES(?,1) ON CONFLICT(allowed) DO UPDATE SET count=count+1",
                   (int(allowed),))
        value = receipt | {"may_acknowledge_saved": allowed}
    elif action == "inspect":
        L.fields(data, "operation_id grant_id")
        op = identifier(data["operation_id"])
        value = result(db, op)
        value["steps"] = [r[0] for r in db.execute("SELECT step FROM capture_steps WHERE op=? ORDER BY rowid", (op,))]
        if value["kind"] == "checkpoint":
            L.require("grant_id" in data, "Inactive checkpoint grant.")
        if "grant_id" in data:
            grant = identifier(data["grant_id"])
            row = db.execute("SELECT o.payload FROM capture_ops o JOIN capture_grants g ON o.session=g.session "
                             "WHERE o.id=? AND g.id=?", (op, grant)).fetchone()
            L.require(row and authorized(db, grant, value["kind"]), "Inactive grant.")
            value["proposal"] = json.loads(row[0])
    elif action == "revise":
        op = identifier(data["operation_id"])
        current = result(db, op)
        checkpoint = current["kind"] == "checkpoint"
        allowed = "operation_id grant_id proposal_revision changes certainty inferred_fields"
        L.fields(data, allowed + (" event_id item_id turn" if checkpoint else ""))
        grant, raw = db.execute("SELECT grant_id,payload FROM capture_ops WHERE id=?", (op,)).fetchone()
        L.require(grant == data["grant_id"] and authorized(db, grant, current["kind"])
                  and current["state"] in ("review", "provisional") and policy(db) != "PAUSED",
                  "Only active pending proposals can be revised.")
        revision = data["proposal_revision"]
        L.require(type(revision) is int and revision > 0, "Supply the displayed proposal revision.")
        old = json.loads(raw)
        changed = proposal_data(current["kind"], current["record_id"], data | {
            "base_revision": old["base_revision"], "turn": {"intent": old.get("intent")},
        })
        if checkpoint:
            L.require(eligible_checkpoint(data) and data["turn"]["intent"] == old["intent"],
                      "A revised checkpoint needs a finalized, directed source turn with the original intent.")
            L.fields(data["turn"], "final addressee intent")
            changed["changes"] = old["changes"] | changed["changes"]
            changed["reported_fields"] = sorted(changed["changes"])
            changed["source_turn"] = {"event_id": identifier(data["event_id"]),
                                      "item_id": identifier(data.get("item_id", "0"))}
        if old != changed:
            L.require(revision == current["proposal_revision"], "Proposal revision changed; inspect again.")
            if checkpoint:
                source = changed["source_turn"]
                reserved = db.execute("INSERT OR IGNORE INTO capture_events VALUES(?,?,?,?)",
                                      (checkpoint_session(db, grant), source["event_id"], source["item_id"], op))
                L.require(reserved.rowcount == 1, "Source turn already used.")
            state = "provisional" if changed["certainty"] != "clear" or changed["inferred_fields"] else "review"
            db.execute("UPDATE capture_ops SET payload=?, state=?, native_preflight=0, proposal_revision=proposal_revision+1 WHERE id=?",
                       (encode(changed), state, op))
        else:
            L.require(revision in (current["proposal_revision"], current["proposal_revision"] - 1),
                      "Proposal revision changed; inspect again.")
        value = result(db, op)
    elif action in ("queue", "issues"):
        L.fields(data, "grant_id")
        grant = identifier(data["grant_id"])
        active = db.execute("SELECT session,kinds FROM capture_grants WHERE id=? AND expires>?",
                            (grant, time.time())).fetchone()
        L.require(active, "Inactive grant.")
        session, kinds = active[0], json.loads(active[1])
        value = []
        for op, kind, state in db.execute(
            "SELECT id,kind,state FROM capture_ops WHERE session=? AND NOT EXISTS "
            "(SELECT 1 FROM capture_steps WHERE op=capture_ops.id AND step='ISSUE_DISMISSED') ORDER BY admitted", (session,)
        ):
            if kind in kinds and state not in ("verified", "dismissed") and (action == "issues" or state in ("review", "provisional")):
                value.append(result(db, op))
    elif action == "submit":
        if data.get("kind") == "checkpoint" and not eligible_checkpoint(data):
            db.commit()
            return {"state": "ignored", "speech": "silent"}
        op = admit(db, data)
        db.commit()
        db.execute("INSERT OR IGNORE INTO capture_admission_times VALUES(?,?)", (op, time.monotonic() - started))
        db.commit()
        deliver(db, op)
        return result(db, op)
    else:
        L.require(action in ("approve", "dismiss"), "Unknown capture action.")
        L.fields(data, "operation_id grant_id proposal_revision")
        op = identifier(data["operation_id"])
        grant = identifier(data["grant_id"])
        row = db.execute("SELECT o.grant_id,o.kind,o.state FROM capture_ops o JOIN capture_grants g ON g.session=o.session "
                         "WHERE o.id=? AND g.id=?", (op, grant)).fetchone()
        L.require(row and authorized(db, grant, row[1]) and policy(db) != "PAUSED", "Inactive grant.")
        issuing_grant, _, state = row
        close_issue = action == "dismiss" and state in ("failed", "conflict", "blocked")
        L.require(close_issue or issuing_grant == grant, "Inactive grant.")
        revision = result(db, op)["proposal_revision"]
        supplied = data.get("proposal_revision", 1)
        L.require(type(supplied) is int and supplied == revision, "Proposal revision changed; inspect again.")
        desired = "queued" if action == "approve" else "dismissed"
        if close_issue:
            db.execute("UPDATE capture_ops SET payload='{}' WHERE id=?", (op,))
            step(db, op, "ISSUE_DISMISSED")
        elif state in ("review", "provisional"):
            if action == "approve":
                step(db, op, "PENDING")
                db.execute("UPDATE capture_ops SET state=? WHERE id=?", (desired, op))
            else:
                db.execute("UPDATE capture_ops SET state=?,payload='{}' WHERE id=?", (desired, op))
        else:
            L.require(state in (("verified", "queued", "retry") if action == "approve" else ("dismissed",)), "Proposal already closed.")
        db.commit()
        deliver(db, op)
        return result(db, op)
    db.commit()
    return value
