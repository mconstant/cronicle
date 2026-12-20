from http.client import HTTPConnection
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

path = Path(__file__).resolve().parents[1] / "scripts/ambient-gateway.py"
spec = importlib.util.spec_from_file_location("ambient_gateway", path)
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)


RETRACTED_COMMANDS = (
    "Cronicle add task mail the letter scratch that",
    "Cronicle complete task mail the letter I mean draft the letter",
    "Cronicle add task pack supplies never mind",
    "Cronicle complete task pack supplies cancel that",
    "Cronicle add task pack supplies forget it",
    "Cronicle complete task pack supplies make that two boxes",
    "Cronicle add task pack supplies dont do that",
    "Cronicle add task pack supplies HOLD-ON",
)


class GatewayTest(unittest.TestCase):
    def setUp(self):
        self.received = []
        self.result = {"schema_version": 1, "proposals": [
            {"action": "add", "title": "Gather supplies"},
        ]}
        self.invitation = gateway.WatchInvitation()
        server = gateway.HTTPServer(("127.0.0.1", 0), gateway.handler("local-test-code", self.process, self.invitation))
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.port = server.server_port
        self.url = f"http://127.0.0.1:{server.server_port}/ambient"
        self.audio = b"test-audio"

    def process(self, audio, direct_tasks=False):
        self.direct_tasks = direct_tasks
        self.received.append(audio)
        return self.result

    def post(self, token="local-test-code", audio=None, content_type="audio/mp4"):
        return urlopen(Request(self.url, self.audio if audio is None else audio,
                               {"Authorization": f"Bearer {token}", "Content-Type": content_type}),
                       timeout=5)

    def test_gateway_connection_verifies_access_without_processing_audio(self):
        request = Request(self.url, headers={"Authorization": "Bearer local-test-code"}, method="HEAD")
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 204)
            self.assertEqual(response.headers["X-Cronicle-Ambient"], "1")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.read(), b"")
        for url, token, expected in [
            (self.url, "invalid", 401),
            (self.url + "/missing", "local-test-code", 404),
        ]:
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(url, headers={"Authorization": f"Bearer {token}"}, method="HEAD"), timeout=5)
            self.assertEqual(error.exception.code, expected)
            self.assertIsNone(error.exception.headers["X-Cronicle-Ambient"])
            self.assertEqual(error.exception.read(), b"")
        self.assertFalse(self.received)

    def test_invitation_pairs_once_without_processing_audio(self):
        content_type = "application/vnd.cronicle.watch-pair"
        with self.post(token=self.invitation.pin, audio=b"", content_type=content_type) as response:
            self.assertEqual(json.load(response), {"access_code": "local-test-code"})
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        with self.assertRaises(HTTPError) as replay:
            self.post(token=self.invitation.pin, audio=b"", content_type=content_type)
        self.assertEqual(replay.exception.code, 403)
        self.assertEqual(self.received, [])

    def test_invitation_stops_after_five_wrong_attempts_or_expiry(self):
        for _ in range(5):
            self.assertFalse(self.invitation.redeem("Bearer wrong"))
        self.assertFalse(self.invitation.redeem("Bearer " + self.invitation.pin))
        fresh = gateway.WatchInvitation()
        with patch.object(gateway.time, "monotonic", return_value=fresh.deadline):
            self.assertFalse(fresh.redeem("Bearer " + fresh.pin))

    def test_generated_watch_access_survives_restart_and_is_private(self):
        with tempfile.TemporaryDirectory() as home, patch.object(gateway.Path, "home", return_value=Path(home)):
            token = gateway.local_watch_token()
            self.assertGreaterEqual(len(token), 32)
            self.assertEqual(gateway.local_watch_token(), token)
            path = Path(home) / ".config/cronicle/ambient-access-code"
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                gateway.local_watch_token()

    def test_authenticated_clip_returns_proposals(self):
        with self.post() as response:
            self.assertEqual(json.load(response), self.result)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(self.received, [self.audio])

    def test_native_direct_evidence_requires_negotiated_protocol(self):
        self.result.update(schema_version=2, capture_evidence="direct_task")
        with self.assertRaises(HTTPError):
            self.post()
        request = Request(self.url, self.audio, {"Authorization": "Bearer local-test-code",
                          "Content-Type": "audio/mp4", "X-Cronicle-Ambient-Version": "2"})
        with urlopen(request, timeout=5) as response:
            self.assertEqual(json.load(response), self.result)
        self.assertTrue(self.direct_tasks)

    def test_unauthorized_and_wrong_type_never_reach_provider(self):
        for expected, kwargs in [(401, {"token": "invalid"}), (415, {"content_type": "text/plain"})]:
            with self.assertRaises(HTTPError) as error:
                self.post(**kwargs)
            self.assertEqual(error.exception.code, expected)
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(connection.close)
        connection.request("POST", "/ambient", headers={"Content-Length": "2000001",
                           "Authorization": "Bearer local-test-code", "Content-Type": "audio/mp4"})
        with connection.getresponse() as rejected:
            self.assertEqual(rejected.status, 413)
        self.assertFalse(self.received)

    def test_gateway_rejects_unsafe_or_invalid_provider_output(self):
        self.result["proposals"][0]["action"] = "delete"
        with self.assertRaises(HTTPError) as error:
            self.post()
        self.assertEqual(error.exception.code, 502)
        self.assertNotIn(b"Gather supplies", error.exception.read())


