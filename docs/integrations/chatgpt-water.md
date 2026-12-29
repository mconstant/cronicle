# Hydration from ChatGPT

The [conversational nutrition candidate](chatgpt-nutrition.md) adds separately granted tools to this private Sites path. The water-only installation and its grants continue to work.


First discover the account, chat surface and available tools. Ask for discovery
without submitting a drink. On a personal account, look under **Plugins →
Personal → Created by you** for the private Sites plugin. On a workspace that
permits custom MCP writes, the v1.15.0 OAuth adapter has a separate setup below.
Verify web text, iPhone text and voice independently.

## Sites capability matrix

| Gate | Evidence from the synthetic trial and subsequent installation, December 25, 2026 |
| --- | --- |
| Account and audience | One Cloudflare Site registered and privately published. Native access policy listed one owner, no groups or external visitors. Retain the ID in the owner's Site settings and private source checkout. |
| Native MCP | Sites returned an associated plugin ID and MCP resource. The tested manifest declares `"capabilities": ["mcp"]`. Stateless JSON-RPC `POST /mcp` serves `server/discover` (2026-07-28), `tools/list` and `tools/call`. Worker fixtures list only `check_connection`. |
| Chat surfaces | The owner reported that the requested personal ChatGPT web text connection check passed. This was a synthetic tool call. iPhone text and voice are unverified. |
| Actual Vultr host | Outbound verified TLS POST returned HTTP 200 and the exact random nonce. Anonymous and poller-only probes got 401. Service-only and wrong-poller probes got 403. Service identity calling MCP got 401. The Worker unit test rejects a different verified email; an actual second-account login is untested. |
| Hosted queue and Vultr fixture | The signed-in owner queued the fixed synthetic request. D1 showed one queued row. Vultr claimed and acknowledged it over outbound HTTPS (both 200). Its isolated loopback SQLite diary had exactly one entry. The entry ID matched the D1 receipt, and D1 had cleared the amount and date. |
| Rehearsal cleanup | The operator removed the fixture row, verified zero remaining rows, restored the original private probe and detached D1. Sites listed zero database bindings and only the pre-existing owner-email setting. The former credentials received 403 on claim and both fixture routes. |
| Stop/revocation | Removing the temporary settings and immediately redeploying the saved version still returned 200 with the old secret. A fresh build with the probe disabled at build time returned 410 from Vultr. The temporary settings were removed; the original Site service credential was not rotated. |
| Diary network | Observed the existing loopback 13080 listener, Serve HTTPS 443 and Funnel off. The connection probe used no diary origin, token or hydration method. The subsequent private bridge deployment used D1 and an outbound worker. |
| Live diary delivery | After activation, the worker acknowledged a live request with a validated OpenNutrition entry ID. The hosted row showed `diary_recorded` with amount, date and lease cleared. A visual check in the diary is a separate acceptance step. |
| Physical Apple Health | Requires an iPhone check of the OpenNutrition source and the matching daily total. A diary receipt supplies no device evidence. |
| Remaining gates | Local D1, lease/replay, capacity, expiry and pause fixtures passed. The hosted synthetic rehearsal passed. A subsequent approved installation verified backup restoration, private app health, worker stability across poll intervals and private MCP publication. See the independent live delivery and physical-device evidence above. |

**Paste into a new personal ChatGPT web chat** after selecting the Site's plugin:

> Discover the tools available from my private Cronicle connection check plugin.
> Call check_connection once with empty arguments. Show the synthetic-only marker
> from the tool result. If you cannot invoke the tool, tell me what is missing.
> Process no drinks and save nothing in my ledger or shared notes.

