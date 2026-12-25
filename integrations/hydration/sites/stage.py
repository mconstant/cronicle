"""Stage the portable Worker in an existing Sites Worker ESM starter."""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("checkout", type=Path)
parser.add_argument("--enable-host-challenge", action="store_true",
                    help="Use only for an owner-approved temporary synthetic test")
args = parser.parse_args()
manifest = args.checkout / ".openai/hosting.json"
settings = json.loads(manifest.read_text())
if not settings.get("project_id") or settings.get("static"):
    parser.error("Use the registered private Worker checkout")
capabilities = settings.setdefault("capabilities", [])
if "mcp" not in capabilities:
    capabilities.append("mcp")
source = Path(__file__).with_name("worker.mjs").read_text()
factory = "createWorker({enableHostChallenge:true})" if args.enable_host_challenge else "createWorker()"
(args.checkout / "worker/index.js").write_text(source + "\nexport default " + factory + ";\n")
manifest.write_text(json.dumps(settings, indent=2) + "\n")
