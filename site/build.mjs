import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join, normalize, posix, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import MarkdownIt from "markdown-it";

const root = fileURLToPath(new URL("../", import.meta.url));
const out = resolve(process.argv[2] || join(root, "site/dist"));
const repo = "https://github.com/mconstant/cronicle";
const publicURL = "https://mconstant.github.io/cronicle/";
const urls = [];
const canonical = page => publicURL + page.replace(/(^|\/)index\.html$/, "$1");
const pages = [
  ["README.md", "guides/start.html", "Getting started"],
  ["watch/README.md", "guides/watch.html", "Apple Watch"],
  ["docs/setup.md", "guides/setup.html", "Docker and Developer Mode"],
  ["docs/coordination.md", "guides/voice.html", "Using Cronicle by voice"],
  ["docs/ambient-persistence.md", "guides/ambient-persistence.html", "Ambient persistence handoff"],
  ["docs/product-research/2026-12-19-ambient-persistence.md", "guides/ambient-persistence-research.html", "Ambient persistence decisions"],
  ["docs/capabilities.md", "guides/platforms.html", "Platform capabilities"],
  ["docs/apple-beta-acceptance.md", "guides/apple-qa.html", "Apple beta testing"],
  ["docs/conversational-acceptance.md", "guides/voice-qa.html", "Conversational acceptance"],
  ["docs/development-handoff.md", "guides/development.html", "Developer handoff"],
  ["docs/product-research/README.md", "guides/research.html", "Product research"],
  ["docs/readiness.md", "guides/readiness.html", "Mise en Place and stockkeeping"],
  ["docs/health-evidence.md", "guides/health-evidence.html", "Health evidence and sleep acceptance"],
  ["docs/acknowledgments.md", "guides/acknowledgments.html", "Acknowledgments and prior work"],
  ["docs/product-research/2026-11-29-mise-en-place-and-ambient-campaigns.md", "guides/mise-en-place-research.html", "Mise en Place research journal"],
  ["docs/product-research/2026-11-30-continuous-readiness.md", "guides/continuous-readiness.html", "Continuous readiness research journal"],
  ["docs/product-research/neo-adlc-assessment.md", "guides/neo.html", "Neo prior-work assessment"],
  ["docs/integrations/basic-memory.md", "guides/basic-memory.html", "Durable chat memory with Basic Memory"],
  ["docs/notes-format.md", "guides/notes-format.html", "Notes format: your world, will and history"],
  ["docs/integrations/hermes-agent.md", "guides/hermes.html", "Cronicle in Hermes Agent"],
  ["prompts/hermes-cronicle-activation.md", "guides/hermes-activation.html", "Hermes activation prompt"],
  ["docs/execution-contract.md", "guides/contract.html", "Execution contract and handoff format"],
  ["docs/development-backlog.md", "guides/backlog.html", "Development backlog"],
  ["watch/TESTFLIGHT.md", "guides/testflight.html", "TestFlight releases"],
  ["docs/product-research/lifetime-memory-prior-art.md", "guides/memory-prior-art.html", "Lifetime memory prior art"],
  ["docs/product-research/2026-11-29-longitudinal-continuity.md", "guides/continuity-research.html", "Longitudinal continuity research journal"],
  ["docs/product-research/2026-11-28-assistant-frontier.md", "guides/assistant-frontier.html", "Assistant frontier research journal"],
  ["docs/product-research/2026-11-28-engineer-first-portable-companion.md", "guides/portable-companion.html", "Engineer-first portable companion research journal"],
  ["docs/superpowers/specs/2026-11-29-durable-continuity-design.md", "guides/design-durable-continuity.html", "Design: durable continuity"],
  ["docs/superpowers/plans/2026-11-29-durable-continuity.md", "guides/plan-durable-continuity.html", "Plan: durable continuity"],
  ["docs/superpowers/plans/2026-11-29-readiness-foundation.md", "guides/plan-readiness.html", "Plan: readiness foundation"],
  ["docs/superpowers/plans/portable-execution.md", "guides/plan-portable-execution.html", "Plan: portable execution"],
  ["docs/superpowers/plans/watch-ambient-assistant.md", "guides/plan-watch-ambient.html", "Plan: Watch ambient acceptance"],
].filter(([source]) => existsSync(join(root, source)));
const features = ["watch/acceptance", "tests/acceptance"].flatMap(directory =>
  (existsSync(join(root, directory)) ? readdirSync(join(root, directory)) : []).filter(name => name.endsWith(".feature"))
    .map(name => [`${directory}/${name}`, `acceptance/${name.replace(/\.feature$/, ".html")}`, name]));
