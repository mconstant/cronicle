import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { bridgeFetch } from './bridge.mjs';
import { fixture } from './queue-fixture.mjs';

const tools = [
  'search_foods',
  'log_meal',
  'log_beverage',
  'get_nutrition_status',
  'get_nutrition_day',
  'revise_entry',
  'remove_entry'
];
const item = {
  snapshot: { name: 'Synthetic serving', basis: 'serving', nutrients: { energy: 100 } },
  amount: 0.5,
  unit: 'serving',
  confidence: 'medium',
  reported: 'half',
  assumptions: 'equal split',
  provenance: 'fixture label'
};
function nutritionFixture() {
  const f = fixture();
  f.sql.exec(readFileSync(new URL('./drizzle/0001_nutrition_jobs.sql', import.meta.url), 'utf8'));
  f.sql.exec(readFileSync(new URL('./drizzle/0002_repair_jobs.sql', import.meta.url), 'utf8'));
  f.env.NUTRITION_TOOLS = tools.join(',');
  f.env.NUTRITION_POLLER_TOKEN = 'nutrition-fixture';
  const headers = { ...f.poller, 'x-cronicle-poller': 'nutrition-fixture' };
  const args = {
    request_id: crypto.randomUUID(),
    record_id: crypto.randomUUID(),
    diary_date: '2026-11-01',
    meal_slot: 'lunch',
    items: [item]
  };
  return {
    ...f,
    args,
    headers,
    claimNutrition: async () => (await (await f.post('/worker/nutrition/claim', {}, headers)).json()).job,
    ackNutrition: (job, outcome, extra = {}) =>
      f.post(
        '/worker/nutrition/ack',
        {
          request_id: job.request_id,
          lease_id: job.lease_id,
          phase: job.state,
          operation: job.operation,
          outcome,
          ...extra
        },
        headers
      ),
    lookup: async (id = args.request_id) =>
      (await f.call('get_nutrition_status', { request_id: id })).structuredContent
  };
}
test('only the owner can open the read-only tool check', async () => {
  const f = nutritionFixture();
  const page = (headers, method = 'GET') =>
    bridgeFetch(new Request('https://fixture.test/tool-check', { headers, method }), f.env);
  f.env.DB = {}; // Rendering and tool discovery must work without reading the queue.
  for (const headers of [{}, f.poller, { 'oai-authenticated-user-id': 'other' }])
    assert.equal((await page(headers)).status, 403);
  assert.equal((await page(f.owner, 'POST')).status, 405);
  const response = await page(f.owner);
  assert.equal(response.status, 200);
  assert.match(response.headers.get('cache-control'), /no-store/);
  const html = await response.text();
  const nonce = html.match(/<script nonce="([^"]+)">/)[1];
  assert.ok(response.headers.get('content-security-policy').includes(`script-src 'nonce-${nonce}'`));
  assert.match(html, /method: 'tools\/list'/);
  assert.doesNotMatch(html, /tools\/call/);
  assert.equal((await f.rpc('tools/list', {})).result.tools.length, 9);
});
test('credentials and explicit tool grants isolate water, nutrition and day reads', async () => {
  const f = nutritionFixture();
  assert.equal((await f.post('/worker/nutrition/claim', {}, f.poller)).status, 403);
  assert.equal((await f.post('/worker/claim', {}, f.headers)).status, 403);
  assert.equal((await f.post('/worker/nutrition/claim', {}, { ...f.headers, ...f.owner })).status, 403);
  assert.deepEqual((await f.rpc('tools/list', {})).result.tools.map((t) => t.name).slice(2), tools);
  f.env.NUTRITION_TOOLS = 'get_nutrition_status';
  for (const op of tools.filter((x) => x !== 'get_nutrition_status'))
    assert.equal((await f.call(op, f.args)).isError, true);
  assert.equal((await f.lookup()).state, 'unknown');
  f.env.NUTRITION_POLLER_TOKEN = f.env.WATER_POLLER_TOKEN;
  assert.equal((await f.rpc('tools/list', {})).result.tools.length, 2);
});
test('meal replay, lease fencing and verified receipt survive lost acknowledgments', async () => {
  const f = nutritionFixture();
  const reversed = Object.fromEntries(Object.entries(f.args).reverse());
  for (const a of [f.args, reversed])
    assert.equal((await f.call('log_meal', a)).structuredContent.state, 'queued');
  assert.equal((await f.call('log_meal', { ...f.args, meal_slot: 'dinner' })).isError, true);
  const first = await f.claimNutrition();
  assert.equal(await f.claimNutrition(), null);
  f.advance(61000);
  const retry = await f.claimNutrition();
  assert.deepEqual(retry.payload, first.payload);
  assert.equal((await f.ackNutrition(first, 'diary_recorded', { revision: 1 })).status, 409);
  assert.equal((await f.ackNutrition(retry, 'read_back_verified', { revision: 1 })).status, 400);
  assert.equal((await f.ackNutrition(retry, 'diary_recorded', { revision: 1 })).status, 200);
  assert.equal((await f.lookup()).state, 'diary_recorded');
  const verify = await f.claimNutrition();
  assert.equal(verify.state, 'diary_recorded');
  assert.equal((await f.ackNutrition(verify, 'read_back_verified', { revision: 1 })).status, 200);
  assert.equal((await f.lookup()).healthkit, 'unverified');
  assert.equal((await f.lookup()).state, 'read_back_verified');
  assert.equal(f.sql.prepare('SELECT payload FROM nutrition_jobs').get().payload, null);
});
test('read results need the original grant and expire, and a disabled operation cannot be claimed', async () => {
  const f = nutritionFixture();
  const args = { request_id: crypto.randomUUID(), diary_date: f.args.diary_date };
  await f.call('get_nutrition_day', args);
  f.env.NUTRITION_TOOLS = 'get_nutrition_status';
  assert.equal(await f.claimNutrition(), null);
  f.env.NUTRITION_TOOLS = tools.join(',');
  const job = await f.claimNutrition();
  const result = { diary_date: args.diary_date, items: [] };
  assert.equal((await f.ackNutrition(job, 'read_back_verified', { result })).status, 200);
  assert.deepEqual((await f.lookup(args.request_id)).result, result);
  f.env.NUTRITION_TOOLS = 'get_nutrition_status';
  assert.equal((await f.lookup(args.request_id)).state, 'unknown');
  f.env.NUTRITION_TOOLS = tools.join(',');
  f.advance(901000);
  assert.equal((await f.lookup(args.request_id)).state, 'result_expired');
  assert.equal(f.sql.prepare('SELECT result FROM nutrition_jobs').get().result, null);
});
test('consumption and local dates are checked before queuing', async () => {
  const f = nutritionFixture();
  f.advance(-2 * 3600000);
  assert.equal((await f.call('log_meal', f.args)).isError, true);
  f.env.NUTRITION_TIMEZONE = 'UTC';
  assert.equal((await f.call('log_meal', f.args)).structuredContent.state, 'queued');
  for (const change of [
    { diary_date: '2026-02-30' },
    { items: [] },
    { items: [{ ...item, food_id: crypto.randomUUID() }] },
    { items: [{ ...item, amount: 0 }] },
    { items: [{ ...item, amount: undefined }] },
    { items: [{ ...item, reported: '' }] }
  ])
    assert.equal(
      (await f.call('log_meal', { ...f.args, request_id: crypto.randomUUID(), ...change })).isError,
      true
    );
  assert.equal(
    (
      await f.call('log_beverage', {
        ...f.args,
        meal_slot: 'drinks',
        items: [{ ...item, drink: { kind: 'mixed', bottle_capacity_ml: 500 } }]
      })
    ).isError,
    true
  );
});

