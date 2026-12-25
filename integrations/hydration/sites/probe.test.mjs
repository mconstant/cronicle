import assert from 'node:assert/strict';
import test from 'node:test';
import {createWorker} from './worker.mjs';
const worker = createWorker({enableHostChallenge: true});

const owner = {'oai-authenticated-user-id': 'visitor-a', 'oai-authenticated-user-email': 'owner@example.test'};
const env = {PROBE_OWNER_EMAIL: owner['oai-authenticated-user-email'],
  PROBE_POLLER_TOKEN: 'fixture', PROBE_POLLER_UNTIL: new Date(Date.now() + 60000).toISOString()};
function post(path, body, headers = {}, bindings = env) {
  return worker.fetch(new Request('https://fixture.test' + path, {
    method: 'POST', headers: {'content-type': 'application/json', ...headers}, body: JSON.stringify(body)
  }), bindings);
}
function rpc(method, params, headers = owner) {
  return post('/mcp', {jsonrpc: '2.0', id: 1, method, params}, headers);
}
test('MCP requires a bound, gateway-identified owner', async () => {
  for (const headers of [{}, {...owner, 'oai-authenticated-user-email':'other@example.test'},
    {'oai-authenticated-user-email':env.PROBE_OWNER_EMAIL}, {'authorization':'Bearer fixture'}]) {
    assert.equal((await rpc('tools/list', {}, headers)).status, 403);
  }
  assert.equal((await post('/mcp', {}, owner, {})).status, 403);
});
test('stateless discovery advertises only the read-only synthetic tool', async () => {
  const discovery = await (await rpc('server/discover', {})).json();
  assert.deepEqual(discovery.result.supportedVersions, ['2026-07-28']);
  assert.deepEqual(discovery.result.capabilities, {tools:{}});
  const {result} = await (await rpc('tools/list', {})).json();
  assert.deepEqual(result.tools.map(t => t.name), ['check_connection']);
  assert.equal(result.tools[0].annotations.readOnlyHint, true);
});
test('check returns a fresh synthetic marker and accepts no drink or identity fields', async () => {
  const call = async (name, args) => (await (await rpc('tools/call', {name, arguments:args})).json()).result;
  const a = (await call('check_connection', {})).content[0].text;
  assert.match(a, /^synthetic-only [a-f0-9-]{36}$/);
  assert.notEqual(a, (await call('check_connection', {})).content[0].text);
  for (const args of [{amount_ml:296}, {owner:true}, [], null]) {
    assert.equal((await call('check_connection', args)).isError, true);
  }
  assert.equal((await call('log_water', {})).isError, true);
});
const challenge = {nonce:'11223344556677889900aabbccddeeff'};
const poller = {'X-Cronicle-Probe':'fixture'};
test('probe echoes only a fixed-format synthetic nonce', async () => {
  assert.deepEqual(await (await post('/probe', challenge, poller)).json(), {synthetic:true, ...challenge});
  for (const body of [{}, {nonce:'unstructured text'}, {...challenge, url:'https://example.test'}]) {
    assert.equal((await post('/probe', body, poller)).status, 400);
  }
});
test('service and visitor capabilities stay separate and temporary', async () => {
  for (const headers of [{}, owner, {...owner,...poller}, {'X-Cronicle-Probe':'incorrect'}]) {
    assert.equal((await post('/probe', challenge, headers)).status, 403);
  }
  for (const bindings of [{}, {...env, PROBE_POLLER_UNTIL:'invalid'}, {...env, PROBE_POLLER_UNTIL:'2000-01-01T00:00:00Z'}]) {
    assert.equal((await post('/probe', challenge, poller, bindings)).status, 410);
  }
});

test('normal published build closes the probe even with stale bindings', async () => {
  const request = new Request('https://fixture.test/probe', {method:'POST', headers:poller});
  assert.equal((await createWorker().fetch(request, env)).status, 410);
});
