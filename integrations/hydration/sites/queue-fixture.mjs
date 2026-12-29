import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { bridgeFetch } from './bridge.mjs';

// Run the same single-statement SQL and transactional D1 batches against SQLite.
export function fixture() {
  const sql = new DatabaseSync(':memory:');
  sql.exec(readFileSync(new URL('./drizzle/0000_water_queue.sql', import.meta.url), 'utf8'));
  const env = {
    DB: {
      prepare(query) {
        return {
          bind(...args) {
            return () => sql.prepare(query).all(...args);
          }
        };
      },
      async batch(commands) {
        sql.exec('BEGIN');
        try {
          const result = commands.map((run) => ({ results: run() }));
          sql.exec('COMMIT');
          return result;
        } catch (error) {
          sql.exec('ROLLBACK');
          throw error;
        }
      }
    },
    WATER_TIMEZONE: 'America/New_York',
    NUTRITION_TIMEZONE: 'America/New_York',
    WATER_MODE: 'active',
    WATER_OWNER_ID: 'owner',
    WATER_POLLER_TOKEN: 'fixture',
    WATER_REPLAY_KEY: 'test replay key',
    WATER_QUEUE_TTL_SECONDS: '900',
    WATER_STATUS_READ: 'approved'
  };
  const owner = { 'oai-authenticated-user-id': 'owner' };
  const poller = { 'x-cronicle-poller': 'fixture', 'x-cronicle-owner': 'owner' };
  let now = Date.parse('2026-11-01T05:30:00Z');
  const post = async (path, body, headers) =>
    bridgeFetch(
      new Request('https://fixture.test' + path, {
        method: 'POST',
        headers: { ...headers, 'content-type': 'application/json' },
        body: JSON.stringify(body)
      }),
      env,
      () => now
    );
  const rpc = async (method, params, headers = owner) =>
    (await post('/mcp', { jsonrpc: '2.0', id: 1, method, params }, headers)).json();
  const call = async (name, args) => (await rpc('tools/call', { name, arguments: args })).result;
  const payload = { request_id: crypto.randomUUID(), amount_ml: 296, diary_date: '2026-11-01' };
  return {
    env,
    sql,
    call,
    rpc,
    payload,
    owner,
    poller,
    post,
    advance(ms) {
      now += ms;
    },
    claim: async () => (await post('/worker/claim', {}, poller)).json(),
    ack: async (body) => post('/worker/ack', body, poller),
    log: async (args = payload) => call('log_water', args),
    status: async () =>
      (await call('get_water_log_status', { request_id: payload.request_id })).structuredContent
  };
}
