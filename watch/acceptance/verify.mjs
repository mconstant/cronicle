import { readFileSync } from "node:fs";
import { generateMessages } from "@cucumber/gherkin";
import { IdGenerator, SourceMediaType } from "@cucumber/messages";

const [resultFile, suite = "watch"] = process.argv.slice(2);
if (!["watch", "phone-background"].includes(suite)) throw new Error("Unknown acceptance suite");
const filename = suite + ".feature";
const feature = new URL(filename, import.meta.url);
const events = generateMessages(
  readFileSync(feature, "utf8"), filename, SourceMediaType.TEXT_X_CUCUMBER_GHERKIN_PLAIN,
  { includeSource: false, includeGherkinDocument: false, includePickles: true, newId: IdGenerator.incrementing() },
);

function leaves(nodes) {
  return nodes.flatMap(node => node.children?.length ? leaves(node.children) : [node]);
}

const results = new Map();
if (resultFile) {
  for (const node of leaves(JSON.parse(readFileSync(resultFile, "utf8")).testNodes)) {
    if (node.nodeType === "Test Case") {
      const method = (node.nodeIdentifier ?? node.name).split("/").at(-1).replace(/\(\)$/, "");
      results.set(method, node.result);
    }
  }
}
const mapped = new Set();
for (const event of events) {
  if (event.parseError) throw new Error(event.parseError.message);
  const scenario = event.pickle;
  if (!scenario) continue;
  const tags = scenario.tags.map(tag => tag.name);
  if (tags.includes("@hardware")) {
    console.log(`Device check: ${scenario.name}`);
    continue;
  }
  const bindings = tags.filter(tag => tag.startsWith("@xctest:"));
  const method = bindings[0]?.slice("@xctest:".length);
  if (bindings.length !== 1 || !method || mapped.has(method)) {
    throw new Error(`Expected one unique XCUITest for "${scenario.name}"`);
  }
  mapped.add(method);
  if (resultFile && results.get(method) !== "Passed") {
    throw new Error(`"${scenario.name}" (${method}): ${results.get(method) ?? "no XCTest result"}`);
  }
  console.log(`${resultFile ? "Passed" : "Mapped"}: ${scenario.name}`);
}
if (!mapped.size || (suite === "watch" && resultFile && [...results.keys()].some(method => !mapped.has(method)))) {
  throw new Error("The Gherkin scenarios and XCUITest results must cover the same automated cases.");
}