test('preserves basis-level evidence and the reported local consumption time through the queue', async () => {
  const f = nutritionFixture();
  const consumption_time = {
    local_time: '13:15',
    timezone: 'America/New_York',
    approximate: true,
    reported: 'about 1:15 PM'
  };
  const snapshot = {
    name: 'Fixture cocoa',
    basis: 'g',
    nutrients: { caffeine: 10 },
    field_evidence: {
      caffeine: { source: 'fixture label', method: 'per 100 g', confidence: 'high', state: 'confirmed' }
    }
  };
  const args = { ...f.args, consumption_time, items: [{ ...item, snapshot }] };
  assert.equal((await f.call('log_meal', args)).structuredContent?.state, 'queued');
  assert.deepEqual((await f.claimNutrition()).payload, args);
  for (const invalid of [
    { ...consumption_time, timezone: 'Missing/Zone' },
    { ...consumption_time, local_time: '26:30' }
  ])
    assert.ok(
      (await f.call('log_meal', { ...args, request_id: crypto.randomUUID(), consumption_time: invalid }))
        .isError
    );
  const invalid = { ...snapshot, nutrients: { made_up_code: 7 } };
  assert.ok(
    (
      await f.call('log_meal', {
        ...f.args,
        request_id: crypto.randomUUID(),
        items: [{ ...item, snapshot: invalid }]
      })
    ).isError
  );
});

