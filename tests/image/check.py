"""Run every required registry scenario and fail closed on absent, skipped or undefined steps."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

if sys.flags.optimize:
    sys.exit("Acceptance requires enabled assertions")
feature = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    report = Path(tmp) / "report.json"
    completed = subprocess.run([sys.executable, "-m", "behave", "-f", "json",
                                "-o", str(report), str(feature)], timeout=420)
    if completed.returncode:
        if report.exists():
            print(report.read_text(), file=sys.stderr)
        sys.exit(completed.returncode)
    scenarios = [s for f in json.loads(report.read_text()) for s in f["elements"]]
    if not scenarios or any(
        s["status"] != "passed" or not s["steps"]
        or any(step.get("result", {}).get("status") != "passed" for step in s["steps"])
        for s in scenarios
    ):
        sys.exit("Incomplete registry acceptance evidence")
    print(f"{len(scenarios)} scenarios, {sum(len(s['steps']) for s in scenarios)} steps passed")