class OpenAIBackendTest(unittest.TestCase):
    def test_direct_commands_use_only_complete_addressed_transcripts(self):
        for transcript, expected in [("Cronicle, add task pack two cables.", "add"),
                                     ("Cronicle complete task pack two cables", "complete")]:
            with patch.object(gateway, "openai_request", return_value={"text": transcript}) as api:
                result = gateway.process_openai(b"clip", "test-key", "model", direct_tasks=True)
            api.assert_called_once()
            self.assertEqual(result, {"schema_version": 2, "capture_evidence": "direct_task",
                                      "proposals": [{"action": expected, "title": "pack two cables"}]})
        for transcript in ("I'll pack two cables.", "Cronicle, complete task pack cables if ready",
                           "Cronicle, add task", "Cronicle, complete task pack?", "Maybe I'll get a charger",
                           "Cronicle, add task pack. Actually, wait.", "It’s charging.",
                           "Cronicle, complete task pack cables and then start laundry",
                           "Cronicle, complete task pack no wait", "Cronicle, add task pack then pause"):
            self.assertIsNone(gateway.direct_task(transcript))

    def test_retracted_commands_are_review_only(self):
        reply = {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": '{"proposals":[]}'}]}]}
        for transcript in RETRACTED_COMMANDS:
            with self.subTest(transcript=transcript), patch.object(
                    gateway, "openai_request", side_effect=[{"text": transcript}, reply]) as api:
                result = gateway.process_openai(b"clip", "test-key", "model", direct_tasks=True)
                self.assertEqual(result, {"schema_version": 1, "proposals": []})
                self.assertEqual(api.call_args_list[-1].args[0], "responses")

    def test_model_proposals_cannot_assert_direct_evidence(self):
        forged = {"schema_version": 2, "capture_evidence": "direct_task",
                  "proposals": [{"action": "complete", "title": "Pack"}]}
        reply = {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps(forged)}]}]}
        with patch.object(gateway, "openai_request", side_effect=[{"text": "Maybe pack later"}, reply]), \
                self.assertRaises(ValueError):
            gateway.process_openai(b"clip", "test-key", "model", direct_tasks=True)

    def test_provider_sends_transcript_as_input_without_tools(self):
        result = {"schema_version": 1, "proposals": [{"action": "add", "title": "Gather supplies"}]}
        completed = {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps({"proposals": result["proposals"]})},
        ]}]}
        with patch.object(gateway, "openai_request", side_effect=[{"text": "Gather supplies"}, completed]) as api:
            self.assertEqual(gateway.process_openai(b"test-audio", "test-provider-key", "gpt-5-mini"), result)
        self.assertEqual(api.call_args_list[0].args[0], "audio/transcriptions")
        request = json.loads(api.call_args_list[1].args[3])
        self.assertEqual(request["input"], "Gather supplies")
        self.assertFalse(request["store"])
        self.assertNotIn("tools", request)


