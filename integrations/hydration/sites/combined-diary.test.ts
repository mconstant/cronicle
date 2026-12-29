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
import { apiTokens, foods, nutritionTargets, bodyWeights, diaryEntries } from '@/db/schema';
import { sha256 } from '@/server/session';
import { NUTRIENT_CODES } from '@/lib/nutrients/registry';
import { dayHealthValues } from '@/lib/client/appleHealth';

it('sends nutrition operations through MCP, Miniflare D1, Python and the pinned private diary', async () => {
  const { Miniflare } = createRequire(import.meta.url)('miniflare');
  const exec = promisify(execFile);
  const py = process.env.TEST_PYTHON || 'python3';
  const dir = process.env.CANDIDATE_SITES;
  if (!dir) throw new Error('Set CANDIDATE_SITES to the hydration/sites directory');
  const root = mkdtempSync(join(tmpdir(), 'cronicle-combined-'));
  const h = await freshDb();
  const owner = await signUp('synthetic');
  const names = [
    'get_nutrition_targets', 'get_nutrition_trends',
    'apply_nutrition_adjustment', 'rollback_nutrition_adjustment',
    'search_supplements', 'log_supplement', 'revise_supplement', 'undo_supplement',
    'search_foods',
    'log_meal',
    'log_beverage',
    'get_nutrition_status',
    'get_nutrition_day',
    'revise_entry',
    'remove_entry',
    'enrich_nutrition_entry',
    'rollback_nutrition_enrichment',
    'preview_nutrition_enrichment'
  ];
  await h.db.insert(apiTokens).values({
    userId: owner.id,
    name: 'synthetic',
    tokenHash: sha256('on_fixture'),
    hint: 'ture',
    scopes: [
      'nutrition:supplements', 'nutrition:targets', 'nutrition:adjust', 'nutrition:log',
      'nutrition:search',
      'nutrition:day',
      'nutrition:revise',
      'nutrition:remove',
      'nutrition:enrich'
    ]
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
        NUTRITION_TIMEZONE: 'UTC',
        NUTRITION_TOOLS: names.join(',')
      }
    });
    mf = site;
    const db = await site.getD1Database('DB');
    for (const file of ['0000_water_queue', '0001_nutrition_jobs', '0002_repair_jobs'])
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
    const discovery = await site.dispatchFetch(new URL('/mcp', addr), {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'oai-authenticated-user-id': 'owner' },
      body: JSON.stringify({ id: 2, jsonrpc: '2.0', method: 'tools/list', params: {} })
    });
    const listed = (await discovery.json()).result.tools;
    const mealSchema = listed.find((t: { name: string }) => t.name === 'log_meal').inputSchema;
    expect(
      mealSchema.properties.items.items.properties.snapshot.properties.nutrients.propertyNames.enum
    ).toEqual(NUTRIENT_CODES);
    const { POST: createProduct } = await import('@/app/api/v1/supplements/route');
    const product = await call(createProduct, 'POST', '/x', { cookie: owner.cookie, body: {
      name: 'Fixture tablet', category:'other', form:'tablet', servingQuantity:2, servingUnit:'tablet',
      ingredients:[{name:'Caffeine',amount:40,unit:'mg',amountBasis:'nutrient',nutrientCode:'caffeine'}]
    }});
    expect(product.status).toBe(201);
    const catalog = await run('search_supplements',{request_id:id(),query:'Fixture tablet'},true);
    const [match] = catalog.result.items;
    expect(match.id).toBe(product.json.supplement.id);
    const dose = {request_id:id(),record_id:id(),diary_date:'2000-01-04',taken_at:'2000-01-04T06:00:00Z',
      timezone:'UTC',supplement_id:match.id,label_hash:match.label_hash,amount:1,unit:'tablet'};
    const doses = async () => (await run('get_nutrition_day',{request_id:id(),diary_date:dose.diary_date},true)).result;
    await run('log_supplement',dose);
    expect((await rpc('log_supplement',dose)).state).toBe('read_back_verified');
    const taken = await doses();
    expect(taken.items).toEqual([]);
    expect(taken.coverage.caffeine.known_subtotal).toBe(20);
    expect(taken.supplement_reconciliation.items).toMatchObject([{record_id:dose.record_id,revision:1,amount:1,unit:'tablet',supplement_id:match.id}]);
    for (const invalid of [{}, {unit:'g'}, {label_hash:'0'.repeat(64)}, {diary_date:'2000-01-03'}]) {
      const request_id = id();
      await rpc('log_supplement',{...dose,record_id:id(),...invalid,request_id});
      await poll();
      expect((await rpc('get_nutrition_status',{request_id})).state).toBe('conflict');
    }
    await run('revise_supplement',{...dose,request_id:id(),amount:2,expected_revision:1});
    expect((await doses()).coverage.caffeine.known_subtotal).toBe(40);
    await run('undo_supplement',{request_id:id(),record_id:dose.record_id,expected_revision:2});
    expect((await doses()).supplement_reconciliation.items).toEqual([]);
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
    const unmatched = await run(
      'preview_nutrition_enrichment',
      {
        request_id: id(),
        query: 'nonexistent-fixture',
        food_id: id(),
        name: 'nonexistent-fixture',
        basis: 'g',
        known_nutrients: {}
      },
      true
    );
    expect(unmatched.result.items).toEqual([]);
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
      consumption_time: {
        local_time: '13:15',
        timezone: 'America/New_York',
        approximate: true,
        reported: 'about 1:15 PM'
      },
      items: [
        {
          ...item,
          unit: 'ml',
          amount: 250,
          snapshot: {
            name: 'Fixture dairy drink',
            basis: 'ml',
            nutrients: { energy: 70, water: 88, caffeine: 32 }
          },
          drink: { kind: 'mixed', consumed_ml: 250 }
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
    expect(baseline.water_ml).toBe(220);
    expect(baseline.totals.totals.caffeine).toBe(80);
    expect(baseline.items.find((x: { record_id: string }) => x.record_id === a.record_id)).toMatchObject({
      caffeine_mg: 80,
      basis: 'ml',
      basis_factor: 2.5,
      consumption_time: a.consumption_time
    });
    expect(baseline.totals.totals.energy).toBe(275);
    await run('revise_entry', {
      ...a,
      request_id: id(),
      expected_revision: 1,
      items: [{ ...a.items[0], amount: 125, drink: { kind: 'mixed', consumed_ml: 125 } }]
    });
    const revised = await day();
    expect(revised.items).toHaveLength(2);
    expect(revised.water_ml).toBe(110);
    expect(revised.totals.totals.caffeine).toBe(40);
    expect(revised.totals.totals.energy).toBe(187.5);
    const actual = await call(GET, 'GET', '/x', { cookie: owner.cookie, params: { date } });
    expect(dayHealthValues(actual.json)).toEqual({ energy: 187.5, water: 110, caffeine: 40 });
    const food = revised.items.find((x: { meal_slot: string }) => x.meal_slot === 'lunch');
    const enrich = {
      request_id: id(),
      record_id: food.record_id,
      expected_revision: 1,
      diary_date: date,
      changes: [
        {
          entry_id: food.entry_id,
          nutrients: { caffeine: 20 },
          field_evidence: {
            caffeine: {
              state: 'confirmed',
              source: 'fixture label',
              method: 'per serving',
              confidence: 'high'
            }
          }
        }
      ]
    };
    await run('enrich_nutrition_entry', enrich);
    const enriched = await day();
    expect(enriched.items.map((x: { entry_id: string }) => x.entry_id)).toEqual(
      revised.items.map((x: { entry_id: string }) => x.entry_id)
    );
    expect(enriched.totals.totals.caffeine).toBe(50);
    expect(enriched.water_ml).toBe(110);
    const comparison = join(root, 'comparison.json');
    writeFileSync(
      comparison,
      JSON.stringify({
        before_pages: [revised],
        after_pages: [enriched],
        writes: [enrich],
        catalogue_by_query: [],
        manual: [
          {
            entry_id: food.entry_id,
            record_id: food.record_id,
            name: food.name,
            amount: food.amount,
            unit: food.unit,
            entry_basis: 'serving',
            source_basis: 'serving',
            source_units_per_entry_basis: 1,
            basis_evidence: 'fixture serving',
            source: 'fixture label',
            method: 'per serving',
            confidence: 'high',
            nutrients: { caffeine: { amount: 20, state: 'confirmed' } }
          }
        ]
      })
    );
    await exec(py, [join(dir, 'verify_repair_fixture.py'), comparison]);
    await run('rollback_nutrition_enrichment', {
      request_id: id(),
      record_id: food.record_id,
      expected_revision: 2,
      target_request_id: enrich.request_id
    });
    expect((await day()).totals.totals.caffeine).toBe(40);
    await run('remove_entry', { request_id: id(), record_id: a.record_id, expected_revision: 2 });
    const final = await day();
    expect(final.items).toHaveLength(1);
    expect(final.water_ml).toBe(0);

    const referenceName = 'Synthetic cooked grain';
    await h.db.insert(foods).values({
      source: 'usda', sourceId: 'synthetic-cooked-grain', name: referenceName,
      basisUnit: 'g', nutrients: { energy: 200, protein: 8, carbohydrate: 35, fat: 3, fibre: 6 },
      license: 'CC0-1.0', attribution: 'Synthetic', searchText: referenceName.toLowerCase()
    });
    const firstPass = {
      request_id: id(), record_id: id(), diary_date: '2000-01-08', meal_slot: 'lunch',
      items: [{
        ...item, amount: 50, unit: 'g',
        snapshot: {
          name: referenceName, basis: 'g', allow_usda_reference: true,
          nutrients: { energy: 200, protein: 8, carbohydrate: 35, fat: 3 }
        }
      }]
    };
    await run('log_meal', firstPass);
    const captured = (await run('get_nutrition_day', {
      request_id: id(), diary_date: firstPass.diary_date
    }, true)).result;
    expect(captured.items).toHaveLength(1);
    expect(captured.items[0]).toMatchObject({
      record_id: firstPass.record_id, revision: 1, amount: 50,
      nutrients: { energy: 100, protein: 4, carbohydrate: 17.5, fat: 1.5, fibre: 3 },
      field_evidence: { fibre: { state: 'estimated' } }
    });

    // Synthetic assistant tool calls through the Site, queue, worker and migrated diary.
    // Expected mg are consumed doses, independently specified from the lookup basis.
    const products: [string, number, number | null][] = [
      ['Coffee, brewed', 100, 40],
      ['Tea, black, brewed', 200, 40],
      ['Brewed green tea', 100, 12],
      ['Red Bull Energy Drink', 0.5, 40],
      ['Monster Energy Original Green', 1, 160],
      ["Trader Joe's Chai Tea Mints", 3, null],
      ["Trader Joe's Green Tea Infused Mints", 4, null],
      ['Chocolate, milk', 50, 10],
      ['Chocolate, white', 20, 0],
      ['Dark chocolate 45–59%', 10, 4.3],
      ['Dark chocolate 60–69%', 10, 8.6],
      ['Chocolate, dark, 70-85% cacao solids', 10, 8],
    ];
    const samples = [];
    for (const [query, amount, dose] of products) {
      const lookup = await run('search_foods', { request_id: id(), query }, true);
      const ref = lookup.result.caffeine_reference;
      expect(ref, query).toBeDefined();
      expect(ref.source).toMatch(/^https:\/\//);
      expect(ref.state).toBe(dose === null ? 'unknown' : 'sourced');
      expect(ref.mg === null).toBe(dose === null);
      const unit = ref.basis ?? 'serving';
      const proxy = query === 'Coffee, brewed';
      samples.push({
        ...item, amount, unit, portion_estimated: false, provenance: ref.source,
        ...(ref.serving_ml && { drink: { kind: 'mixed', consumed_ml: amount * ref.serving_ml } }),
        snapshot: {
          name: query, basis: unit, nutrients: dose === null ? { energy: 1 } : { caffeine: ref.mg },
          field_evidence: { caffeine: {
            source: ref.source, method: proxy ? 'LLM proxy for similar regular brew by mass' : ref.method,
            state: proxy ? 'estimated' : ref.state, confidence: proxy ? 'medium' : ref.confidence
          } }
        }
      });
    }
    const diary_date = '2000-01-09';
    await run('log_meal', {
      request_id: id(), record_id: id(), diary_date, meal_slot: 'lunch', items: [...samples, item]
    });
    const first = (await run('get_nutrition_day', { request_id: id(), diary_date }, true)).result;
    const rows = [...first.items];
    let offset = first.next_offset;
    while (offset !== null) {
      const next = (await run('get_nutrition_day', {
        request_id: id(), diary_date, offset, expected_day_version: first.day_version
      }, true)).result;
      expect(next.coverage.caffeine).toEqual(first.coverage.caffeine);
      rows.push(...next.items);
      offset = next.next_offset;
    }
    expect(rows).toHaveLength(products.length + 1);
    for (const [name, , dose] of products) {
      const row = rows.find(r => r.name === name);
      expect(row.unresolved_caffeine).toBe(dose === null);
      if (dose === null) expect(row.caffeine_mg).toBeUndefined();
      else expect(row.caffeine_mg).toBeCloseTo(dose);
      expect(row.field_evidence.caffeine.source).toMatch(/^https:\/\//);
    }
    expect(rows.find(r => r.name === 'Coffee, brewed').field_evidence.caffeine).toMatchObject({
      state: 'estimated', confidence: 'medium', method: expect.stringContaining('LLM proxy')
    });
    expect(first.coverage.caffeine).toMatchObject({
      contributors: 10, unresolved: 2, status: 'partial', estimated_contribution: 40
    });
    expect(first.coverage.caffeine.other_sourced_contribution).toBeCloseTo(282.9);
    expect(first.coverage.caffeine.known_subtotal).toBeCloseTo(322.9);
    expect(first.totals.totals.caffeine).toBeCloseTo(322.9);
    const local = { timezone: 'UTC', diary_date: '2000-01-10' };
    const past = (await run('get_nutrition_trends', { ...local, days: 4, request_id: id() }, true)).result;
    expect(past.items).toHaveLength(4);
    expect(past.items[3].day_version).toBe(first.day_version);
    expect(past.items[3].caffeine_mg).toBeCloseTo(322.9);
    expect(past.items[0].kcal).toBeNull();
    expect(past.ready).toBe(false);
    expect(past.proposal).toBeNull();
    const userId = owner.id;
    const ago = (days: number) => new Date(Date.now() - days * 86400000).toISOString().slice(0, 10);
    const water = 2010;
    const targets = { energy: 2100, protein: 120, water, sodium: 1800 };
    await h.db.insert(nutritionTargets).values([
      { userId, effectiveFrom: ago(40), targets },
      { userId, effectiveFrom: ago(-3), targets: { water } }
    ]);
    const [sample] = await h.db.select().from(diaryEntries).limit(1);
    for (let i = 1; i <= 24; i++) {
      await h.db.insert(bodyWeights).values({ userId, date: ago(i), weightKg: 72 });
      await h.db.insert(diaryEntries).values({ ...sample, id: id(), date: ago(i),
        nutrients: { energy: i === 1 ? 4600 : 2270 } });
    }
    const today = { timezone: 'UTC', diary_date: ago(0) };
    const { GET: checkIn, POST: decideCheckIn } = await import('@/app/api/v1/checkin/route');
    const { eq } = await import('drizzle-orm');
    const native = () => call(checkIn, 'GET', `/x?date=${today.diary_date}`, { cookie: owner.cookie });
    const decide = (action: 'accept' | 'skip') => call(decideCheckIn, 'POST', '/x', {
      cookie: owner.cookie, body: { action, date: today.diary_date }
    });
    const preview = async () => (await run('get_nutrition_targets', { ...today, request_id: id() }, true)).result;
    const before = await preview();
    expect(before.eligible).toBe(true);
    expect(before.proposal.energy).toBeLessThan(2300);
    const apply = { ...today, request_id: id(), expected_revision: before.revision,
      record_id: before.record_id, preview_hash: before.preview_hash };
    const denied = { ...apply, request_id: id() };
    await rpc('apply_nutrition_adjustment', denied);
    const fixtureToken = eq(apiTokens.tokenHash, sha256('on_fixture'));
    const [token] = await h.db.select().from(apiTokens).where(fixtureToken);
    await h.db.update(apiTokens).set({ scopes: token.scopes.filter(scope => scope !== 'nutrition:adjust') }).where(fixtureToken);
    await poll();
    expect((await rpc('get_nutrition_status', { request_id: denied.request_id })).state).toBe('failed');
    expect((await native()).json).toMatchObject({ current: targets, last: null, due: true });
    await h.db.update(apiTokens).set({ scopes: token.scopes }).where(fixtureToken);
    await run('apply_nutrition_adjustment', apply);
    expect((await rpc('apply_nutrition_adjustment', apply)).state).toBe('read_back_verified');
    const accepted = (await native()).json;
    expect(accepted).toMatchObject({ due: false, last: { date: today.diary_date, status: 'accepted',
      applied: { energy: before.proposal.energy } } });
    for (const action of ['accept', 'skip'] as const) expect((await decide(action)).status).toBe(409);
    expect((await native()).json.history).toEqual(accepted.history);
    const changed = await preview();
    expect(changed.base).toMatchObject({ water, sodium: 1800, energy: before.proposal.energy });
    expect(changed.eligible).toBe(false);
    const stale = { ...apply, request_id: id() };
    await rpc('apply_nutrition_adjustment', stale);
    await poll();
    expect((await rpc('get_nutrition_status', { request_id: stale.request_id })).state).toBe('conflict');
    await run('rollback_nutrition_adjustment', { ...apply, target_request_id: apply.request_id,
      request_id: id(), expected_revision: changed.revision, preview_hash: changed.preview_hash });
    expect((await preview()).base).toEqual(targets);
    expect((await native()).json).toMatchObject({ current: targets, history: accepted.history });
    expect((await h.db.select().from(nutritionTargets)).find(t => t.effectiveFrom === ago(-3))?.targets).toEqual({ water });
  } finally {
    if (mf) await mf.dispose();
    await new Promise<void>((resolve) => upstream.close(() => resolve()));
    await h.close();
    rmSync(root, { recursive: true, force: true });
  }
}, 120000);
