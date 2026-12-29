import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { createRequire } from 'node:module';
import { randomUUID } from 'node:crypto';
import { scan, execute } from './native_diary_repair.mjs';

const appRoot = resolve(process.env.OPENNUTRITION_ROOT || '.');
const requireApp = createRequire(join(appRoot, 'package.json'));
const { PGlite } = requireApp('@electric-sql/pglite');
const D1 = '2024-01-10', D2 = '2024-01-11', D3 = '2024-01-12', D4 = '2024-01-13';
const day = (date, overrides = {}) => ({ date, confirmed_food: [], preserve: [], unconsumed: [], no_food_consumed: false, ...overrides });

test('private multi-day repair, drift protection, interrupted apply, idempotent rollback and fresh verification', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'native-repair-test-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const { pg_trgm } = requireApp('@electric-sql/pglite/contrib/pg_trgm');
  const migrations = join(appRoot, 'drizzle');
  const pg = new PGlite({ extensions: { pg_trgm } });
  t.after(() => pg.close());
  const { entries: journal } = JSON.parse(readFileSync(join(migrations, 'meta/_journal.json')));
  for (const { tag } of journal) {
    await pg.exec(readFileSync(join(migrations, tag + '.sql'), 'utf8'));
  }
  const owner = randomUUID(), other = randomUUID();
  await pg.query("INSERT INTO users (id,email,password_hash,display_name,settings) VALUES ($1,'a@example.test','synthetic','A','{}'),($2,'b@example.test','synthetic','B','{}')", [owner,other]);
  const insert = async (date, kind, extra = {}) => {
    const row = { id: randomUUID(), user_id: owner, date, source_kind: kind, name: 'Sample food', amount: 45,
      unit: 'g', meal_slot: 'lunch', position: 0, snapshot: {}, nutrients: { energy: 80 }, ...extra };
    const cols = Object.keys(row);
    await pg.query('INSERT INTO diary_entries (' + cols.join(',') + ') VALUES (' + cols.map((_,i) => '$' + (i+1)).join(',') + ')', Object.values(row));
    return row.id;
  };
  const previous = await insert(D1, 'search');
  const copy = await insert(D2, 'copy');
  // A PostgreSQL JSONB number can exceed JavaScript's exact integer range.
  await pg.query(`UPDATE diary_entries SET snapshot='{"measurement":9007199254740993}'::jsonb WHERE id IN ($1,$2)`, [previous,copy]);
  const drink1 = await insert(D2, 'drink', { meal_slot: 'drinks', unit: 'ml' });
  const drink2 = await insert(D2, 'copy', { meal_slot: 'drinks', unit: 'ml' });
  const linked = await insert(D2, 'copy');
  await pg.query("INSERT INTO cronicle_records (user_id,record_id,revision,entry_ids,fingerprint) VALUES ($1,$2,1,$3::jsonb,'fixture')", [owner,randomUUID(),JSON.stringify([linked])]);
  const corrected = await insert(D2, 'copy', { updated_at: '2024-08-20T02:00:00.000Z' });
  const unknown = await insert(D2, 'recent');
  const conflict = await insert(D3, 'copy');
  const protectedByOwner = await insert(D3, 'copy');
  const later = await insert(D3, 'copy');
  await pg.query(`UPDATE diary_entries SET snapshot='{"measurement":9007199254740993}'::jsonb WHERE id IN ($1,$2,$3)`, [conflict,protectedByOwner,later]);
  const otherRow = await insert(D2, 'copy', { user_id: other });
  await pg.query('INSERT INTO day_notes (user_id,date,text) VALUES ($1,$2,$3)', [owner,D4,'A future meal is planned']);
  await pg.query("INSERT INTO supplement_intakes (id,user_id,date,nutrients,snapshot,servings) VALUES ($1,$2,$3,$4::jsonb,'{}',1)", [randomUUID(),owner,D2,'{"calcium":20}']);
  const evidence = { owner_id: owner, days: [
    day(D1, { confirmed_food:[previous] }), day(D2, { no_food_consumed:true, preserve:[drink1,drink2] }),
    day(D3, { unconsumed:[later], preserve:[protectedByOwner] }), day(D4),
  ] };
  const db = {
    binding: 'synthetic',
    transaction: (_mode, fn) => pg.transaction(trx => fn(async (query, args = []) => (await trx.query(query,args)).rows)),
  };
  const entries = async () => (await pg.query('SELECT to_jsonb(d)::text AS v FROM diary_entries d ORDER BY id')).rows;
  const revisions = async () => (await pg.query('SELECT date::text,revision FROM nutrition_health_refresh ORDER BY date')).rows;
  const start = await entries();
  const plan = await scan(db, evidence, dir);
  assert.equal(plan.eligible, 2);
  assert.deepEqual(await entries(), start);
  const findings = JSON.parse(readFileSync(join(dir,'native-plan.json'))).findings;
  const reason = id => findings.find(f => f.id === id)?.reason;
  assert.equal(reason(linked), 'connector_metadata');
  assert.equal(reason(corrected), 'edited_or_attributed');
  assert.equal(reason(unknown), 'native_origin_unverified');
  assert.equal(reason(conflict), 'consumption_unresolved');
  assert.equal(reason(protectedByOwner), undefined);
  assert.equal(reason(otherRow), undefined);
  assert.equal(reason(copy), 'eligible');
  assert.equal(reason(later), 'eligible');
  await assert.rejects(execute(db,'rollback',dir,plan.digest), /No committed apply/);
  await assert.rejects(execute(db,'apply',dir,'incorrect'), /approval/);
  const drift = await insert(D2, 'custom');
  await assert.rejects(execute(db,'apply',dir,plan.digest), /baseline/);
  await pg.query('DELETE FROM diary_entries WHERE id=$1',[drift]);
  let deletes = 0;
  const failedBatch = { ...db, transaction: (mode, fn) => db.transaction(mode, tx =>
    fn((q, args) => {
      if (q.startsWith('DELETE FROM diary_entries') && ++deletes === 2) throw Error('synthetic second-row failure');
      return tx(q, args);
    })) };
  await assert.rejects(execute(failedBatch,'apply',dir,plan.digest), /second-row failure/);
  assert.deepEqual(await entries(), start);
  assert.deepEqual(await revisions(), []);
  await assert.rejects(execute(db,'verify',dir,plan.digest), /No committed receipt/);
  const interrupted = { ...db, transaction: async (mode, fn) => {
    const result = await db.transaction(mode, fn);
    if (mode === 'write') throw Error('synthetic lost connection after commit');
    return result;
  } };
  await assert.rejects(execute(interrupted,'apply',dir,plan.digest), /lost connection/);
  await execute(db,'apply',dir,plan.digest);
  assert.equal((await execute(db,'verify',dir,plan.digest)).state, 'removed');
  assert.deepEqual(await entries(), start.filter(r => ![copy,later].includes(JSON.parse(r.v).id)));
  assert.deepEqual(await revisions(), [{date:D2,revision:1},{date:D3,revision:1}]);
  await execute(db,'apply',dir,plan.digest);
  assert.equal((await revisions())[0].revision,1);
  await pg.query('UPDATE diary_entries SET note=$1 WHERE id=$2',['later correction',protectedByOwner]);
  await assert.rejects(execute(db,'rollback',dir,plan.digest), /exact applied state/);
  await pg.query('UPDATE diary_entries SET note=NULL WHERE id=$1',[protectedByOwner]);
  await assert.rejects(execute(interrupted,'rollback',dir,plan.digest), /lost connection/);
  await execute(db,'rollback',dir,plan.digest);
  assert.equal((await execute(db,'verify',dir,plan.digest)).state, 'restored');
  assert.deepEqual(await entries(), start);
  assert.deepEqual(await revisions(), [{date:D2,revision:2},{date:D3,revision:2}]);
  await assert.rejects(execute(db,'apply',dir,plan.digest), /entered rollback/);
});