const routes = new Map([...pages, ...features].map(([source, target]) => [source, target]));
const md = new MarkdownIt();
const esc = value => md.utils.escapeHtml(String(value));
const rel = (page, to) => posix.relative(posix.dirname(page), to);
md.renderer.rules.heading_open = (tokens, idx, opts, _env, self) => {
  const slug = tokens[idx + 1].content.toLowerCase().replace(/[^\p{L}\p{N} _-]/gu, "").replace(/ /g, "-");
  tokens[idx].attrSet("id", slug);
  return self.renderToken(tokens, idx, opts);
};
const defaultLink = md.renderer.rules.link_open || ((tokens, idx, opts, _env, self) => self.renderToken(tokens, idx, opts));
md.renderer.rules.link_open = (tokens, idx, opts, env, self) => {
  const value = tokens[idx].attrGet("href");
  if (value && !/^(?:[#/]|[a-z]+:)/i.test(value)) {
    const [name, fragment] = value.split("#");
    const source = normalize(join(dirname(env.source), name));
    const destination = routes.get(source);
    tokens[idx].attrSet("href", (destination ? rel(env.page, destination) : `${repo}/blob/main/${source}`)
      + (fragment ? `#${fragment}` : ""));
  }
  return defaultLink(tokens, idx, opts, env, self);
};

function write(page, title, content) {
  const url = canonical(page);
  urls.push(url);
  const description = page === "index.html"
    ? "Cronicle is an open-source voice task and time tracker for AI chat, Apple Watch, and the terminal. Keep a record of what you did."
    : `${title} for Cronicle, the open-source voice task and time tracker.`;
  const nav = [["index.html", "Home"], ["guides/index.html", "Guides"], ["acceptance/index.html", "Acceptance"], ["quality.html", "Quality"]];
  const markup = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)} · Cronicle</title><meta name="description" content="${esc(description)}">
<link rel="canonical" href="${esc(url)}"><meta property="og:title" content="${esc(title)} · Cronicle">
<meta property="og:description" content="${esc(description)}"><meta property="og:url" content="${esc(url)}">
<link rel="stylesheet" href="${rel(page, "style.css")}"></head>
<body><a class="skip" href="#main">Skip to content</a><header class="frame"><a class="brand" href="${rel(page, "index.html")}"><span aria-hidden="true">◷</span> Cronicle</a>
<nav aria-label="Main">${nav.map(([path, name]) => `<a href="${rel(page, path)}"${path === page ? ' aria-current="page"' : ""}>${name}</a>`).join("")}</nav></header>
<main id="main" class="frame">${content}</main><footer class="frame"><a href="${repo}">GitHub repository</a> <a href="${repo}/releases/latest">Latest release</a> <a href="${rel(page, "llms.txt")}">AI agent guide</a></footer></body></html>`;
  mkdirSync(dirname(join(out, page)), { recursive: true });
  writeFileSync(join(out, page), markup);
}

write("index.html", "A record of what you did", `<section class="hero"><div><h1>A record of<br>what you did.</h1>
<p class="lead">Other task managers get in the way by making recording tasks one more source of cognitive overhead. Cronicle listens ambiently, gets out of the way and keeps track of everything you need to kick ass.</p>
<p>Cronicle’s name blends <em>chronicle</em>, a record of what happened, with <em>cron</em>, the Unix scheduler that reliably runs recurring jobs, year after year. It helps you keep track as you work, then see what you did, where your time went, and what’s still in play.</p>
<section aria-labelledby="start-in-chat">
<h2 id="start-in-chat">Start in chat</h2>
<p>Copy the prompt below and paste it into a new chat.</p>
<pre class="chat-prompt"><code>Follow the “Start in chat” instructions at ${repo}/releases/latest and use Mise en Place Mode. Check which storage tools this session can use and tell me where my changes will be saved. I'll give you more context on what I'm working on.</code></pre>
</section>
<p>Want campaigns that last past today? <a href="guides/basic-memory.html">Connect Basic Memory in ChatGPT or Claude</a>. Verify a test write in the selected project, then read it from a fresh session. ChatGPT Voice and Claude still need separate live trials of automatic capture. Without a writable connector, export the conversation to carry it forward. <a href="guides/notes-format.html">See what it keeps</a>.</p>
<a class="secondary" href="guides/watch.html">Explore the Watch app</a></div>
<aside class="brief" aria-labelledby="example-report">
  <header class="report-header">
    <div><p class="report-label">Fictional example</p><h2 id="example-report">Galactic Repair Café</h2></div>
    <p class="report-time">Saturday<br><time datetime="10:12">10:12 AM</time></p>
  </header>
  <dl class="report-metrics">
    <div><dt>Active time</dt><dd>38m</dd></div>
    <div><dt>Completed</dt><dd>7</dd></div>
    <div><dt>Running</dt><dd>2</dd></div>
  </dl>
  <section class="report-section" aria-labelledby="example-timeline">
    <h3 id="example-timeline">Activity timeline</h3>
    <div class="report-chart" role="img" aria-label="9:30 to 10:12 AM. Bench setup for 10 minutes, packing props for 16 minutes, a 4-minute intermission, then testing gear for 12 minutes. Cape wash started at 9:38 and the prop droid started charging at 9:52. Both are still running.">
      <div class="report-scale"><span>9:30</span><span>9:44</span><span>9:58</span><span>10:12</span></div>
      <div class="report-lanes">
        <div class="report-activity"><span class="bench"></span><span class="props"></span><span class="break"></span><span class="test"></span></div>
        <div class="report-passive wash"></div>
        <div class="report-passive charge"></div>
      </div>
      <ul class="report-legend">
        <li><span class="bench"></span>Bench setup</li><li><span class="props"></span>Pack props</li>
        <li><span class="break"></span>Intermission</li><li><span class="test"></span>Test gear</li>
      </ul>
    </div>
  </section>
  <section class="report-section" aria-labelledby="example-background">
    <h3 id="example-background">Running in the background</h3>
    <ul class="report-running">
      <li><span><span class="report-dot wash" aria-hidden="true"></span>Cape wash</span><span><time datetime="10:25">10:25 AM</time> est.</span></li>
      <li><span><span class="report-dot charge" aria-hidden="true"></span>Prop droid charging</span><span><time datetime="10:35">10:35 AM</time> est.</span></li>
    </ul>
  </section>
  <section class="report-next" aria-labelledby="example-next">
    <p class="report-label">Next up · Ready to start</p>
    <h3 id="example-next">Open the portal booth</h3>
    <p>The cardboard time machine passed its sound check.</p>
  </section>
  <details class="report-details">
    <summary>Completed <span>7 tasks</span></summary>
    <ul>
      <li>Clear the bridge consoles</li><li>Start the cape wash</li>
      <li>Pack the lightsaber-shaped flashlight</li><li>Label the snacks “Second breakfast”</li>
      <li>Plug in the prop droid</li><li>Set sound levels on the time machine</li>
      <li>Rehearse the dramatic countdown</li>
    </ul>
  </details>
  <details class="report-details">
    <summary>Packing list <span>2 bags</span></summary>
    <dl>
      <dt>Prop case</dt><dd>Main compartment · Lightsaber-shaped flashlight</dd><dd>Front pocket · Spare gaffer tape</dd>
      <dt>Repair tote</dt><dd>Zip pouch · The Fellowship’s missing hex key</dd><dd>Side sleeve · Cape rack clamps</dd>
    </dl>
  </details>
  <details class="report-details">
    <summary>Remaining <span>2 follow-ups</span></summary>
    <ul><li>Hang the capes after the wash</li><li>Collect the prop droid when it’s charged</li></ul>
  </details>
</aside></section>
<section class="strip"><h2>Keep the thread of your day</h2><p>Start with “Catch me up” in a chat. In a real-time voice session, use Ambient Mode for quiet, verified capture in an authorized session. Choose REVIEW to approve updates in batches. Export a copy of your records when you want to move them.</p></section>
<section class="cards"><a href="guides/index.html"><h2>Get started</h2><p>Chat, Watch, voice, and self-hosted setup.</p></a>
<a href="acceptance/index.html"><h2>See how it’s tested</h2><p>Behavior examples and what needs a real device.</p></a>
<a href="quality.html"><h2>Review the evidence</h2><p>Test runtimes, confirmed findings, and the security checks.</p></a></section>`);
write("guides/index.html", "Guides", `<h1>Guides</h1><ul class="links">${pages.map(([, path, title]) => `<li><a href="${rel("guides/index.html", path)}">${esc(title)}</a></li>`).join("")}</ul>`);
for (const [source, page, title] of pages) {
  write(page, title, `<article>${md.render(readFileSync(join(root, source), "utf8"), { page, source })}</article>`);
}
write("acceptance/index.html", "Acceptance", `<h1>Acceptance scenarios</h1><p>Browse behavioral scenarios for Watch and the executable ledger. Watch tags distinguish simulator coverage from checks that need hardware or a live service. Each ledger scenario carries a @unittest tag, and the ledger suite fails if a tagged test is missing.</p><ul class="links">${features.map(([, path, title]) => `<li><a href="${rel("acceptance/index.html", path)}">${esc(title)}</a></li>`).join("")}</ul><p><a href="../quality.html">See test runtimes and outcomes</a></p>`);
for (const [source, page, title] of features) {
  write(page, title, `<h1>${esc(title)}</h1><p><a href="${repo}/blob/main/${source}">View source</a></p><pre><code>${esc(readFileSync(join(root, source), "utf8"))}</code></pre>`);
}
const results = process.env.CRONICLE_QUALITY ? JSON.parse(readFileSync(process.env.CRONICLE_QUALITY, "utf8")) : null;
const runtime = results?.tests.length ? `<div class="table-scroll"><table><caption>Watch simulator results</caption><thead><tr><th>Test</th><th>Time</th><th>Outcome</th></tr></thead><tbody>${results.tests.map(test => `<tr><th scope="row">${esc(test.name)}</th><td>${test.seconds.toFixed(1)} s</td><td>${esc(test.result)}</td></tr>`).join("")}</tbody></table></div>` : "<p>No per-test results were available from the selected run.</p>";
const checks = results?.checks.length ? `<ul>${results.checks.map(check => `<li>${esc(check.name)} · ${esc(check.result)}${check.seconds === null ? "" : ` · ${check.seconds} s`}</li>`).join("")}</ul>` : "";
const quality = readFileSync(join(root, "site/quality.md"), "utf8");
write("quality.html", "Quality", `<h1>Quality and test evidence</h1>
${results ? `<p><a href="${repo}/actions/runs/${results.run}">Source CI run</a></p>` : ""}
${runtime}${checks}${md.render(quality, { page: "quality.html", source: "site/quality.md" })}`);
cpSync(join(root, "site/style.css"), join(out, "style.css"));
cpSync(join(root, "site/llms.txt"), join(out, "llms.txt"));
writeFileSync(join(out, "sitemap.xml"), `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.map(url => `  <url><loc>${esc(url)}</loc></url>`).join("\n")}
</urlset>\n`);
console.log(`Built ${pages.length} guides and ${features.length} feature files.`);
