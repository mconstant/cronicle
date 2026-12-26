// End-to-end fixture. Run with the pinned Miniflare from the hydration CI job.
const assert = require('node:assert/strict');
const { readFileSync, mkdtempSync, mkdirSync, writeFileSync, rmSync } = require('node:fs');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { createServer } = require('node:http');
const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const { Miniflare } = require('miniflare');

async function main() {
  const temp = mkdtempSync(join(tmpdir(), 'water-d1-'));
  process.chdir(temp); // Keep emulator state out of source and remove it in finally.
  const python = process.env.TEST_PYTHON || 'python3';
  const execute = promisify(execFile);
  let mf, diary;
  try {
    mkdirSync(join(temp, '.openai'));
    mkdirSync(join(temp, 'worker'));
    mkdirSync(join(temp, 'drizzle/meta'), { recursive: true });
    const original = readFileSync(join(__dirname, 'drizzle/0000_water_queue.sql'), 'utf8');
    writeFileSync(join(temp, 'drizzle/0000_water_queue.sql'), original);
    const journal = JSON.parse(readFileSync(join(__dirname, 'drizzle/meta/_journal.json')));
    writeFileSync(
      join(temp, 'drizzle/meta/_journal.json'),
      JSON.stringify({ ...journal, entries: journal.entries.slice(0, 1) })
    );
    writeFileSync(join(temp, '.openai/hosting.json'), '{"project_id":"fixture"}');
    await execute(python, [join(__dirname, 'stage.py'), '--bridge', temp]);
    const manifest = JSON.parse(readFileSync(join(temp, '.openai/hosting.json')));
    assert.deepEqual(manifest.capabilities, ['mcp']);
    assert.equal(manifest.d1, 'DB');
    mf = new Miniflare({
      host: '127.0.0.1',
      modules: true,
      compatibilityDate: '2025-10-01',
      script: readFileSync(join(temp, 'worker/index.js'), 'utf8'),
      d1Databases: ['DB'],
      bindings: {
        WATER_OWNER_ID: 'owner',
        WATER_MODE: 'active',
        WATER_QUEUE_TTL_SECONDS: '900',
        WATER_REPLAY_KEY: 'fixture',
        WATER_STATUS_READ: 'approved',
        WATER_POLLER_TOKEN: 'poll-fixture',
        NUTRITION_POLLER_TOKEN: 'nutrition-poll-fixture',
        NUTRITION_TOOLS: 'log_meal,get_nutrition_status'
      }
    });
    const db = await mf.getD1Database('DB');
    await db.prepare(readFileSync(join(temp, 'drizzle/0000_water_queue.sql'), 'utf8')).run();
    const writes = new Map();
    const attempts = [];
    const meals = new Map();
    const phases = [];
    diary = createServer(async (req, res) => {
      assert.equal(req.headers.authorization, 'Bearer on_fixture');
      assert.equal(req.headers['oai-sites-authorization'], undefined);
      let raw = '';
      for await (const part of req) raw += part;
      const body = JSON.parse(raw);
      if (req.url === '/api/v1/integration/nutrition/log_meal') {
        const { args, phase } = body;
        phases.push(phase);
        if (phase === 'queued' && !meals.has(args.record_id)) meals.set(args.record_id, args);
        assert.deepEqual(meals.get(args.record_id), args);
        res.writeHead(200, { 'content-type': 'application/json' }).end(
          JSON.stringify({
            operation: 'log_meal',
            request_id: args.request_id,
            record_id: args.record_id,
            revision: 1,
            state: phase === 'queued' ? 'diary_recorded' : 'read_back_verified'
          })
        );
        return;
      }
      assert.equal(req.url, '/api/v1/integration/hydration');
      attempts.push(body);
      if (!writes.has(body.request_id))
        writes.set(body.request_id, { ...body, entry_id: crypto.randomUUID() });
      res
        .writeHead(201, { 'content-type': 'application/json' })
        .end(JSON.stringify(writes.get(body.request_id)));
    });
    await new Promise((resolve) => diary.listen(0, '127.0.0.1', resolve));
    const site = await mf.ready;
    const poll = (phase, ...queue) =>
      execute(python, [
        join(__dirname, 'replay_fixture.py'),
        site.port,
        String(diary.address().port),
        phase,
        ...queue
      ]);
    const request_id = crypto.randomUUID();
    const call = async (name, args) => {
      const response = await mf.dispatchFetch(new URL('/mcp', site), {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'oai-authenticated-user-id': 'owner' },
        body: JSON.stringify({
          jsonrpc: '2.0',
          id: 1,
          method: 'tools/call',
          params: { name, arguments: args }
        })
      });
      assert.equal(response.status, 200);
      const { result } = await response.json();
      return result.structuredContent;
    };
    const localDate = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'America/New_York',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit'
    }).format(Date.now());
    const args = { request_id, amount_ml: Math.round(10 * 29.5735295625), diary_date: localDate };
    assert.equal(args.amount_ml, 296);
    assert.equal((await call('log_water', args)).state, 'queued');
    // Apply the additive migration while an original water operation is pending.
    await db.prepare(readFileSync(join(temp, 'drizzle/0001_nutrition_jobs.sql'), 'utf8')).run();
    await db.prepare(readFileSync(join(temp, 'drizzle/0002_repair_jobs.sql'), 'utf8')).run();
    assert.equal((await db.prepare('SELECT state FROM water_jobs').first()).state, 'queued');
    await poll('lose-ack');
    assert.equal(writes.size, 1);
    assert.equal((await call('get_water_log_status', { request_id })).state, 'leased');
    // Expire just the lease to simulate restart, preserving the queue record.
    await db.prepare('UPDATE water_jobs SET available_at=0 WHERE request_id=?').bind(request_id).run();
    await poll('ack');
    assert.equal(attempts.length, 2);
    assert.deepEqual(attempts[0], attempts[1]);
    assert.equal(writes.size, 1);
    const status = await call('get_water_log_status', { request_id });
    assert.deepEqual(status, {
      request_id,
      state: 'diary_recorded',
      entry_id: writes.get(request_id).entry_id,
      healthkit: 'unverified'
    });
    assert.deepEqual(await call('log_water', args), status);
    assert.equal((await db.prepare('SELECT amount_ml FROM water_jobs').first()).amount_ml, null);
    const meal = {
      request_id: crypto.randomUUID(),
      record_id: crypto.randomUUID(),
      diary_date: localDate,
      meal_slot: 'lunch',
      items: [
        {
          snapshot: { name: 'Synthetic fixture', basis: 'serving', nutrients: { protein: 10 } },
          amount: 0.5,
          unit: 'serving',
          reported: 'half a serving',
          assumptions: '',
          confidence: 'high',
          provenance: 'test label'
        }
      ]
    };
    assert.equal((await call('log_meal', meal)).state, 'queued');
    await poll('lose-ack', 'nutrition');
    await db
      .prepare('UPDATE nutrition_jobs SET available_at=0 WHERE request_id=?')
      .bind(meal.request_id)
      .run();
    await poll('ack', 'nutrition');
    const lookup = () => call('get_nutrition_status', { request_id: meal.request_id });
    assert.equal((await lookup()).state, 'diary_recorded');
    await poll('ack', 'nutrition');
    assert.equal((await lookup()).state, 'read_back_verified');
    assert.equal((await lookup()).healthkit, 'unverified');
    assert.deepEqual(phases, ['queued', 'queued', 'diary_recorded']);
    assert.equal(meals.size, 1);
    assert.equal((await db.prepare('SELECT payload FROM nutrition_jobs').first()).payload, null);
    console.log(
      'Nutrition migrated with pending water, survived a lost ack, verified one fixture record and scrubbed its payload.'
    );
    console.log('Local D1 and Python worker: two delivery attempts, one fixture entry, matching receipt.');
  } finally {
    if (diary) await new Promise((resolve) => diary.close(resolve));
    if (mf) await mf.dispose();
    rmSync(temp, { recursive: true, force: true });
  }
}
main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