Install or connect the existing plugin, then check the actual tool invocation
and fresh marker in that chat. Try each additional surface separately. If the
plugin cannot be used, continue with the private native OpenNutrition app.
A local Codex MCP client with verified private access is another option.
Keep water-only writes and native HealthKit verification separately authorized.
[Site-hosted plugins](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites)
· [Remote custom MCP eligibility](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

### Repeat the synthetic connection proof

1. Reuse the same owner-private Site and its native source repository. Verify
   ownership and access lists in Sites. Use the Worker ESM starter and set the
   private runtime secret `PROBE_OWNER_EMAIL` to the owner's verified Sites
   email. The gateway supplies a site-scoped visitor ID and verified email.
   The Worker requires both and matches the bound email. Run only behind private
   Sites dispatch.
2. From Cronicle, run `node --test integrations/hydration/sites/probe.test.mjs`,
   then `python3 integrations/hydration/sites/stage.py PRIVATE_CHECKOUT`.
   This stages the same tested Worker in the native checkout. Use its
   `bash scripts/build.sh` and `node scripts/validate-artifact.mjs` checks,
   push through the Sites source workflow, and deploy the resulting archive
   with the owner-private publish action. The default build closes the host
   challenge. Keep Site IDs, deployment settings and secrets out of Cronicle.
3. To repeat the outbound trial, get separate permission for one temporary
   poller secret. Set `PROBE_POLLER_TOKEN` and a short UTC ISO timestamp in
   `PROBE_POLLER_UNTIL` using private runtime settings. Stage with
   `--enable-host-challenge` and privately republish. From the actual Vultr
   host run `python3 integrations/hydration/sites/check_host.py`. Copy the
   exact published origin from Sites settings. Enter the existing Site-specific
   service token and separate poller secret at the hidden terminal prompts.
   Dispatch consumes `OAI-Sites-Authorization`; it supplies no visitor identity.
   If supported service access is missing, stop. Separate approval is required
   for creation or rotation. Never paste a token into chat or a shell argument.
4. Remove the temporary poller settings, stage the default build and privately
   republish. Run the same client with `--expect-revoked`; expect 410 on the
   authenticated closed route. A successful settings update alone does not
   establish revocation. If the owner wants to retire the whole test, disconnect
   the plugin and unpublish the Site in its settings. Leave the diary alone.

### Outbound bridge candidate

The published proof still serves only `check_connection`. The branch also contains
a separate, opt-in bridge build. It accepts the owner's water request into D1.
An unprivileged worker on Vultr polls the fixed HTTPS Site origin, calls the
private OpenNutrition origin, validates the diary receipt and acknowledges its
lease. Only the worker holds the water-only diary token. This design needs no
incoming Vultr port or personal Sites tunnel. [Tunnel availability](https://help.openai.com/en/articles/20001606-connecting-chatgpt-sites-to-private-services-with-tunnels)

The local D1 rehearsal stages the Worker, applies its migration and runs the
Python worker against a fixture diary. After one write, it drops the ack and
expires the lease. A retry with the original UUID, date and mL returns the same
entry. Separate tests exercise the upstream v0.3.3 patch against an isolated
database. In the hosted trial, Sites applied the queue migration and the signed-in
owner submitted one fixed request through a temporary fixture-only entry point.
The production worker code ran once on Vultr with the real Site transport and
a fixture diary. The hosted trial exercised normal delivery. Lost-ack replay
was tested locally. After the rehearsal, an approved persistent worker stayed active across poll intervals. A real diary write and a physical Apple Health sample each require their own verification.

#### Privacy decision before live data

| Data or permission | Proposed handling |
| --- | --- |
| Pending request | One site-scoped owner ID, UUID, integer mL, owner-local diary date, keyed payload fingerprint, queue state, attempts, lease ID and timing. No diary token or diary origin travels to Sites. |
| Delivery lifetime | The owner must select 120–3600 seconds. The synthetic rehearsal uses 900 seconds. A 60-second lease and up to five attempts fit within this window; delivery also requires an eligible local date. |
| Completion and replay | On confirmed ack or terminal failure, clear amount, date and lease ID. Keep UUID, owner, fingerprint, state, timing/counters and the validated diary entry ID, if any, until the seventh subsequent midnight in the configured zone. An unknown or expired UUID requires private reconciliation before any retry. |
| Access | One fixed gateway visitor can submit. Optional owner-only status by exact UUID and owner-only aggregate queue counts require a separate choice. The poller uses the existing Site service credential and a separate poller credential bound to that owner. No diary-summary scope. |
| Cleanup and backups | D1 transactions enforce delivery deadlines and run cleanup during claims, acknowledgments, writes and authorized status reads. An idle worker polls every 15 seconds. During total inactivity physical cleanup waits until the next operation. Database deletion does not erase chat history or provider backups. Cloudflare documents 7- or 30-day Time Travel depending on plan; the underlying Sites plan and backup controls for this account are unverified. [D1 recovery](https://developers.cloudflare.com/d1/reference/time-travel/) |

An owner-private Site still sends consumption data through ChatGPT and hosted
infrastructure outside the tailnet. Agree on the fields, exact queue lifetime,
status access and cleanup/backup limits before enabling real requests. If
wall-clock erasure during an outage is required, keep real data out until a
supported independent cleanup path has been verified. Exclude clinical records
and HIPAA-defined PHI. Keep raw requests, tokens and personal history out of
logs, shared notes, exports and issues. Plus/Pro hosting is currently included
through January 31, 2027; building counts toward Codex usage. Account-specific
limits and later pricing need review before deployment. [Sites terms](https://openai.com/policies/chatgpt-sites-terms/)
· [Privacy responsibilities](https://help.openai.com/en/articles/20001340-complying-with-data-protection-laws-for-chatgpt-sites)
· [Usage and pricing](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites)

#### Stage and operate after separate approval

1. Use `python3 integrations/hydration/sites/stage.py --bridge PRIVATE_CHECKOUT`
   in the existing owner's private Worker ESM checkout. The script stages the
   tested Worker, declares the dedicated D1 binding `DB`, and copies the ordered
   migration and journal into `drizzle/`. Verify the migration is included in
   the native Sites archive. A failed publish may already have applied it.
   Reuse the same Site and existing native source workflow. Start paused.
2. Keep `PROBE_OWNER_EMAIL` bound to the verified owner in runtime settings.
   After an approved private staging deployment the owner can visit
   `/owner-binding` while signed in to obtain the Site-scoped visitor ID.
   Configure `WATER_OWNER_ID` with that same ID on both ends. Set independent
   high-entropy secrets `WATER_POLLER_TOKEN` and `WATER_REPLAY_KEY` in Sites.
   Keep the replay key stable throughout the retained replay window.
   Set the agreed `WATER_QUEUE_TTL_SECONDS`; only enable `WATER_STATUS_READ=approved`
   if the owner opts into status. Set `WATER_MODE=active` only for an
   approved run. Use the native private publication action. Verify the audience
   and actual runtime after any settings change.
3. For an approved worker installation, put `diary.py`, `poller.py` and a
   venv with the pinned hydration requirements in root-owned
   `/opt/cronicle-water`. Supply `WATER_SITE_ORIGIN`, `WATER_DIARY_URL` and
   `WATER_OWNER_ID` in the private `/etc/cronicle-water/worker.env`. Use the
   owner's exact private HTTPS diary origin. Put the water-only diary token,
   existing Site service token, and narrow poller secret into the mode-0600
   files referenced by the [opt-in unit](../../integrations/hydration/sites/cronicle-water-worker.service).
   The dynamic service user copies each systemd credential into a mode-0700
   runtime directory at startup. The copies have mode 0600 even when systemd
   supplies the source with group-read permission. Check the unit with
   `systemd-analyze verify` on the target before enabling it. After startup,
   run `systemctl show cronicle-water-worker -p MainPID -p NRestarts -p ActiveState`
   twice, at least 30 seconds apart. Confirm an active worker with a stable
   nonzero PID and restart count.
   For a hosted synthetic rehearsal use a fixture diary and fixture diary token.
4. Check the worker's service status, authenticated Site status, queue state,
   private diary health, loopback binding and Serve 443. A healthy process
   alone cannot confirm delivery. An offline worker leaves requests pending.
   The worker posts only to the fixed v1.15 water endpoint, refuses redirects
   and checks the receipt fields. It retries uncertain delivery with the
   original payload. A stale ack cannot commit a different lease.
5. To pause, publish with `WATER_MODE=paused`. Verify refusal of a new
   synthetic enqueue and claim. Existing in-flight calls can still finish.
   Stop the worker, reconcile pending/leased UUIDs and any `needs_review`
   records privately. If stopping for good, revoke the dedicated diary and
   poller credentials, disable the unit and disconnect the plugin. Revoke
   the dedicated Site service credential if retiring its access. Retain the
   replay key until reconciliation finishes. Clear expired rows through an
   authorized cleanup operation before closing the bridge. The probe build
   removes the queue API from the Site; verify actual access after republishing.
   Rolling back code does not delete D1, chat history, provider backups or diary entries.

**Activation after an approved installation**

> Discover the tools and permissions available in this chat. For this session
> I authorize AUTO capture of my consumed plain water in my private OpenNutrition
> diary. When I say “I drank 250 mL of water,” call log_water in that turn without
> waiting for “log it.” REVIEW holds a proposal. PAUSED creates no entry. Clarify any
> ambiguous volume, units or local date. Use one UUID per drink and retain
> the original UUID, mL and date for retries. Report queued or leased as pending.
> If enabled, look up that UUID with get_water_log_status. Confirm a diary
> write only with a matching receipt. If delivery is uncertain or expired,
> ask me to reconcile it privately. Keep hydration out of shared memory and
> reports. Apple Health remains unverified until I check it on the iPhone.

After separate deployment approval, inspect the live configuration and backup,
preserve the actual app URL, Compose project, volumes, loopback binding and
Serve 443. Use the pinned app-only procedure below if the water grant is
missing. Check health, the listener and Serve settings after any approved switch.

## Remote custom MCP path (v1.15.0)

Use this path only after confirming the account has custom MCP and tunnel
permissions. Obtain separate approval before changing the live deployment or
processing a real drink. The synthetic Sites check above requires neither action.

1. **iPhone.** Connect Tailscale and open the [OpenNutrition TestFlight invitation](https://testflight.apple.com/join/M3fKS4Z7). Start the native app, enter your existing private HTTPS server address and sign in to the same diary you use in Safari. In OpenNutrition Settings, enable **Apple Health**. In the v0.3.3 native implementation, **Dietary Energy** permission enables the sync switch and **Water** permission enables the water sample. If you consent to both, grant both write permissions. The app can then export dietary energy as well as water when the diary contains it. You can leave other categories off. If you want Water-only authorization, keep HealthKit sync off with this build and use diary-only logging until your native build supports that choice.
2. **ChatGPT on the web.** Open Plugins and look for **+ → Add custom MCP server → Tunnel**. Your workspace must permit custom MCP tools that write. A workspace administrator can check availability and tunnel permissions. The existing tailnet app address opens the diary. ChatGPT needs its own private tunnel to the MCP adapter.
3. **Give the operator the setup handoff below.** It applies to OpenNutrition v0.3.3. Stock Connected Apps tokens in that version grant read access. The release includes a patch adding a distinct water-only grant, and a loopback MCP server that accepts one authorized OAuth identity. Neither a ChatGPT prompt nor installing TestFlight grants permission to write.
4. **Once connected**, select the **Cronicle water** plugin in a new ChatGPT web text conversation. Paste the activation below. Start with discovery, then log a drink you actually consumed. Enter credentials only in the app, provider console or server terminal.

### Paste into ChatGPT

> Help me set up and use Cronicle water. Walk me through one step at a time. Use the released guide at https://github.com/mconstant/cronicle/blob/v1.15.0/docs/integrations/chatgpt-water.md. First check if this conversation can call log_water. Discovery only, please. If the tool is missing, guide me through the operator handoff and ChatGPT Plugins setup. Ask me to sign in or grant permissions in the relevant app. Keep credentials out of chat. After setup, once I have enabled private water logging in AUTO for this session, call log_water when I describe the amount of plain water I already drank. Clarify a materially ambiguous volume, unit or local date. Respect REVIEW and PAUSED. Use a fresh UUID for each distinct drink and reuse it and the original values on retries. Tell me whether OpenNutrition returned an entry ID. Say that Apple Health sync is pending device verification until I check it on the iPhone. Keep hydration out of my Cronicle ledger, notes, and public issues.

## Operator handoff

**Target** · Single diary owner, private OpenNutrition v0.3.3, Linux server, Python 3.12. The ChatGPT OAuth app and the OpenNutrition token must represent the same consenting owner. Multiple owners require a separate credential mapping. The MCP server accepts one subject and client ID. This guide uses ChatGPT on the web. Verify other ChatGPT surfaces separately.

### 1. Prepare and test the water-only app image

On a build host with Git, Node 22 and Docker, check out this Cronicle release and the exact upstream source. The Python adapter and patch are in [integrations/hydration](../../integrations/hydration). Build away from a shared VPS if possible.

```sh
git clone --branch v1.15.0 --depth 1 https://github.com/mconstant/cronicle.git
bridge_dir="$(pwd)/cronicle/integrations/hydration"
git clone --branch v0.3.3 --depth 1 https://github.com/DuarteSantos8/openNutrition.git
cd openNutrition
test "$(git rev-parse HEAD)" = 11bf5ffd7c344a3994f5ac42febbeaecec4bea31
git apply --check "$bridge_dir/opennutrition-v0.3.3.patch"
git apply "$bridge_dir/opennutrition-v0.3.3.patch"
npm ci
npm run typecheck
npx vitest run tests/integration/cronicle-hydration.test.ts
docker build --target app -t opennutrition-water:v0.3.3-cronicle-1 .
```

Build for the server architecture (linux/amd64 on the Vultr installation). Transfer the image via your private registry pinned by digest, or `docker save` and `docker load` over your existing SSH connection. The patch reuses the diary service, existing token table and idempotency table. Keep upstream's license and provide corresponding modified source to the app's users.

Before switching, verify your current database backup and record the current app image. In the **existing deployment directory** add a separate override named `compose.water.yaml`. Use the image reference you transferred.

```yaml
services:
  app:
    image: opennutrition-water:v0.3.3-cronicle-1
    pull_policy: never
```

For the installed `compose.yaml` deployment, use the same project name and environment file. Keep using the override on future Compose operations while the integration is enabled.

```sh
docker compose -f compose.yaml -f compose.water.yaml config -q
docker compose -f compose.yaml -f compose.water.yaml up --no-build --no-deps -d --wait app
curl -fsS "$DIARY_URL/api/v1/health"
```

Set `DIARY_URL` in this shell to your actual tailnet HTTPS address. Confirm `ok: true`, the app port remains bound to loopback, and the database has no published port. In the diary's **Settings → Connected apps**, create a token named **ChatGPT water**. Select **Log water** only and turn off the default daily-summary scope. Save it in a mode-0600 file owned by the bridge service account. In Bash, the following reads the token without echoing it. Use a new file in your private config directory.

```bash
install -d -m 700 ~/.config/cronicle-water
(umask 077; set -C; read -rsp 'OpenNutrition water token: ' token; printf '\n' >&2
 printf '%s\n' "$token" > ~/.config/cronicle-water/diary-token)
```

### 2. Configure private identity and start the adapter

Use a trusted OAuth authorization server reachable by ChatGPT and your browser. Register a client for this private plugin with the authorization-code flow and PKCE S256. Register the **exact redirect URI shown by ChatGPT**. Configure one API audience/resource URI, scope `hydration:write`, and grant the owner access. Configure RS256 JWT **access tokens** carrying that audience, issuer, expiry, subject, space-separated scope and `client_id` or `azp`. Copy the issuer and `jwks_uri` from the issuer's discovery metadata. A provider such as Keycloak can use a client scope and audience mapper to supply these claims. If you lack a suitable provider or the workspace denies custom writes, pause here and tell the owner which prerequisite is missing. [OpenAI OAuth guide](https://developers.openai.com/plugins/build/auth) · [Keycloak administration guide](https://www.keycloak.org/docs/latest/server_admin/)

Install the tagged Cronicle adapter on the VPS. As its unprivileged service account, create a virtual environment and test the adapter.

```sh
cd cronicle/integrations/hydration
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest -q
```

Set these variables in the adapter's private service environment. Use the **exact** values from your provider and app. Keep the issuer's trailing slash if it has one. Export these values before starting the process.

| Variable | Value to supply |
| --- | --- |
| WATER_ISSUER, WATER_JWKS_URL | HTTPS issuer and its published signing-key URL |
| WATER_RESOURCE | Stable HTTPS MCP resource identifier, identical to the token audience, e.g. `https://NODE.TAILNET.ts.net:8443/mcp` |
| WATER_OWNER_SUB, WATER_CLIENT_ID | Owner's OAuth subject for this client and the registered client ID |
| WATER_DIARY_URL | Existing private HTTPS OpenNutrition origin |
| WATER_TOKEN_FILE | Absolute path to the owner-only water token file |
| WATER_TIMEZONE | Owner's IANA timezone, e.g. `America/New_York` |

Start `.venv/bin/python server.py`. It listens on `127.0.0.1:8785/mcp`. Use a separate available **private HTTPS** port for the MCP origin so the tunnel client can follow its metadata challenge. Inspect `tailscale serve status --json`, `tailscale funnel status --json` and host listeners first. If 8443 is unused, run `sudo tailscale serve --bg --https=8443 http://127.0.0.1:8785`. Use this exact tailnet HTTPS origin plus `/mcp` as both WATER_RESOURCE and the OAuth audience. If 8443 is occupied, pick another available port and substitute it throughout. Confirm a request to that path without OAuth returns 401 and includes a Bearer challenge. Check the protected-resource metadata named in the challenge. The advertised resource and authorization server must match the provider configuration. Keep request-body and token logging off.

### 3. Connect ChatGPT through a private tunnel

1. In [Platform tunnel settings](https://platform.openai.com/settings/organization/tunnels), create or reuse a tunnel associated with the intended **ChatGPT workspace**. The creator needs Tunnels Read + Manage. The runtime key and the person adding the plugin need Tunnels Read + Use. Download the official tunnel client using the link in Platform.
2. In a private Bash terminal on the VPS, supply the restricted control-plane key at the hidden prompt. Substitute the tunnel ID provided by Platform. Set TUNNEL_ID to that ID, WATER_RESOURCE to the private HTTPS MCP URL and MCP_OAUTH_TRUSTED_ORIGINS to the exact HTTPS origin of your issuer (scheme and host, including any nondefault port). Keep these in the tunnel service environment.
3. Run the commands below. Verify active polling. Keep both the adapter and tunnel running. For a permanent installation, use separate unprivileged systemd services, protected environment or credential files, and restart-on-failure. Preserve existing SSH, firewalls and Tailscale Serve settings.
4. On ChatGPT **web → Plugins → + → Add custom MCP server**, choose **Tunnel**, select the same tunnel and configure **OAuth** with the registered client information. Complete sign-in as the bound owner, create and install the private plugin, and start a new text chat. Verify that discovery lists only `log_water`. Keep write confirmations enabled during setup. [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) · [Connect a custom MCP server](https://developers.openai.com/api/docs/guides/custom-mcp-server)

```bash
read -rsp 'Restricted OpenAI tunnel key: ' CONTROL_PLANE_API_KEY
printf '\n'
export CONTROL_PLANE_API_KEY MCP_OAUTH_TRUSTED_ORIGINS
tunnel-client help quickstart
tunnel-client init --sample sample_mcp_with_dcr --profile cronicle-water \
  --tunnel-id "$TUNNEL_ID" --mcp-server-url "$WATER_RESOURCE"
tunnel-client doctor --profile cronicle-water --explain
tunnel-client run --profile cronicle-water
```

### 4. Verify one real drink with the owner

| Check | Expected evidence |
| --- | --- |
| Discovery | In ChatGPT, ask to list the tool without logging anything. A request to plan tomorrow's drinking creates no entry. |
| Diary | Ask to log a glass you actually drank. Give its mL and local date. Approve the write. A successful response has a diary entry ID and `healthkit: unverified`. Confirm the new drink in OpenNutrition. |
| Retry | For an uncertain response, reuse the same UUID, amount and date. The receipt must return the original ID. A second actual glass gets a fresh ID. A changed amount with the first ID returns 409. The tool accepts today and the preceding six local dates, within upstream's seven-day receipt retention. |
| Phone | With Tailscale connected, load or refresh that day in the native app. Open Apple Health, search **Water**, select **Show All Data** and check the date, amount and **OpenNutrition** source. Compare its daily total to the diary. Other sources can also contribute to Apple's overall total. |

A 401 from MCP calls for checking OAuth issuer, subject, client, audience and scope. A diary 401/403 calls for checking or rotating its water-only token. A diary 404 usually means the stock image is serving. If the diary has the entry but Apple Health does not, check both Dietary Energy and Water write permissions, refresh that date in the native app and look at its source. Retain the first receipt while troubleshooting. Logging the same drink again with a new ID can double-count it.

**Disconnect or roll back.** Revoke the diary token in Connected apps, remove the private ChatGPT plugin, stop its tunnel and adapter, remove the dedicated Serve binding with `sudo tailscale serve --https=8443 off` (substitute the port you added), and revoke the dedicated runtime key if unused elsewhere. To restore the original app image, run `docker compose -f compose.yaml up --no-build --no-deps -d --wait app` in the same project and check health. Existing diary entries and volumes stay with the project. The owner controls existing samples in Apple Health.

**Verification boundary.** The release includes synthetic OAuth/MCP tests and an OpenNutrition integration test using an isolated database. Workspace enrollment, the owner's consent and a Water sample attributed to OpenNutrition require live checks during setup. [OpenNutrition mobile guide](https://github.com/DuarteSantos8/openNutrition/blob/v0.3.3/docs/MOBILE.md) · [iPhone sync implementation](https://github.com/DuarteSantos8/openNutrition/blob/v0.3.3/mobile/ios/App/App/OnHealthPlugin.swift)
