import assert from 'node:assert/strict';
import test from 'node:test';
import { fixture } from './queue-fixture.mjs';

test('owner-only write, scoped status, strict inputs and New York calendar dates', async () => {
  const f = fixture();
  for (const headers of [{}, { 'oai-authenticated-user-id': 'other' }, f.poller]) {
    assert.equal((await f.post('/mcp', {}, headers)).status, 403);
  }
  for (const headers of [{}, f.owner, { ...f.owner, ...f.poller }, { 'x-cronicle-poller': 'wrong' }]) {
    assert.equal((await f.post('/worker/claim', {}, headers)).status, 403);
  }
  for (const extra of [
    { amount_ml: 0 },
    { amount_ml: 5001 },
    { amount_ml: 1.5 },
    { amount_ml: '1' },
    { diary_date: '2026-10-25' },
    { diary_date: '2026-11-02' },
    { diary_date: '2026-02-30' },
    { request_id: 'no' },
    { url: 'https://example.test' }
  ]) {
    assert.equal((await f.log({ ...f.payload, ...extra })).isError, true);
  }
  assert.equal(
    (await f.log({ ...f.payload, amount_ml: 1, diary_date: '2026-10-26' })).structuredContent.state,
    'queued'
  );
  assert.equal(
    (await f.log({ ...f.payload, request_id: crypto.randomUUID(), amount_ml: 5000 })).structuredContent.state,
    'queued'
  );
  f.env.WATER_STATUS_READ = '';
  assert.deepEqual(
    (await f.rpc('tools/list', {})).result.tools.map((t) => t.name),
    ['log_water']
  );
  assert.equal((await f.call('get_water_log_status', { request_id: f.payload.request_id })).isError, true);
});
test('duplicate and conflicting calls, lease fencing and loss of ack', async () => {
  const f = fixture();
  const { request_id } = f.payload;
  for (const result of await Promise.all([f.log(), f.log()]))
    assert.equal(result.structuredContent.state, 'queued');
  assert.equal((await f.log({ ...f.payload, amount_ml: 300 })).isError, true);
  const claims = await Promise.all([f.claim(), f.claim()]);
  const job = claims.find((c) => c.job).job;
  assert.equal(claims.filter((c) => c.job).length, 1);
  assert.equal((await f.status()).state, 'leased');
  f.advance(61000);
  const retry = (await f.claim()).job;
  assert.equal(retry.request_id, request_id);
  assert.equal(retry.amount_ml, job.amount_ml);
  assert.equal(retry.diary_date, job.diary_date);
  const ack = {
    request_id,
    lease_id: job.lease_id,
    outcome: 'diary_recorded',
    entry_id: crypto.randomUUID()
  };
  assert.equal((await f.ack(ack)).status, 409);
  ack.lease_id = retry.lease_id;
  assert.equal((await f.ack(ack)).status, 200);
  assert.equal((await f.log()).structuredContent.entry_id, ack.entry_id);
  assert.equal((await f.status()).healthkit, 'unverified');
  assert.deepEqual(
    { ...f.sql.prepare('SELECT amount_ml, diary_date FROM water_jobs').get() },
    { amount_ml: null, diary_date: null }
  );
  assert.equal((await f.log({ ...f.payload, amount_ml: 301 })).isError, true);
});
test('offline expiry, ambiguous delivery and removal after the replay window', async () => {
  for (const attempted of [false, true]) {
    const f = fixture();
    await f.log();
    if (attempted) await f.claim();
    f.advance(901000);
    assert.equal((await f.claim()).job, null);
    assert.equal((await f.status()).state, attempted ? 'needs_review' : 'expired');
    assert.equal(f.sql.prepare('SELECT amount_ml FROM water_jobs').get().amount_ml, null);
    f.advance(8 * 86400000);
    assert.equal((await f.status()).state, 'unknown');
    assert.equal((await f.log()).isError, true);
    assert.equal(f.sql.prepare('SELECT COUNT(*) AS n FROM water_jobs').get().n, 0);
  }
});
test('bounded retry, pause and maintenance still work without a successful delivery', async () => {
  const f = fixture();
  await f.log();
  for (let n = 0; n < 5; n++) {
    const { job } = await f.claim();
    assert.ok(job);
    await f.ack({ request_id: job.request_id, lease_id: job.lease_id, outcome: 'retry' });
    assert.equal((await f.claim()).job, null);
    f.advance(61000);
  }
  assert.equal((await f.claim()).job, null);
  assert.equal((await f.status()).state, 'needs_review');
  const id = crypto.randomUUID();
  await f.log({ ...f.payload, request_id: id });
  f.env.WATER_MODE = 'paused';
  assert.equal((await f.log({ ...f.payload, request_id: crypto.randomUUID() })).isError, true);
  assert.equal((await f.claim()).job, null);
  f.advance(901000);
  await f.claim();
  assert.equal(f.sql.prepare('SELECT state FROM water_jobs WHERE request_id=?').get(id).state, 'expired');
});
test('reject a mismatched worker owner, other owner status and absent TTL', async () => {
  const f = fixture();
  const path = '/worker/claim';
  const headers = { ...f.poller, 'x-cronicle-owner': 'other' };
  assert.equal((await f.post(path, {}, headers)).status, 403);
  await f.log();
  f.env.WATER_OWNER_ID = 'other';
  assert.equal((await f.post('/mcp', {}, f.owner)).status, 403);
  assert.equal((await f.post(path, {}, headers)).status, 200);
  assert.equal((await (await f.post(path, {}, headers)).json()).job, null);
  delete f.env.WATER_QUEUE_TTL_SECONDS;
  assert.equal((await f.post(path, {}, headers)).status, 503);
});
test('new requests use owner local dates across midnight and a DST change', async () => {
  const f = fixture();
  f.advance(-2 * 3600000); // UTC November 1, still October 31 in New York
  assert.equal((await f.log()).isError, true);
  const old = { ...f.payload, diary_date: '2026-10-25' };
  assert.equal((await f.log(old)).structuredContent.state, 'queued');
  f.advance(8 * 86400000);
  assert.equal((await f.log(old)).isError, true);
});
test('queue capacity is enforced atomically, including retained receipts', async () => {
  const f = fixture();
  for (let i = 0; i < 512; i++) {
    assert.equal(
      (await f.log({ ...f.payload, request_id: crypto.randomUUID() })).structuredContent.state,
      'queued'
    );
  }
  assert.equal((await f.log()).isError, true);
  assert.equal(f.sql.prepare('SELECT COUNT(*) AS n FROM water_jobs').get().n, 512);
});

test('water requests respect the configured owner zone at local midnight', async () => {
  const f = fixture();
  f.advance(-2 * 3600000);
  f.env.WATER_TIMEZONE = 'Asia/Tokyo';
  assert.equal((await f.log()).structuredContent?.state, 'queued');
  assert.equal((await f.claim()).job.diary_date, f.payload.diary_date);
});