class HermesBackendTest(unittest.TestCase):
    def setUp(self):
        self.audio = b"test-audio"
        self.transcript = "Gather supplies"
        self.result = {"schema_version": 1, "proposals": [{"action": "add", "title": self.transcript}]}
        self.backend = gateway.HermesBackend("base", "kimi-k3.1-pro")

    def test_direct_task_uses_local_transcription_without_model_inference(self):
        with patch.object(self.backend, "transcribe", return_value="Cronicle, add task pack."), \
                patch.object(gateway, "run_hermes") as model:
            self.assertEqual(self.backend(self.audio, direct_tasks=True)["capture_evidence"], "direct_task")
        model.assert_not_called()

    def test_retracted_commands_are_review_only(self):
        for transcript in RETRACTED_COMMANDS:
            with self.subTest(transcript=transcript), patch.object(self.backend, "transcribe", return_value=transcript), \
                    patch.object(gateway, "run_hermes", return_value=json.dumps(self.result)) as model:
                self.assertEqual(self.backend(self.audio, direct_tasks=True), self.result)
                model.assert_called_once()

    def test_local_m4a_and_empty_transcript(self):
        paths = []

        def transcribe(filename):
            clip = Path(filename)
            paths.append(clip)
            self.assertEqual(clip.suffix, ".m4a")
            self.assertEqual(clip.read_bytes(), self.audio)
            return iter([SimpleNamespace(text="  "), SimpleNamespace(text=self.transcript)]), None

        model = Mock()
        model.return_value.transcribe.side_effect = transcribe
        with patch.dict(sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=model)}):
            self.assertEqual(self.backend.transcribe(self.audio), self.transcript)
        model.assert_called_once_with("base", device="cpu", compute_type="int8")
        self.assertFalse(paths[0].exists())
        model.return_value.transcribe.side_effect = None
        model.return_value.transcribe.return_value = iter([SimpleNamespace(text=" ")]), None
        with patch.object(gateway, "run_hermes") as hermes:
            self.assertEqual(self.backend(self.audio), {"schema_version": 1, "proposals": []})
        hermes.assert_not_called()

    def invoke(self, output, returncode=0, timed_out=False, override=True):
        runtime = tempfile.TemporaryDirectory()
        self.addCleanup(runtime.cleanup)
        agent_home = Path(runtime.name).resolve() / (".hermes/hermes-agent" if not override else "agent source")
        interpreter = agent_home / "venv/bin/python"
        interpreter.parent.mkdir(parents=True)
        interpreter.touch(mode=0o700)
        homes = []
        launch_options = {}
        child = MagicMock()
        child.__enter__.return_value = child
        response_paths = []

        def wait(timeout):
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, gateway.HERMES_TIMEOUT)
            if output is not None:
                response_paths[0].write_bytes(output)
            if timed_out:
                raise subprocess.TimeoutExpired(launch_options["command"], timeout)
            return returncode

        child.wait.side_effect = wait

        def launch(command, **kwargs):
            env = kwargs["env"]
            home = Path(env["HERMES_HOME"])
            homes.append(home)
            response_paths.append(Path(command[-1]))
            self.assertFalse(response_paths[-1].exists())
            launch_options.update(command=command, stdin=kwargs["stdin"].read().decode(),
                                  home_existed=home.is_dir(), **{key: kwargs[key] for key in
                                  ("shell", "start_new_session", "stdout", "stderr", "cwd", "env")})
            (home / "gateway_state.json").touch()
            return child

        def check_launch():
            self.assertEqual(launch_options["command"], [
                str(interpreter), "-I", "-B", str(path.with_name("ambient-hermes-runner.py")), "kimi-k3.1-pro",
                str(homes[0] / "response"),
            ])
            self.assertFalse(launch_options["shell"])
            self.assertTrue(launch_options["start_new_session"])
            self.assertEqual(launch_options["stdout"], subprocess.DEVNULL)
            self.assertEqual(launch_options["stderr"], subprocess.DEVNULL)
            prompt = launch_options["stdin"]
            self.assertIn(gateway.INSTRUCTIONS, prompt)
            self.assertEqual(json.loads(prompt.splitlines()[-1]), {"transcript": self.transcript})
            env = launch_options["env"]
            self.assertTrue(launch_options["home_existed"])
            self.assertEqual(launch_options["cwd"], agent_home)
            self.assertEqual(env["OLLAMA_API_KEY"], "test-provider-key")
            self.assertNotIn("CRONICLE_AMBIENT_ACCESS_CODE", env)
            self.assertNotIn("HERMES_YOLO_MODE", env)
            self.assertNotIn("CRONICLE_HERMES_AGENT_HOME", env)

        popen = Mock(side_effect=launch)
        env = {"HOME": runtime.name, "OLLAMA_API_KEY": "test-provider-key",
               "CRONICLE_AMBIENT_ACCESS_CODE": "local-test-code",
               "HERMES_HOME": "normal-home", "HERMES_YOLO_MODE": "1"}
        if override:
            env["CRONICLE_HERMES_AGENT_HOME"] = str(agent_home)
        with patch.dict(gateway.os.environ, env, clear=True), \
                patch.object(self.backend, "transcribe", return_value=self.transcript), \
                patch.object(gateway.subprocess, "Popen", popen), \
                patch.object(gateway.subprocess, "run") as stop, \
                patch.object(gateway.os, "killpg") as kill:
            try:
                return self.backend(self.audio)
            finally:
                popen.assert_called_once()
                self.assertEqual(len(homes), 1)
                child.wait.assert_called_once()
                check_launch()
                self.assertFalse(homes[0].exists())
                kill.assert_called_once_with(child.pid, gateway.signal.SIGKILL)
                stop.assert_not_called()

    def test_success(self):
        for override in (True, False):
            with self.subTest(override=override):
                self.assertEqual(self.invoke(json.dumps(self.result).encode(), override=override), self.result)

    def test_launches_direct_helper(self):
        with tempfile.TemporaryDirectory() as source:
            agent_home = Path(source)
            interpreter = agent_home / "venv/bin/python"
            interpreter.parent.mkdir(parents=True)
            interpreter.symlink_to(sys.executable)
            (agent_home / "run_agent.py").write_text(
                "import os\n"
                "class AIAgent:\n"
                "    def __init__(self, **options):\n"
                "        assert options['api_key'] == 'test-provider-key'\n"
                "        print('provider diagnostics')\n"
                "    def run_conversation(self, prompt):\n"
                "        assert prompt == 'test prompt'\n"
                "        return {'completed': True, 'final_response': os.environ['HERMES_HOME']}\n",
                encoding="utf-8",
            )
            with patch.dict(gateway.os.environ, {"CRONICLE_HERMES_AGENT_HOME": source,
                                               "OLLAMA_API_KEY": "test-provider-key"}, clear=True):
                home = Path(gateway.run_hermes("test prompt", "test-model"))
            self.assertTrue(home.name.startswith("cronicle-hermes-"))
            self.assertFalse(home.exists())

    def test_missing_runtime(self):
        with tempfile.TemporaryDirectory() as home, \
                patch.dict(gateway.os.environ, {"CRONICLE_HERMES_AGENT_HOME": home}, clear=True), \
                patch.object(self.backend, "transcribe", return_value=self.transcript), \
                patch.object(gateway.subprocess, "Popen") as launch:
            with self.assertRaisesRegex(ValueError, "^Hermes processing failed[.]$"):
                self.backend(self.audio)
            launch.assert_not_called()

    def test_nonzero_exit_and_timeout(self):
        for options in ({"returncode": 1}, {"timed_out": True}):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, "^Hermes processing failed"):
                self.invoke(json.dumps(self.result).encode(), **options)

    def test_invalid_outputs(self):
        valid = json.dumps(self.result).encode()
        unsafe = valid.replace(b'"add"', b'"delete"')
        excess = json.dumps({**self.result, "proposals": self.result["proposals"] * 13}).encode()
        for output in (None, b"", b"\xff", b"{", b"Result: " + valid, b"```json\n" + valid + b"\n```", valid + valid,
                       unsafe, excess, valid + b" " * gateway.MAX_RESPONSE,
                       b'{"schema_version": 1, "schema_version": 1, "proposals": []}'):
            with self.subTest(output_length=None if output is None else len(output)), self.assertRaisesRegex(ValueError, "^Hermes processing failed"):
                self.invoke(output)

    def test_transcript_limit(self):
        self.backend.transcriber = Mock()
        self.backend.transcriber.transcribe.return_value = (
            iter([SimpleNamespace(text="x" * (gateway.MAX_TRANSCRIPT + 1))]), None,
        )
        with patch.object(gateway, "run_hermes") as hermes:
            with self.assertRaisesRegex(ValueError, "^Hermes processing failed"):
                self.backend(self.audio)
        hermes.assert_not_called()


if __name__ == "__main__":
    unittest.main()
