import { nutrition } from './nutrition.mjs';
// This entry is staged only for the explicitly selected bridge build.
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const dayMs = 86400000;
const maxAttempts = 5;
const dateFormat = (env) => new Intl.DateTimeFormat('en-CA', {
  timeZone: env.WATER_TIMEZONE || 'UTC',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit'
});
const uuidProperty = { type: 'string', format: 'uuid' };
const schema = (properties) => ({
  type: 'object',
  properties,
  required: Object.keys(properties),
  additionalProperties: false
});
const logTool = {
  name: 'log_water',
  description:
    'Queue plain water the owner already consumed. In authorized diary AUTO, a clear intake report is enough to log it. Otherwise require approval. Clarify unclear volume, units or local date. Reuse the original UUID, mL and date on retry.',
  inputSchema: schema({
    amount_ml: { type: 'integer', minimum: 1, maximum: 5000 },
    diary_date: { type: 'string', format: 'date' },
    request_id: uuidProperty
  }),
  annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: false }
};
const statusTool = {
  name: 'get_water_log_status',
  description: 'Look up one request by its original UUID.',
  inputSchema: schema({ request_id: uuidProperty }),
  annotations: { readOnlyHint: true }
};
const reply = (body, status = 200) =>
  Response.json(body, { status, headers: { 'cache-control': 'no-store' } });
const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const isId = (value) => typeof value === 'string' && uuid.test(value);
const keysMatch = (value, keys) =>
  isObject(value) &&
  Object.keys(value).length === keys.length &&
  keys.every((key) => Object.hasOwn(value, key));

function shiftDay(day, count) {
  return new Date(Date.parse(day + 'T00:00:00Z') + count * dayMs).toISOString().slice(0, 10);
}
function validDrink(args, today) {
  return (
    keysMatch(args, ['amount_ml', 'diary_date', 'request_id']) &&
    Number.isInteger(args.amount_ml) &&
    args.amount_ml >= 1 &&
    args.amount_ml <= 5000 &&
    isId(args.request_id) &&
    typeof args.diary_date === 'string' &&
    /^\d{4}-\d{2}-\d{2}$/.test(args.diary_date) &&
    args.diary_date <= today &&
    args.diary_date >= shiftDay(today, -6) &&
    shiftDay(args.diary_date, 0) === args.diary_date
  );
}
async function payloadTag(key, id, args) {
  const encode = (s) => new TextEncoder().encode(s);
  const hmac = await crypto.subtle.importKey('raw', encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, [
    'sign'
  ]);
  const tag = await crypto.subtle.sign(
    'HMAC',
    hmac,
    encode(JSON.stringify([id, args.diary_date, args.amount_ml]))
  );
  return Array.from(new Uint8Array(tag), (b) => b.toString(16).padStart(2, '0')).join('');
}
const cleared = 'amount_ml=NULL, diary_date=NULL, lease_id=NULL';
function maintenance(env, now) {
  return [
    env.DB.prepare('DELETE FROM water_jobs WHERE purge_day <= ?').bind(dateFormat(env).format(now)),
    env.DB.prepare(
      `UPDATE water_jobs SET state=CASE WHEN attempts=0 THEN 'expired' ELSE 'needs_review' END, ${cleared}
      WHERE state IN ('leased','queued') AND
      (expires_at <= ? OR (attempts >= ? AND available_at <= ?))`
    ).bind(now, maxAttempts, now)
  ];
}
function receipt(row, request_id) {
  const result = { request_id, state: row?.state ?? 'unknown', healthkit: 'unverified' };
  if (row?.state === 'diary_recorded') result.entry_id = row.entry_id;
  return result;
}
const failure = (message) => ({ isError: true, content: [{ type: 'text', text: message }] });
const success = (result) => ({
  structuredContent: result,
  content: [{ type: 'text', text: JSON.stringify(result) }]
});

