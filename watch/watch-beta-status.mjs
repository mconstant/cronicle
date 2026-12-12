import { sign } from 'node:crypto';

const [version, buildNumber] = process.argv.slice(2);
if (!/^\d+\.\d+\.\d+$/.test(version) || !/^\d+(?:\.\d+){0,2}$/.test(buildNumber)) {
    throw new Error('Expected an Apple version and numeric build number');
}
const bundle = 'com.mconstant.cronicle.watch';

function encode(value) {
    return Buffer.from(JSON.stringify(value)).toString('base64url');
}

async function get(path, params = {}) {
    const now = Math.floor(Date.now() / 1000);
    const header = encode({ alg: 'ES256', kid: process.env.ASC_KEY_ID, typ: 'JWT' });
    const claims = encode({ iss: process.env.ASC_ISSUER_ID, iat: now, exp: now + 300, aud: 'appstoreconnect-v1' });
    const payload = header + '.' + claims;
    const signature = sign('sha256', Buffer.from(payload), {
        key: process.env.ASC_PRIVATE_KEY, dsaEncoding: 'ieee-p1363'
    }).toString('base64url');
    const url = new URL('/v1/' + path, 'https://api.appstoreconnect.apple.com');
    url.search = new URLSearchParams(params);
    const response = await fetch(url, {
        headers: { Authorization: 'Bearer ' + payload + '.' + signature },
        signal: AbortSignal.timeout(30000)
    });
    const body = await response.json();
    if (!response.ok) throw new Error(path + ' HTTP ' + response.status + ' ' + JSON.stringify(body.errors));
    return body;
}

async function readListing(bundleId, release, build) {
    const apps = await get('apps', {'filter[bundleId]': bundleId, 'fields[apps]': 'name'});
    if (apps.data.length !== 1) throw new Error('App lookup failed');
    const app = apps.data[0];
    const builds = await get('builds', {'filter[app]': app.id, 'filter[preReleaseVersion.version]': release, 'filter[version]': build});
    if (builds.data.length !== 1) throw new Error('Build lookup failed');
    const candidate = builds.data[0];
    const detail = await get('builds/' + candidate.id + '/buildBetaDetail');
    const groups = await get('betaGroups', {'filter[builds]': candidate.id, limit: '200'});
    const testers = new Set();
    for (const group of groups.data.filter(group => group.attributes.isInternalGroup)) {
        const members = await get('betaGroups/' + group.id + '/relationships/betaTesters', {limit: '200'});
        for (const member of members.data) testers.add(member.id);
    }
    console.log('%s | %s | %s (%s) | %s | expired=%s | internal testers=%d',
        app.attributes.name, app.id, release, build, detail.data.attributes.internalBuildState, candidate.attributes.expired, testers.size);
    return testers;
}

const phone = await readListing('com.mconstant.cronicle.ios', '1.13.0', '106.1');
const watch = await readListing(bundle, version, buildNumber);
console.log('Tester records assigned to both builds: %d', [...phone].filter(id => watch.has(id)).length);
