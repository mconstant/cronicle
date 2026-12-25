// Serve only behind the owner-private Sites dispatch. It authenticates visitors
// and consumes OAI-Sites-Authorization before invoking this Worker.
const tool = {
  name: 'check_connection',
  description: 'Return a fresh synthetic connection marker. No diary access.',
  inputSchema: {type: 'object', properties: {}, additionalProperties: false},
  annotations: {readOnlyHint: true, destructiveHint: false, openWorldHint: false}
};
const headers = {'cache-control': 'no-store'};
const json = (value, status = 200) => Response.json(value, {status, headers});
const denied = () => new Response(null, {status: 403, headers});
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);

function mcp(message) {
  if (!object(message) || message.jsonrpc !== '2.0' ||
      !['string', 'number'].includes(typeof message.id) || typeof message.method !== 'string') {
    return json({jsonrpc:'2.0', id:null, error:{code:-32600, message:'Invalid request'}}, 400);
  }
  const envelope = {jsonrpc:'2.0', id:message.id};
  let result;
  switch (message.method) {
    case 'server/discover':
      result = {supportedVersions:['2026-07-28'], capabilities:{tools:{}},
        serverInfo:{name:'cronicle-connection', version:'1'}};
      break;
    case 'tools/list':
      result = {tools:[tool]};
      break;
    case 'tools/call': {
      const {name, arguments:args = {}} = message.params ?? {};
      const valid = name === tool.name && object(args) && Object.keys(args).length === 0;
      result = {content:[{type:'text', text:valid ? 'synthetic-only ' + crypto.randomUUID() : 'Unsupported tool or arguments.'}], isError:!valid};
      break;
    }
    default:
      return json({...envelope, error:{code:-32601, message:'Unknown method'}});
  }
  return json({...envelope, result});
}

export function createWorker({enableHostChallenge = false} = {}) {
  return {async fetch(request, env) {
    const path = new URL(request.url).pathname;
    const id = request.headers.get('oai-authenticated-user-id');
    const email = request.headers.get('oai-authenticated-user-email');
    if (path === '/probe') {
      if (!enableHostChallenge || !env.PROBE_POLLER_TOKEN || !(Date.now() < Date.parse(env.PROBE_POLLER_UNTIL))) {
        return new Response(null, {status:410, headers});
      }
      if (id || email || request.headers.get('X-Cronicle-Probe') !== env.PROBE_POLLER_TOKEN) return denied();
    } else {
      if (!id || !email || email !== env.PROBE_OWNER_EMAIL) return denied();
      if (path === '/' && request.method === 'GET') {
        return new Response('Cronicle connection check\nUse check_connection in the private plugin. Synthetic only.\n',
          {headers:{...headers, 'content-type':'text/plain; charset=utf-8'}});
      }
      if (path !== '/mcp') return new Response(null, {status:404});
    }
    if (request.method !== 'POST') return new Response(null, {status:405, headers:{allow:'POST'}});
    if (!request.headers.get('content-type')?.startsWith('application/json')) return new Response(null, {status:415});
    let body;
    try { body = await request.json(); }
    catch { return json({jsonrpc:'2.0', id:null, error:{code:-32700, message:'Invalid JSON'}}, 400); }
    if (path === '/mcp') return mcp(body);
    if (!object(body) || Object.keys(body).length !== 1 || typeof body.nonce !== 'string' ||
        !/^[a-f0-9]{32}$/.test(body.nonce)) return json({error:'Invalid challenge'}, 400);
    return json({synthetic:true, nonce:body.nonce});
  }};
}