async function toolCall(env, params, clock) {
  const args = params?.arguments;
  if (!isId(args?.request_id)) return failure('Expected a UUID request_id.');
  const id = args.request_id.toLowerCase();
  const owner = env.WATER_OWNER_ID;
  const query = env.DB.prepare(
    'SELECT state, entry_id, payload_tag FROM water_jobs WHERE owner=? AND request_id=?'
  ).bind(owner, id);
  const now = clock();
  if (
    params.name === statusTool.name &&
    env.WATER_STATUS_READ === 'approved' &&
    keysMatch(args, ['request_id'])
  ) {
    const result = await env.DB.batch([...maintenance(env, now), query]);
    return success(receipt(result.at(-1).results[0], id));
  }
  const today = dateFormat(env).format(now);
  if (params.name !== logTool.name || !validDrink(args, today))
    return failure('Invalid tool or water request.');
  const tag = await payloadTag(env.WATER_REPLAY_KEY, id, args);
  const insert = env.DB.prepare(
    `INSERT INTO water_jobs
    (request_id, owner, payload_tag, amount_ml, diary_date, state, expires_at, purge_day, available_at)
    SELECT ?,?,?,?,?,'queued',?,?,? WHERE ? = 'active' AND (SELECT count(*) FROM water_jobs) < 512
    ON CONFLICT(request_id) DO NOTHING`
  ).bind(
    id,
    owner,
    tag,
    args.amount_ml,
    args.diary_date,
    now + Number(env.WATER_QUEUE_TTL_SECONDS) * 1000,
    shiftDay(today, 7),
    now,
    env.WATER_MODE ?? 'paused'
  );
  const result = await env.DB.batch([...maintenance(env, now), insert, query]);
  const row = result.at(-1).results[0];
  if (!row && env.WATER_MODE !== 'active') return failure('Water logging is paused.');
  if (!row) return failure('Queue unavailable or full. Retain the original UUID and values.');
  if (row.payload_tag !== tag) return failure('Request conflict. This UUID already has a different payload.');
  return success(receipt(row, id));
}

async function service(env, path, body, now) {
  let command;
  const owner = env.WATER_OWNER_ID;
  if (path === '/worker/claim' && keysMatch(body, [])) {
    if (env.WATER_MODE !== 'active') {
      await env.DB.batch(maintenance(env, now));
      return reply({ job: null });
    }
    command = env.DB.prepare(
      `UPDATE water_jobs SET state='leased', attempts=attempts+1,
      lease_id=?, available_at=min(?,expires_at)
      WHERE request_id=(SELECT request_id FROM water_jobs WHERE owner=? AND state IN ('queued','leased')
        AND available_at<=? AND expires_at>? AND attempts<? ORDER BY expires_at,request_id LIMIT 1)
      RETURNING request_id,amount_ml,diary_date,lease_id,available_at AS lease_until,expires_at`
    ).bind(crypto.randomUUID(), now + 60000, owner, now, now + 20000, maxAttempts);
  } else if (path === '/worker/ack' && isId(body?.request_id) && isId(body?.lease_id)) {
    const { outcome, request_id, lease_id } = body;
    const recorded = outcome === 'diary_recorded';
    if (
      !keysMatch(
        body,
        recorded ? ['request_id', 'lease_id', 'outcome', 'entry_id'] : ['request_id', 'lease_id', 'outcome']
      ) ||
      (recorded ? !isId(body.entry_id) : !['retry', 'failed', 'needs_review'].includes(outcome))
    ) {
      return reply({ error: 'Invalid acknowledgment' }, 400);
    }
    const where =
      " WHERE owner=? AND request_id=? AND state='leased' AND lease_id=? AND available_at>? AND expires_at>? RETURNING state";
    const fence = [owner, request_id, lease_id, now, now];
    if (outcome === 'retry') {
      command = env.DB.prepare(
        `UPDATE water_jobs SET state='queued',lease_id=NULL,
        available_at=? + min(60000,5000 * (1 << (attempts-1)))` + where
      ).bind(now, ...fence);
    } else {
      command = env.DB.prepare(
        `UPDATE water_jobs SET state=CASE WHEN ?='failed' AND attempts>1 THEN 'needs_review' ELSE ? END,
        entry_id=?, ${cleared}` + where
      ).bind(outcome, outcome, recorded ? body.entry_id : null, ...fence);
    }
  } else {
    return reply({ error: 'Invalid worker request' }, 400);
  }
  const result = await env.DB.batch([...maintenance(env, now), command]);
  const row = result.at(-1).results[0];
  if (path === '/worker/claim') return reply({ job: row ?? null });
  return row ? reply({ state: row.state }) : reply({ error: 'Lease is no longer current' }, 409);
}

