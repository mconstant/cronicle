import { sign } from 'node:crypto';
import { setTimeout as sleep } from 'node:timers/promises';

const [product, version, buildNumber, mode = "available"] = process.argv.slice(2);
if (!/^\d+\.\d+\.\d+$/.test(version) || !/^\d+(?:\.\d+){0,2}$/.test(buildNumber)) {
    throw new Error('Expected an Apple version and numeric build number');
}
if (!['watch', 'iphone'].includes(product) || !['available', 'unused'].includes(mode)) throw new Error('Unknown product or operation');
const bundle = product === 'watch' ? 'com.mconstant.cronicle.watch' : 'com.mconstant.cronicle.ios';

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

const apps = await get('apps', { 'filter[bundleId]': bundle });
if (apps.data.length !== 1) throw new Error('Expected one accessible app for ' + bundle);
const appId = apps.data[0].id;
console.log('Checking %s %s (%s) in https://appstoreconnect.apple.com/apps/%s/testflight/ios', bundle, version, buildNumber, appId);

const deadline = Date.now() + 20 * 60 * 1000;
while (true) {
    const { data } = await get('builds', {
        'filter[app]': appId,
        'filter[preReleaseVersion.version]': version,
        'filter[version]': buildNumber
    });
    if (mode === 'unused') {
        if (data.length !== 0) throw new Error('Build number already exists. Use status to verify it before retrying.');
        break;
    }
    if (data.length > 1) throw new Error('Ambiguous build identity');
    if (data.length === 1) {
        const { processingState, expired, buildAudienceType } = data[0].attributes;
        const detail = await get('builds/' + data[0].id + '/buildBetaDetail');
        const state = detail.data.attributes.internalBuildState;
        console.log('Build %s, processing %s, audience %s, internal state %s', data[0].id, processingState, buildAudienceType, state);
        if (expired || ['FAILED', 'INVALID'].includes(processingState) ||
            ['EXPIRED', 'PROCESSING_EXCEPTION', 'MISSING_EXPORT_COMPLIANCE'].includes(state)) {
            throw new Error('Apple reports the build is unavailable');
        }
        if (processingState === 'VALID') {
            if (buildAudienceType !== 'INTERNAL_ONLY') throw new Error('Cannot confirm internal-only audience');
            const groups = await get('betaGroups', { 'filter[builds]': data[0].id, limit: '200' });
            let assignedTesters = 0;
            for (const group of groups.data.filter(item => item.attributes.isInternalGroup)) {
                const testers = await get('betaGroups/' + group.id + '/relationships/betaTesters', { limit: '1' });
                const count = testers.meta?.paging?.total ?? testers.data.length;
                assignedTesters += count;
                console.log('Assigned internal group has %d testers', count);
            }
            if (state === 'IN_BETA_TESTING' && assignedTesters > 0) break;
            if (state === 'READY_FOR_BETA_TESTING' && groups.data.length === 0) {
                const available = await get('apps/' + appId + '/betaGroups', { limit: '200' });
                for (const group of available.data.filter(item => item.attributes.isInternalGroup)) {
                    const testers = await get('betaGroups/' + group.id + '/relationships/betaTesters', { limit: '1' });
                    console.log('Unassigned internal group %s (%s), testers %d', group.attributes.name, group.id,
                        testers.meta?.paging?.total ?? testers.data.length);
                }
            }
        }
    } else {
        console.log('Waiting for the uploaded build to appear');
    }
    if (process.env.VERIFY_ONLY === 'true' || Date.now() + 30000 >= deadline) {
        throw new Error('Apple has not confirmed active internal testing for this build');
    }
    await sleep(30000);
}
