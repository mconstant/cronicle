import { sign } from 'node:crypto';
import { setTimeout as sleep } from 'node:timers/promises';

const [version, buildNumber] = process.argv.slice(2);
const bundle = 'com.mconstant.cronicle.ios';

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
while (Date.now() < deadline) {
    const { data, included = [] } = await get('builds', {
        'filter[app]': appId,
        'filter[preReleaseVersion.platform]': 'IOS',
        'filter[preReleaseVersion.version]': version,
        'filter[version]': buildNumber,
        include: 'buildBetaDetail,betaGroups',
        'fields[betaGroups]': 'name,isInternalGroup'
    });
    if (data.length > 1) throw new Error('Ambiguous build identity');
    if (data.length === 1) {
        const { processingState, expired, buildAudienceType } = data[0].attributes;
        const detail = included.find(item => item.type === 'buildBetaDetails');
        const state = detail?.attributes.internalBuildState;
        console.log('Build %s, processing %s, audience %s, internal state %s', data[0].id, processingState, buildAudienceType, state);
        if (expired || ['FAILED', 'INVALID'].includes(processingState) ||
            ['EXPIRED', 'PROCESSING_EXCEPTION', 'MISSING_EXPORT_COMPLIANCE'].includes(state)) {
            throw new Error('Apple reports the build is unavailable');
        }
        if (processingState === 'VALID') {
            if (buildAudienceType !== 'INTERNAL_ONLY') throw new Error('Cannot confirm internal-only audience');
            for (const group of included.filter(item => item.type === 'betaGroups' && item.attributes.isInternalGroup)) {
                const testers = await get('betaGroups/' + group.id + '/relationships/betaTesters', { limit: '1' });
                const count = testers.meta?.paging?.total ?? testers.data.length;
                console.log('Assigned internal group %s, testers %d', group.attributes.name, count);
                if (count > 0 && state === 'IN_BETA_TESTING') process.exit(0);
            }
        }
    } else {
        console.log('Waiting for the uploaded build to appear');
    }
    await sleep(30000);
}
throw new Error('Internal tester availability has not been confirmed within 20 minutes');
