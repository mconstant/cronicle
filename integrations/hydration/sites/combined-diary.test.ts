// CI stages this file in the patched upstream tests/integration directory.
import { it, expect } from 'vitest';
import { createServer } from 'node:http';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { readFileSync, mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createRequire } from 'node:module';
import { call, freshDb, signUp } from '../helpers';
import { POST } from '@/app/api/v1/integration/nutrition/[operation]/route';
import { GET } from '@/app/api/v1/diary/[date]/route';
import { apiTokens } from '@/db/schema';
import { sha256 } from '@/server/session';
import { dayHealthValues } from '@/lib/client/appleHealth';

it('sends all seven operations through MCP, Miniflare D1, Python and the pinned private diary', async () => {
  const { Miniflare } = createRequire(import.meta.url)('miniflare');
  const exec = promisify(execFile);
  const py = process.env.TEST_PYTHON || 'python3';
  const dir = process.env.CANDIDATE_SITES;
  if (!dir) throw new Error('Set CANDIDATE_SITES to the hydration/sites directory');
  const root = mkdtempSync(join(tmpdir(), 'cronicle-combined-'));
  const h = await freshDb();
  const owner = await signUp('synthetic');
  const names = [
    'search_foods',
    'log_meal',
    'log_beverage',
    'get_nutrition_status',
    'get_nutrition_day',
    'revise_entry',
    'remove_entry'
  ];
  await h.db.insert(apiTokens).values({
    userId: owner.id,
    name: 'synthetic',
    tokenHash: sha256('on_fixture'),
    hint: 'ture',
    scopes: ['nutrition:log', 'nutrition:search', 'nutrition:day', 'nutrition:revise', 'nutrition:remove']
  });
  const upstream = createServer(async (req, res) => {
    let raw = '';
    for await (const part of req) raw += part;
    const operation = req.url?.split('/').pop();
    if (!operation || !req.headers.authorization) {
      res.writeHead(401).end();
      return;
    }
    const r = await call(POST, 'POST', '/x', {
      headers: { authorization: req.headers.authorization },
      params: { operation },
      body: JSON.parse(raw)
    });
    res.writeHead(r.status, { 'content-type': 'application/json' }).end(JSON.stringify(r.json));
  });
  await new Promise<void>((resolve) => upstream.listen(0, '127.0.0.1', resolve));
  const address = upstream.address();
  if (!address || typeof address === 'string') throw new Error('Expected loopback port');
  let mf;
  try {
    mkdirSync(join(root, '.openai'));
    mkdirSync(join(root, 'worker'));
    writeFileSync(join(root, '.openai/hosting.json'), '{"project_id":"fixture"}');
    await exec(py, [join(dir, 'stage.py'), '--bridge', root]);
    const site = new Miniflare({
      host: '127.0.0.1',
      modules: true,
      compatibilityDate: '2025-10-01',
      script: readFileSync(join(root, 'worker/index.js'), 'utf8'),
      d1Databases: ['DB'],
      bindings: {
        WATER_OWNER_ID: 'owner',
        WATER_POLLER_TOKEN: 'water-fixture',
        WATER_QUEUE_TTL_SECONDS: '900',
        WATER_REPLAY_KEY: 'test',
        NUTRITION_POLLER_TOKEN: 'nutrition-poll-fixture',
        NUTRITION_TOOLS: names.join(',')
      }
    });
    mf = site;
    const db = await site.getD1Database('DB');
    for (const file of ['0000_water_queue', '0001_nutrition_jobs'])
      await db.prepare(readFileSync(join(root, 'drizzle', file + '.sql'), 'utf8')).run();
    const addr = await site.ready;
    const rpc = async (name: string, args: Record<string, unknown>) => {
      const r = await site.dispatchFetch(new URL('/mcp', addr), {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'oai-authenticated-user-id': 'owner' },
        body: JSON.stringify({
          id: 1,
          jsonrpc: '2.0',
          method: 'tools/call',
          params: { name, arguments: args }
        })
      });
      const b = await r.json();
      expect(b.result.isError).toBeFalsy();
      return b.result.structuredContent;
    };
    const poll = async (phase = 'ack') =>
      exec(py, [join(dir, 'replay_fixture.py'), addr.port, String(address.port), phase, 'nutrition']);
    const id = () => crypto.randomUUID();
    const run = async (name: string, args: Record<string, unknown>, read = false) => {
      expect((await rpc(name, args)).state).toBe('queued');
      await poll();
      if (!read) {
        expect((await rpc('get_nutrition_status', { request_id: args.request_id })).state).toBe(
          'diary_recorded'
        );
        await poll();
      }
      const receipt = await rpc('get_nutrition_status', { request_id: args.request_id });
      expect(receipt.state).toBe('read_back_verified');
      return receipt;
    };
    const date = '2000-01-07';
    const item = {
      snapshot: { name: 'Fixture serving', basis: 'serving', nutrients: { energy: 200 } },
      unit: 'serving',
      amount: 0.5,
      reported: 'half',
      assumptions: '',
      confidence: 'high',
      provenance: 'synthetic'
    };
    expect(
      (await run('search_foods', { request_id: id(), query: 'nonexistent-fixture' }, true)).result.items
    ).toEqual([]);
    await run('log_meal', {
      request_id: id(),
      record_id: id(),
      diary_date: date,
      meal_slot: 'lunch',
      items: [item]
    });
    const a = {
      request_id: id(),
      record_id: id(),
      diary_date: date,
      meal_slot: 'drinks',
      items: [
        {
          ...item,
          unit: 'ml',
          amount: 100,
          snapshot: { name: 'Fixture dairy drink', basis: 'ml', nutrients: { energy: 70, water: 87 } },
          drink: { kind: 'mixed', consumed_ml: 100 }
        }
      ]
    };
    expect((await rpc('log_beverage', a)).state).toBe('queued');
    await poll('lose-ack');
    await db.prepare('UPDATE nutrition_jobs SET available_at=0 WHERE request_id=?').bind(a.request_id).run();
    await poll();
    await poll();
    const day = async () =>
      (await run('get_nutrition_day', { request_id: id(), diary_date: date }, true)).result;
    const baseline = await day();
    expect(baseline.items).toHaveLength(2);
    expect(baseline.water_ml).toBe(87);
    expect(baseline.totals.totals.energy).toBe(170);
    await run('revise_entry', {
      ...a,
      request_id: id(),
      expected_revision: 1,
      items: [{ ...a.items[0], amount: 200, drink: { kind: 'mixed', consumed_ml: 200 } }]
    });
    const revised = await day();
    expect(revised.items).toHaveLength(2);
    expect(revised.water_ml).toBe(174);
    expect(revised.totals.totals.energy).toBe(240);
    const actual = await call(GET, 'GET', '/x', { cookie: owner.cookie, params: { date } });
    expect(dayHealthValues(actual.json)).toEqual({ energy: 240, water: 174 });
    await run('remove_entry', { request_id: id(), record_id: a.record_id, expected_revision: 2 });
    const final = await day();
    expect(final.items).toHaveLength(1);
    expect(final.water_ml).toBe(0);
  } finally {
    if (mf) await mf.dispose();
    await new Promise<void>((resolve) => upstream.close(() => resolve()));
    await h.close();
    rmSync(root, { recursive: true, force: true });
  }
}, 60000);
