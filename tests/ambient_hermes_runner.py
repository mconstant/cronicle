import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HELPER = Path(__file__).resolve().parents[1] / "scripts/ambient-hermes-runner.py"
FINAL = '{"schema_version":1,"proposals":[{"action":"add","title":"Café"}]}'
PROMPT = "test transcript ✓"
FAKE_AGENT = """
import os
import sys

print("import diagnostics")
os.write(1, b"native diagnostics")

class AIAgent:
    def __init__(self, **options):
        assert options == {
            "provider": "ollama-cloud",
            "model": "test-model",
            "api_key": "test-key",
            "enabled_toolsets": [],
            "quiet_mode": True,
            "save_trajectories": False,
            "skip_context_files": True,
            "skip_memory": True,
            "skip_background_review": True,
            "max_iterations": 1,
            "platform": "cli",
        }

    def run_conversation(self, prompt):
        assert prompt == PROMPT
        print("transcript diagnostics", file=sys.stderr)
        print("buffered diagnostics")
        return RESULT
"""


class HermesRunnerTest(unittest.TestCase):
    def invoke(self, result, symlink=False):
        with tempfile.TemporaryDirectory() as source:
            (Path(source) / "run_agent.py").write_text(
                f"PROMPT = {PROMPT!r}\nRESULT = {result!r}\n" + FAKE_AGENT, encoding="utf-8",
            )
            home = Path(source) / "isolated"
            home.mkdir(mode=0o700)
            response = home / "response"
            target = Path(source) / "target"
            if symlink:
                response.symlink_to(target)
            process = subprocess.run(
                [sys.executable, "-I", "-B", str(HELPER), "test-model", str(response)],
                input=PROMPT.encode("utf-8"), capture_output=True, timeout=5, cwd=source,
                env={"OLLAMA_API_KEY": "test-key", "HERMES_HOME": str(home),
                     "PATH": os.defpath},
            )
            if symlink:
                self.assertTrue(response.is_symlink())
                self.assertFalse(target.exists())
                return process, None
            if not response.exists():
                return process, None
            self.assertEqual(response.stat().st_mode & 0o777, 0o600)
            return process, response.read_bytes()

    def test_outputs_only_final_response(self):
        result, payload = self.invoke({"completed": True, "failed": False, "partial": False, "interrupted": False,
                              "final_response": FINAL, "reasoning": "private", "messages": ["private"],
                              "session_id": "private", "account": "private", "usage": {"tokens": 42}})
        self.assertEqual(result.returncode, 0)
        self.assertEqual(payload, FINAL.encode("utf-8"))
        self.assertEqual(result.stdout, b"native diagnosticsimport diagnostics\nbuffered diagnostics\n")
        self.assertEqual(result.stderr, b"transcript diagnostics\n")

    def test_rejects_unusable_results(self):
        good = {"completed": True, "final_response": FINAL}
        for result in (None, {}, {**good, "completed": False}, {**good, "completed": 1},
                       {**good, "failed": True}, {**good, "partial": True}, {**good, "interrupted": True},
                       {"completed": True}, {**good, "final_response": " "}, {**good, "final_response": []}):
            with self.subTest(result=result):
                rejected, payload = self.invoke(result)
                self.assertEqual(rejected.returncode, 1)
                self.assertIsNone(payload)

    def test_rejects_response_symlink(self):
        result, _ = self.invoke({"completed": True, "final_response": FINAL}, symlink=True)
        self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