test('enrichment and rollback need explicit grants and preserve the submitted component identity', async () => {
  const f = nutritionFixture();
  const op = 'enrich_nutrition_entry';
  const e = {
    state: 'estimated',
    source: 'fixture',
    method: 'matched preparation',
    confidence: 'medium',
    low: 2,
    high: 5
  };
  const args = {
    record_id: f.args.record_id,
    request_id: crypto.randomUUID(),
    expected_revision: 1,
    changes: [{ entry_id: crypto.randomUUID(), nutrients: { fibre: 4 }, field_evidence: { fibre: e } }]
  };
  assert.ok((await f.call(op, args)).isError);
  f.env.NUTRITION_TOOLS += ',enrich_nutrition_entry,rollback_nutrition_enrichment';
  assert.equal((await f.call(op, args)).structuredContent?.state, 'queued');
  assert.deepEqual((await f.claimNutrition()).payload, args);
  const rollback = {
    record_id: args.record_id,
    request_id: crypto.randomUUID(),
    expected_revision: 2,
    target_request_id: args.request_id
  };
  assert.equal((await f.call('rollback_nutrition_enrichment', rollback)).structuredContent?.state, 'queued');
});

test('private repair credential is date scoped and cannot inspect ordinary owner receipts or create consumption', async () => {
  const f = nutritionFixture();
  f.env.NUTRITION_REPAIR_DATE = f.args.diary_date;
  f.env.NUTRITION_REPAIR_TOKEN = 'repair-fixture';
  const headers = { 'x-cronicle-owner': f.env.WATER_OWNER_ID, 'x-cronicle-repair': 'repair-fixture' };
  const post = (name, args, h = headers) => f.post('/worker/nutrition/repair', { name, arguments: args }, h);
  assert.equal((await post('capabilities', {}, f.headers)).status, 403);
  assert.equal((await post('capabilities', {}, { ...headers, ...f.owner })).status, 403);
  assert.equal((await post('log_meal', f.args)).status, 403);
  assert.equal(
    (await post('get_nutrition_day', { request_id: crypto.randomUUID(), diary_date: '2026-01-01' })).status,
    403
  );
  await f.call('get_nutrition_day', { request_id: f.args.request_id, diary_date: f.args.diary_date });
  const read = await post('get_nutrition_status', { request_id: f.args.request_id });
  assert.equal((await read.json()).structuredContent.state, 'unknown');
  const queued = await post('get_nutrition_day', {
    request_id: crypto.randomUUID(),
    diary_date: f.args.diary_date
  });
  assert.equal((await queued.json()).structuredContent.state, 'queued');
});

test('repair result access expires when the approved local date changes', async () => {
  const f = nutritionFixture();
  f.env.NUTRITION_REPAIR_DATE = f.args.diary_date;
  f.env.NUTRITION_REPAIR_TOKEN = 'repair-fixture';
  const headers = { 'x-cronicle-owner': f.env.WATER_OWNER_ID, 'x-cronicle-repair': 'repair-fixture' };
  const post = (name, args) => f.post('/worker/nutrition/repair', { name, arguments: args }, headers);
  const args = { request_id: f.args.request_id, diary_date: f.args.diary_date };
  await post('get_nutrition_day', args);
  const job = await f.claimNutrition();
  await f.ackNutrition(job, 'read_back_verified', { result: { diary_date: args.diary_date, items: [] } });
  f.env.NUTRITION_REPAIR_DATE = '2025-01-01';
  const receipt = (await (await post('get_nutrition_status', { request_id: args.request_id })).json())
    .structuredContent;
  assert.deepEqual(receipt, { state: 'unknown' });
});

test('the historical grant preserves energy and macros even when they are absent', async () => {
  const f = nutritionFixture();
  f.env.NUTRITION_REPAIR_DATE = f.args.diary_date;
  f.env.NUTRITION_REPAIR_TOKEN = 'repair-fixture';
  f.env.NUTRITION_TOOLS += ',enrich_nutrition_entry';
  const headers = { 'x-cronicle-owner': f.env.WATER_OWNER_ID, 'x-cronicle-repair': 'repair-fixture' };
  for (const code of ['water', 'energy', 'protein', 'fat', 'carbohydrate', 'alcohol']) {
    const args = {
      request_id: crypto.randomUUID(),
      record_id: crypto.randomUUID(),
      diary_date: f.args.diary_date,
      expected_revision: 1,
      changes: [
        {
          entry_id: crypto.randomUUID(),
          nutrients: { [code]: 12 },
          field_evidence: {
            [code]: { source: 'fixture', method: 'label', confidence: 'high', state: 'confirmed' }
          }
        }
      ]
    };
    assert.equal(
      (await f.post('/worker/nutrition/repair', { name: 'enrich_nutrition_entry', arguments: args }, headers))
        .status,
      403
    );
  }
});
