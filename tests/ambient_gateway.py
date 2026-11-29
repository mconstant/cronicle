from http.client import HTTPConnection
import importlib.util
import json
from pathlib import Path
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

path = Path(__file__).resolve().parents[1] / "scripts/ambient-gateway.py"
spec = importlib.util.spec_from_file_location("ambient_gateway", path)
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)


class GatewayTest(unittest.TestCase):
    def setUp(self):
        self.received = []
        self.result = {"schema_version": 1, "proposals": [
            {"action": "add", "title": "Gather supplies"},
        ]}
        server = gateway.HTTPServer(("127.0.0.1", 0), gateway.handler("local-test-code", self.process))
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.port = server.server_port
        self.url = f"http://127.0.0.1:{server.server_port}/ambient"
        self.audio = b"test-audio"

    def process(self, audio):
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

    def test_authenticated_clip_returns_proposals(self):
        with self.post() as response:
            self.assertEqual(json.load(response), self.result)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(self.received, [self.audio])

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

    def test_provider_sends_transcript_as_input_without_tools(self):
        completed = {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps({"proposals": self.result["proposals"]})},
        ]}]}
        with patch.object(gateway, "openai_request", side_effect=[{"text": "Gather supplies"}, completed]) as api:
            self.assertEqual(gateway.process_openai(self.audio, "test-provider-key", "gpt-5-mini"), self.result)
        self.assertEqual(api.call_args_list[0].args[0], "audio/transcriptions")
        request = json.loads(api.call_args_list[1].args[3])
        self.assertEqual(request["input"], "Gather supplies")
        self.assertFalse(request["store"])
        self.assertNotIn("tools", request)



if __name__ == "__main__":
    unittest.main()
