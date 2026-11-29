import { readFileSync } from "node:fs";

const [runFile, watchLog] = process.argv.slice(2);
const run = JSON.parse(readFileSync(runFile, "utf8"));
const tests = [];
if (watchLog) {
  const text = readFileSync(watchLog, "utf8");
  const records = /Test Case '-\[CronicleWatchUITests\.WatchFlowTests (test\w+)\]' (passed|failed) \(([0-9.]+) seconds\)/g;
  for (const [, name, result, seconds] of text.matchAll(records)) {
    tests.push({ name, result, seconds: Number(seconds) });
  }
}
const checks = run.jobs.flatMap(job => job.steps || [])
  .filter(step => /^(Build the watchOS|Check bootstrap|Run container tests|Run watchOS|Python lint|Shell analysis|Loopback gateway)/.test(step.name))
  .map(step => ({
    name: step.name,
    result: step.conclusion,
    seconds: step.completedAt && step.startedAt && Date.parse(step.completedAt) >= Date.parse(step.startedAt)
      ? Math.round((Date.parse(step.completedAt) - Date.parse(step.startedAt)) / 1000)
      : null,
  }));
if (!Number.isSafeInteger(run.databaseId)) throw new Error("Missing source run ID");
process.stdout.write(JSON.stringify({ run: run.databaseId, tests, checks }));