function toolCheckPage() {
  const nonce = crypto.randomUUID();
  const html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cronicle tool check</title>
<style nonce="${nonce}">
  :root { color-scheme: light dark; font: 100%/1.55 system-ui, sans-serif; }
  body { margin: 0 auto; max-width: 36rem; padding: 2rem 1.25rem; }
  h1 { font-size: 1.6rem; } p { font-weight: 600; } ul { padding-left: 1.5rem; }
</style></head><body><main><h1>Cronicle tool check</h1>
<p id="result" role="status">Checking which tools this Site offers…</p>
<ul id="tools"></ul>
<noscript>Enable JavaScript in this browser to run the tool check.</noscript>
</main><script nonce="${nonce}">
(async () => {
  const result = document.getElementById('result');
  try {
    const response = await fetch('/mcp', {
      method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list', params: {} })
    });
    if (!response.ok) {
      result.textContent = 'Tool check failed (HTTP ' + response.status + ').';
      return;
    }
    const rpc = await response.json();
    const tools = rpc?.result?.tools;
    if (rpc.jsonrpc !== '2.0' || rpc.id !== 1 || !Array.isArray(tools) ||
        !tools.every(tool => typeof tool?.name === 'string')) {
      throw new Error();
    }
    const names = tools.map(tool => tool.name);
    const meals = names.includes('log_meal');
    const receipts = names.includes('get_nutrition_status');
    result.textContent = meals && receipts ? 'Site offers food logging and receipt checks.'
      : meals ? 'Site offers food logging. Receipt checks are unavailable.'
      : receipts ? 'Site offers receipt checks. Food logging is unavailable.'
      : 'Food logging and receipt checks are unavailable on this Site.';
    const list = document.getElementById('tools');
    for (const name of names) {
      const item = document.createElement('li');
      item.textContent = name;
      list.append(item);
    }
  } catch {
    result.textContent = 'The Site’s tool list could not be read.';
  }
})();
</script></body></html>`;
  return new Response(html, {
    headers: {
      'content-type': 'text/html; charset=utf-8',
      'cache-control': 'private, no-store',
      'content-security-policy': `default-src 'none'; script-src 'nonce-${nonce}'; style-src 'nonce-${nonce}'; connect-src 'self'; base-uri 'none'; form-action 'none'`,
      'referrer-policy': 'no-referrer',
      'x-content-type-options': 'nosniff'
    }
  });
}

export async function bridgeFetch(request, env, clock = Date.now) {
  const path = new URL(request.url).pathname;
  if (path === '/owner-binding' && request.method === 'GET') {
    const visitor = request.headers.get('oai-authenticated-user-id');
    if (
      !visitor ||
      !env.PROBE_OWNER_EMAIL ||
      request.headers.get('oai-authenticated-user-email') !== env.PROBE_OWNER_EMAIL
    ) {
      return reply({ error: 'Forbidden' }, 403);
    }
    return reply({ site_scoped_owner_id: visitor });
  }
  const nutritionRoute = ['/worker/nutrition/claim', '/worker/nutrition/ack'].includes(path);
  const repairRoute = path === '/worker/nutrition/repair';
  const serviceRoute = repairRoute || nutritionRoute || ['/worker/claim', '/worker/ack'].includes(path);
  if (!serviceRoute && !['/mcp', '/', '/tool-check'].includes(path)) return reply({ error: 'Unknown route' }, 404);
  const ttl = Number(env.WATER_QUEUE_TTL_SECONDS);
  if (
    !env.DB ||
    !env.WATER_OWNER_ID ||
    !env.WATER_POLLER_TOKEN ||
    !env.WATER_REPLAY_KEY ||
    !Number.isInteger(ttl) ||
    ttl < 120 ||
    ttl > 3600
  )
    return reply({ error: 'Bridge disabled' }, 503);
  const visitor = request.headers.get('oai-authenticated-user-id');
  if (repairRoute) {
    const token = env.NUTRITION_REPAIR_TOKEN;
    if (visitor || request.headers.has('oai-authenticated-user-email') || !token ||
        !env.NUTRITION_REPAIR_DATE || token === env.WATER_POLLER_TOKEN || token === env.NUTRITION_POLLER_TOKEN ||
        request.headers.get('x-cronicle-owner') !== env.WATER_OWNER_ID || request.headers.get('x-cronicle-repair') !== token)
      return reply({ error: 'Forbidden' }, 403);
  } else if (serviceRoute) {
    if (
      visitor ||
      request.headers.has('oai-authenticated-user-email') ||
      request.headers.get('x-cronicle-owner') !== env.WATER_OWNER_ID ||
      (nutritionRoute &&
        (!env.NUTRITION_POLLER_TOKEN || env.NUTRITION_POLLER_TOKEN === env.WATER_POLLER_TOKEN)) ||
      request.headers.get('x-cronicle-poller') !==
        (nutritionRoute ? env.NUTRITION_POLLER_TOKEN : env.WATER_POLLER_TOKEN)
    )
      return reply({ error: 'Forbidden' }, 403);
  } else if (visitor !== env.WATER_OWNER_ID) return reply({ error: 'Forbidden' }, 403);
  if (path === '/tool-check') {
    return request.method === 'GET' ? toolCheckPage() : reply({ error: 'Expected GET' }, 405);
  }
  if (path === '/' && request.method === 'GET') {
    const view = { service: 'Cronicle water', accepting: env.WATER_MODE === 'active' };
    if (env.WATER_STATUS_READ === 'approved') {
      const totals = env.DB.prepare(
        'SELECT state,COUNT(*) AS count FROM water_jobs WHERE owner=? GROUP BY state'
      ).bind(env.WATER_OWNER_ID);
      try {
        const result = await env.DB.batch([...maintenance(env, clock()), totals]);
        view.counts = Object.fromEntries(result.at(-1).results.map((row) => [row.state, row.count]));
      } catch {
        return reply({ error: 'Queue status unavailable' }, 503);
      }
    }
    return reply(view);
  }
  if (request.method !== 'POST') return reply({ error: 'Expected POST' }, 405);
  if (request.headers.get('content-type')?.split(';')[0] !== 'application/json')
    return reply({ error: 'Expected JSON' }, 415);
  let body;
  try {
    body = await request.json();
  } catch {
    return reply({ error: 'Invalid JSON' }, 400);
  }
  try {
    if (repairRoute) return await nutrition.repair(env, body, clock());
    if (nutritionRoute) return await nutrition.service(env, path, body, clock());
    if (serviceRoute) return await service(env, path, body, clock());
    if (!isObject(body) || body.jsonrpc !== '2.0' || !['string', 'number'].includes(typeof body.id)) {
      return reply({ jsonrpc: '2.0', id: null, error: { code: -32600, message: 'Invalid request' } }, 400);
    }
    const envelope = { jsonrpc: '2.0', id: body.id };
    let result;
    switch (body.method) {
      case 'server/discover':
        result = { supportedVersions: ['2026-07-28'], capabilities: { tools: {} } };
        break;
      case 'tools/list':
        result = {
          tools: [
            logTool,
            ...(env.WATER_STATUS_READ === 'approved' ? [statusTool] : []),
            ...nutrition.tools(env)
          ]
        };
        break;
      case 'tools/call':
        result = nutrition.recognizes(body.params?.name)
          ? await nutrition.call(env, body.params, clock())
          : await toolCall(env, body.params, clock);
        break;
      default:
        return reply({ ...envelope, error: { code: -32601, message: 'Unknown method' } });
    }
    return reply({ ...envelope, result });
  } catch {
    return reply({ error: 'Queue operation unconfirmed. Retain the original UUID and values.' }, 503);
  }
}
