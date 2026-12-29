// Local operator tool for native OpenNutrition rows. No Site or diary API calls.
import { createHash, randomUUID } from 'node:crypto';
import { closeSync, constants, fstatSync, fsyncSync, linkSync, lstatSync, mkdirSync, openSync, readFileSync, realpathSync, unlinkSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = fileURLToPath(import.meta.url);
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const must = (ok, message) => { if (!ok) throw new Error(message); };
const sorted = value => Array.isArray(value) ? value.map(sorted) : value && typeof value === 'object'
  ? Object.fromEntries(Object.keys(value).sort().map(key => [key, sorted(value[key])])) : value;
const digest = value => createHash('sha256').update(JSON.stringify(sorted(value))).digest('hex');
const iso = value => typeof value === 'string' && /^\d{4}-\d\d-\d\d$/.test(value)
  && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value;
const unique = values => new Set(values).size === values.length;
const ids = values => Array.isArray(values) && unique(values) && values.every(id => uuid.test(id));

export function validateEvidence(e) {
  must(e && Object.keys(e).sort().join(',') === 'days,owner_id' && uuid.test(e.owner_id)
    && Array.isArray(e.days) && e.days.length > 0, 'Expected a private owner and an explicit list of evidence dates.');
  must(unique(e.days.map(day => day.date)), 'Duplicate date in evidence.');
  for (const day of e.days) {
    must(Object.keys(day).sort().join(',') === 'confirmed_food,date,no_food_consumed,preserve,unconsumed'
      && iso(day.date) && typeof day.no_food_consumed === 'boolean' && ids(day.confirmed_food) && ids(day.preserve) && ids(day.unconsumed)
      && unique([...day.confirmed_food, ...day.preserve, ...day.unconsumed]), 'Invalid or contradictory date evidence.');
  }
}

function protectedDrink(row) {
  return row.meal_slot === 'drinks' || row.source_kind === 'drink' || row.snapshot?.source === 'drink'
    || Boolean(row.snapshot?.cronicle?.drink) || row.equivalent_unit === 'ml'
    || ['ml','l','dl','cl','fl_oz','cup','pint','quart','gallon'].includes(row.unit)
    || row.snapshot?.basisUnit === 'ml';
}

// PostgreSQL retains exact JSONB numeric precision in these text representations.
const unpack = row => ({ ...JSON.parse(row.value), match: row.match, original: row.value });

export function classify(evidence, snapshot) {
  const entries = snapshot.entries.map(unpack);
  const byId = new Map(entries.map(row => [row.id, row]));
  const byDay = new Map(evidence.days.map(day => [day.date, day]));
  const sources = new Map();
  for (const day of evidence.days) {
    for (const id of [...day.confirmed_food, ...day.preserve, ...day.unconsumed]) {
      must(byId.get(id)?.date === day.date, 'An evidence ID is absent or belongs to another date.');
    }
    for (const id of day.confirmed_food) {
      const row = byId.get(id);
      must(!protectedDrink(row), 'Move confirmed beverages to the preserve list.');
      must(!day.no_food_consumed, 'The no-food statement conflicts with a confirmed food.');
      const key = row.match;
      if (!sources.has(key)) sources.set(key, []);
      sources.get(key).push(row);
    }
  }
  const linked = new Set(snapshot.links);
  const findings = [];
  for (const row of entries) {
    const day = byDay.get(row.date);
    const absent = day.unconsumed.includes(row.id);
    if (day.confirmed_food.includes(row.id) || day.preserve.includes(row.id) || protectedDrink(row)) continue;
    if (row.source_kind !== 'copy' && !absent && !day.no_food_consumed) continue;
    const prior = (sources.get(row.match) || []).filter(r => r.date < row.date);
    let reason;
    if (linked.has(row.id) || row.snapshot?.cronicle != null) reason = 'connector_metadata';
    else if (row.source_kind !== 'copy') reason = 'native_origin_unverified';
    else if (!row.created_at || row.created_at !== row.updated_at || row.note || row.import_id || row.ai_analysis_id)
      reason = 'edited_or_attributed';
    else if (prior.length !== 1) reason = 'missing_or_ambiguous_consumed_source';
    else if (!absent && !day.no_food_consumed) reason = 'consumption_unresolved';
    else reason = 'eligible';
    findings.push({ id: row.id, date: row.date, reason, source_ids: prior.map(r => r.id) });
  }
  return findings;
}

async function scopedSnapshot(tx, evidence) {
  await tx("SET LOCAL TIME ZONE 'UTC'");
  const dates = evidence.days.map(day => day.date);
  const args = [evidence.owner_id, JSON.stringify(dates)];
  const where = 'user_id = $1::uuid AND date IN (SELECT jsonb_array_elements_text($2::text::jsonb)::date)';
  const rows = async (table, order) => (await tx(
    'SELECT to_jsonb(t)::text AS value FROM ' + table + ' t WHERE ' + where + ' ORDER BY ' + order, args,
  )).map(r => r.value);
  const entries = (await tx(`SELECT to_jsonb(t)::text AS value,
    (to_jsonb(t) - ARRAY['id','user_id','date','position','source_kind','created_at','updated_at'])::text AS comparable
    FROM diary_entries t WHERE ` + where + ' ORDER BY date, id', args))
    .map(r => ({ value: r.value, match: digest(r.comparable) }));
  const links = (await tx(`SELECT DISTINCT d.id::text AS id FROM diary_entries d
    JOIN cronicle_records r ON r.user_id = d.user_id AND r.entry_ids ? d.id::text
    WHERE d.user_id = $1::uuid AND d.date IN (SELECT jsonb_array_elements_text($2::text::jsonb)::date)
    ORDER BY id`, args)).map(r => r.id);
  const supplements = await rows('supplement_intakes', 'date, id');
  const notes = await rows('day_notes', 'date');
  return { entries, links, supplements, notes };
}

async function shapes(tx, owner) {
  must((await tx('SELECT id FROM users WHERE id=$1::uuid', [owner])).length === 1, 'Owner missing.');
  const [row] = await tx(`SELECT current_database() AS db, current_schema() AS schema,
    (SELECT jsonb_agg(jsonb_build_array(attname, format_type(atttypid,atttypmod), attgenerated, attidentity) ORDER BY attnum)
      FROM pg_attribute WHERE attrelid='diary_entries'::regclass AND attnum > 0 AND NOT attisdropped)::text AS columns,
    EXISTS (SELECT 1 FROM pg_constraint WHERE confrelid='diary_entries'::regclass AND contype='f') AS referenced,
    EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid='diary_entries'::regclass AND NOT tgisinternal AND tgenabled <> 'D') AS triggers,
    to_regclass('nutrition_health_refresh') IS NOT NULL AS refresh`);
  must(!row.referenced && !row.triggers, 'Diary table has additional references or triggers requiring review.');
  must(row.refresh, 'The nutrition Health refresh migration is required for a historical edit.');
  return { database: row.db, schema: row.schema, columns: JSON.parse(row.columns) };
}

function privateStat(s, directory) {
  must((directory ? s.isDirectory() : s.isFile()) && s.uid === process.getuid()
    && (s.mode & 0o077) === 0 && (directory || s.nlink === 1), 'Use an owner-only private path.');
}

function privateDir(path) {
  path = resolve(path);
  must(realpathSync(path) === path && !path.split('/').includes('.git'), 'Unsafe private directory.');
  let parent = path;
  while (true) {
    must(!lstatSync(join(parent, '.git'), { throwIfNoEntry: false }), 'Store private artifacts outside a Git checkout.');
    if (dirname(parent) === parent) break;
    parent = dirname(parent);
  }
  privateStat(lstatSync(path), true);
  return path;
}

function readPrivate(path) {
  privateDir(dirname(path));
  const fd = openSync(path, constants.O_RDONLY | constants.O_NOFOLLOW);
  try { privateStat(fstatSync(fd), false); return JSON.parse(readFileSync(fd, 'utf8')); }
  finally { closeSync(fd); }
}

function persist(dir, name, data) {
  const path = join(dir, name);
  const tmp = join(dir, '.' + randomUUID());
  const fd = openSync(tmp, 'wx', 0o600);
  try { writeFileSync(fd, JSON.stringify(data, null, 2) + '\n'); fsyncSync(fd); }
  finally { closeSync(fd); }
  try { linkSync(tmp, path); }
  finally { unlinkSync(tmp); }
  const dfd = openSync(dir, 'r');
  try { fsyncSync(dfd); } finally { closeSync(dfd); }
}

function auditMarker(dir, name, hash, create = false) {
  const path = join(dir, name);
  if (!lstatSync(path, { throwIfNoEntry: false })) {
    if (!create) return false;
    try { persist(dir, name, { hash }); } catch (e) { if (e.code !== 'EEXIST') throw e; }
  }
  must(readPrivate(path).hash === hash, 'Journal marker differs from plan.');
  return true;
}

export async function scan(db, evidence, dir) {
  validateEvidence(evidence);
  dir = privateDir(dir);
  const backup = await db.transaction('read', async tx => ({
    shape: await shapes(tx, evidence.owner_id), state: await scopedSnapshot(tx, evidence),
  }));
  const findings = classify(evidence, backup.state);
  const plan = { version: 1, binding: db.binding, evidence, backup_hash: digest(backup), findings };
  persist(dir, 'native-backup.json', backup);
  persist(dir, 'native-plan.json', plan);
  return { digest: digest(plan), eligible: findings.filter(f => f.reason === 'eligible').length,
    held: findings.filter(f => f.reason !== 'eligible').length };
}

function expectedStates(backup, plan) {
  const selected = new Set(plan.findings.filter(f => f.reason === 'eligible').map(f => f.id));
  must(selected.size > 0, 'No approved eligible rows.');
  const rows = backup.state.entries.map(unpack).filter(row => selected.has(row.id));
  const after = { ...backup.state, entries: backup.state.entries.filter(row => !selected.has(JSON.parse(row.value).id)) };
  return { before: backup.state, after, rows };
}

export async function execute(db, action, dir, approved) {
  must(['apply','rollback','verify'].includes(action), 'Unknown action.');
  dir = privateDir(dir);
  const plan = readPrivate(join(dir, 'native-plan.json'));
  const backup = readPrivate(join(dir, 'native-backup.json'));
  const hash = digest(plan);
  must(approved === hash && plan.version === 1 && digest(backup) === plan.backup_hash
    && db.binding === plan.binding, 'Plan, operator approval, connection or backup differs.');
  validateEvidence(plan.evidence);
  must(digest(classify(plan.evidence, backup.state)) === digest(plan.findings), 'Evidence no longer reproduces the plan.');
  const { before, after, rows } = expectedStates(backup, plan);
  const user = plan.evidence.owner_id;
  const rollback = action === 'rollback';
  if (action !== 'verify') {
    await db.transaction('write', async tx => {
      // Quiesce writes for the short comparison and mutation, including competing assignments
      // of connector ownership. Scope every data read and change to the approved owner.
      await tx("SET LOCAL lock_timeout = '5s'");
      await tx('LOCK TABLE diary_entries, cronicle_records IN SHARE ROW EXCLUSIVE MODE');
      must(digest(await shapes(tx, user)) === digest(backup.shape), 'Diary schema or database changed.');
      const current = digest(await scopedSnapshot(tx, plan.evidence));
      const original = digest(before), removed = digest(after);
      const receiptKey = 'native-diary-repair:' + hash + ':' + action;
      const receipt = await tx('SELECT status FROM idempotency_keys WHERE user_id=$1::uuid AND key=$2', [user, receiptKey]);
      const committed = receipt.length === 1 || auditMarker(dir, action + '.verified', hash);
      const applyIntent = auditMarker(dir, 'apply.intent', hash);
      const reverseIntent = auditMarker(dir, 'rollback.intent', hash);
      if (rollback) {
        const applied = auditMarker(dir, 'apply.verified', hash) || (await tx(
          'SELECT status FROM idempotency_keys WHERE user_id=$1::uuid AND key=$2',
          [user, 'native-diary-repair:' + hash + ':apply'])).length === 1;
        must(applyIntent && applied, 'No committed apply to roll back.');
        if (current === original && reverseIntent && committed) return;
        must(!committed, 'A recorded rollback no longer matches the current data.');
        must(current === removed, 'Current rows differ from the exact applied state.');
      } else {
        must(!reverseIntent, 'This plan has entered rollback.');
        if (current === removed && applyIntent && committed) return;
        must(!committed, 'A recorded apply no longer matches the current data.');
        must(current === original && !auditMarker(dir, 'apply.verified', hash),
          'Current rows differ from the approved baseline or this plan already finished.');
      }
      auditMarker(dir, action + '.intent', hash, true);
      for (const row of rows) {
        const result = rollback
          ? await tx(`INSERT INTO diary_entries SELECT r.* FROM jsonb_populate_record(NULL::diary_entries, $1::text::jsonb) r
              WHERE r.user_id=$2::uuid AND r.id=$3::uuid RETURNING id`, [row.original, user, row.id])
          : await tx('DELETE FROM diary_entries WHERE user_id=$1::uuid AND id=$2::uuid AND date=$3::date RETURNING id',
              [user, row.id, row.date]);
        must(result.length === 1, 'A selected row could not be changed.');
      }
      for (const date of new Set(rows.map(row => row.date))) {
        await tx(`INSERT INTO nutrition_health_refresh (user_id,date,revision) VALUES ($1::uuid,$2::date,1)
          ON CONFLICT (user_id,date) DO UPDATE SET revision=nutrition_health_refresh.revision+1`, [user,date]);
      }
      await tx('INSERT INTO idempotency_keys (user_id,key,status,response) VALUES ($1::uuid,$2,200,$3::text::jsonb)',
        [user, receiptKey, JSON.stringify({ hash, action })]);
      must(digest(await scopedSnapshot(tx, plan.evidence)) === (rollback ? original : removed),
        'Transactional readback differs from the exact projection.');
    });
  }
  const reversed = auditMarker(dir, 'rollback.intent', hash);
  const target = action === 'verify' ? (reversed ? before : after) : (rollback ? before : after);
  const expect = digest(target);
  await db.transaction('read', async tx => {
    const phase = target === before ? 'rollback' : 'apply';
    must(auditMarker(dir, phase + '.intent', hash), 'No private intent for the requested verification.');
    const recorded = auditMarker(dir, phase + '.verified', hash) || (await tx(
      'SELECT status FROM idempotency_keys WHERE user_id=$1::uuid AND key=$2',
      [user, 'native-diary-repair:' + hash + ':' + phase])).length === 1;
    must(recorded, 'No committed receipt for the requested verification.');
    must(digest(await shapes(tx, user)) === digest(backup.shape)
      && digest(await scopedSnapshot(tx, plan.evidence)) === expect,
      'Fresh readback requires private reconciliation.');
  });
  if (action !== 'verify') auditMarker(dir, action + '.verified', hash, true);
  return { verified: true, affected: rows.length, state: target === before ? 'restored' : 'removed' };
}

async function main() {
  const [action, dirArg, approval, ...extra] = process.argv.slice(2);
  must(dirArg && approval && !extra.length && ['scan','apply','rollback','verify'].includes(action),
    'Usage: node native_diary_repair.mjs scan PRIVATE_JOB_DIR PRIVATE_EVIDENCE_FILE | apply|verify|rollback PRIVATE_JOB_DIR APPROVED_DIGEST');
  const dir = resolve(dirArg);
  if (action === 'scan') {
    privateDir(dirname(dir)); mkdirSync(dir, { mode: 0o700 });
  }
  privateDir(dir);
  const appRoot = process.env.OPENNUTRITION_ROOT, uri = process.env.DATABASE_URL;
  must(appRoot && uri, 'Set OPENNUTRITION_ROOT and DATABASE_URL in the private environment.');
  const url = new URL(uri);
  must(['postgres:', 'postgresql:'].includes(url.protocol), 'Expected a PostgreSQL connection.');
  const postgres = createRequire(join(resolve(appRoot), 'package.json'))('postgres');
  const sql = postgres(uri, { max: 1, onnotice: () => {} });
  const db = {
    // Bind all connection options including socket/service/SSL options without storing credentials.
    binding: digest(uri),
    transaction: (mode, fn) => sql.begin(mode === 'write' ? 'isolation level serializable' : 'isolation level repeatable read read only',
      trx => fn((statement, args = []) => trx.unsafe(statement, args))),
  };
  try {
    const result = action === 'scan' ? await scan(db, readPrivate(resolve(approval)), dir)
      : await execute(db, action, dir, approval);
    console.log(JSON.stringify(result));
  } finally { await sql.end(); }
}

if (process.argv[1] && realpathSync(process.argv[1]) === here) {
  main().catch(error => {
    // PostgreSQL details may contain private row content. Never echo server messages or file paths.
    const expected = error.constructor === Error && !error.code;
    console.error(expected ? error.message : 'Private repair blocked. Check the connection, paths, schema and scoped state.');
    process.exitCode = 1;
  });
}
