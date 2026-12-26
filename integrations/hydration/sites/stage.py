"""Stage the portable Worker in an existing Sites Worker ESM starter."""
import argparse
import json
import shutil
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("checkout", type=Path)
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--bridge", action="store_true", help="Stage the D1 bridge in a private checkout")
mode.add_argument("--enable-host-challenge", action="store_true",
                    help="Use only for an owner-approved temporary synthetic test")
args = parser.parse_args()
manifest = args.checkout / ".openai/hosting.json"
settings = json.loads(manifest.read_text())
if not settings.get("project_id") or settings.get("static"):
    parser.error("Use the registered private Worker checkout")
capabilities = settings.setdefault("capabilities", [])
if "mcp" not in capabilities:
    capabilities.append("mcp")
if args.bridge:
    if settings.get("d1") not in (None, "DB"):
        parser.error("The bridge requires its own DB binding")
    migrations = Path(__file__).with_name("drizzle")
    target = args.checkout / "drizzle"
    # Never replace an unrelated migration history.
    if target.exists():
        for existing in target.rglob("*"):
            if existing.is_file():
                expected = migrations / existing.relative_to(target)
                if expected.name == "_journal.json" and expected.is_file():
                    old = json.loads(existing.read_text())
                    new = json.loads(expected.read_text())
                    if isinstance(old.get("entries"), list) and old == {**new, "entries": new["entries"][:len(old["entries"])]}:
                        continue
                if not expected.is_file() or expected.read_bytes() != existing.read_bytes():
                    parser.error("Existing migration history differs from the bridge")
    shutil.copytree(migrations, target, dirs_exist_ok=True)
    settings["d1"] = "DB"
    source = Path(__file__).with_name("bridge.mjs").read_text()
    nutrition = Path(__file__).with_name("nutrition.mjs").read_text()
    source = source.replace("import { nutrition } from './nutrition.mjs';", nutrition.replace("export const nutrition =", "const nutrition ="))
    factory = "{fetch(request, env) { return bridgeFetch(request, env); }}"
else:
    source = Path(__file__).with_name("worker.mjs").read_text()
    factory = "createWorker({enableHostChallenge:true})" if args.enable_host_challenge else "createWorker()"
(args.checkout / "worker/index.js").write_text(source + "\nexport default " + factory + ";\n")
manifest.write_text(json.dumps(settings, indent=2) + "\n")
