import copy
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import app


def valid_result():
    return {
        "translation": "她笑了。", "literal_translation": "她笑了。", "pattern": "主语＋谓语",
        "skeleton": "She smiled.", "skeleton_translation": "她笑了。",
        "parts": [{"text": "She ", "role": "subject", "label": "主语", "explanation": "动作发出者", "children": []}, {"text": "smiled.", "role": "predicate", "label": "谓语", "explanation": "一般过去时", "children": []}],
        "grammar_points": [{"title": "过去时", "quote": "smiled", "explanation": "表示过去发生的动作。"}],
        "reading_steps": ["找到主语和谓语。"], "ambiguities": [],
    }


class ProviderTests(unittest.TestCase):
    def test_endpoint_and_insecure_remote_url(self):
        self.assertEqual(app.endpoint("https://api.example.com/v1/", "custom"), "https://api.example.com/v1/chat/completions")
        self.assertEqual(app.endpoint("https://api.openai.com/v1", "openai"), "https://api.openai.com/v1/responses")
        self.assertEqual(app.endpoint("http://localhost:1234/v1", "custom"), "http://localhost:1234/v1/chat/completions")
        for address in ["http://remote.example/v1", "https://key@example.com", "https://example.com?q=x", "https://example.com/chat/completions", "not a url"]:
            with self.subTest(address=address), self.assertRaises(app.UserError):
                app.endpoint(address, "custom")

    def test_invalid_output_is_not_accepted(self):
        for value in [{}, [], {**valid_result(), "parts": []}, {**valid_result(), "reading_steps": "wrong"}, {**valid_result(), "grammar_points": [{}]}]:
            with self.subTest(value=value), self.assertRaises(app.UserError):
                app.validate_analysis(value)
        self.assertEqual(app.parse_model_json('```json\n' + json.dumps(valid_result()) + '\n```')["translation"], "她笑了。")
        for value in ['', 'not json', '{"translation":']:
            with self.assertRaises(app.UserError):
                app.parse_model_json(value)

    def test_provider_payloads_and_no_source_mutation(self):
        for provider in ["deepseek", "openai", "custom"]:
            with self.subTest(provider=provider):
                settings = {"provider": provider, "base_url": "https://example.com/v1", "model": "test", "api_key": "test-secret", "json_mode": True}
                result = valid_result()
                payload = {"output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps(result)}]}], "status": "completed"} if provider == "openai" else {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(result)}}]}
                with patch("app.urllib.request.build_opener") as factory:
                    factory.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps(payload).encode()
                    parsed = app.request_analysis(settings, "She smiled.", "detailed")
                    req = factory.return_value.open.call_args.args[0]
                self.assertEqual(parsed["sentence"], "She smiled.")
                self.assertEqual(parsed["ambiguities"], [])
                body = json.loads(req.data)
                self.assertEqual(req.get_header("Authorization"), "Bearer test-secret")
                if provider == "openai":
                    self.assertFalse(body["store"])
                    self.assertIn("input", body)
                    self.assertTrue(req.full_url.endswith("/responses"))
                else:
                    self.assertEqual(body["response_format"], {"type": "json_object"})
                    self.assertIn("messages", body)
                    self.assertTrue(req.full_url.endswith("/chat/completions"))
                if provider == "deepseek":
                    self.assertEqual(body["thinking"], {"type": "disabled"})

    def test_truncation_and_http_failure_are_useful_errors(self):
        settings = {"provider": "custom", "base_url": "https://example.com", "api_key": "test-secret", "model": "test"}
        with patch("app.urllib.request.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps({"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]}).encode()
            with self.assertRaisesRegex(app.UserError, "截断"):
                app.request_analysis(settings, "She smiled.", "concise")
            factory.return_value.open.side_effect = urllib.error.HTTPError("https://example.com", 401, "secret", {}, io.BytesIO(b"secret"))
            with self.assertRaisesRegex(app.UserError, "密钥无效") as exc:
                app.request_analysis(settings, "She smiled.", "concise")
            self.assertNotIn("test-secret", str(exc.exception))

    def test_mismatched_segments_are_flagged(self):
        payload = {"choices": [{"message": {"content": json.dumps(valid_result())}}]}
        with patch("app.urllib.request.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps(payload).encode()
            result = app.request_analysis({"provider": "custom", "base_url": "http://localhost:1234", "model": "local"}, "They smiled.", "concise")
        self.assertTrue(result["ambiguities"])
        self.assertEqual(result["sentence"], "They smiled.")


class StorageAndHTTPTests(unittest.TestCase):
    def setUp(self):
        self.status_patch = patch("app.codex_status", return_value={"installed": True, "ready": True, "message": "测试登录正常"})
        self.status_patch.start()
        self.addCleanup(self.status_patch.stop)
        self.warm_patch = patch("app.warm_codex")
        self.warm_patch.start()
        self.addCleanup(self.warm_patch.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.state = app.State(self.temp.name)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.state))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def request(self, path, data=None, headers=None, token=True):
        h = {"Content-Type": "application/json"}
        if token:
            h["X-App-Token"] = self.state.token
        h.update(headers or {})
        req = urllib.request.Request(self.base + path, data=None if data is None else json.dumps(data).encode(), headers=h)
        try:
            response = urllib.request.urlopen(req)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            raw = response.read()
            return response.status, json.loads(raw) if "application/json" in response.headers.get("Content-Type", "") else raw

    def settings(self, **overrides):
        return {"provider": "deepseek", **app.PROVIDERS["deepseek"], "api_key": "test-secret", "remember": False, **overrides}

    def test_key_lifetime_opt_in_and_no_key_echo(self):
        status, result = self.request("/api/settings", self.settings())
        self.assertEqual(status, 200)
        self.assertTrue(result["has_key"])
        self.assertNotIn("api_key", result)
        self.assertNotIn("test-secret", self.state.settings_path.read_text())
        self.assertEqual(app.State(self.temp.name).settings["api_key"], "")
        self.request("/api/settings", self.settings(remember=True))
        self.assertEqual(app.State(self.temp.name).settings["api_key"], "test-secret")
        self.request("/api/settings", self.settings(api_key="", remember=False))
        self.assertEqual(self.state.settings["api_key"], "test-secret")
        self.assertNotIn("test-secret", self.state.settings_path.read_text())
        self.request("/api/settings", self.settings(api_key="", base_url="https://another.example/v1"))
        self.assertEqual(self.state.settings["api_key"], "")
        self.request("/api/settings", self.settings(clear_key=True))
        self.assertEqual(self.state.settings["api_key"], "")

    def test_origin_token_and_host_guards(self):
        self.assertEqual(self.request("/api/settings", self.settings(), token=False)[0], 403)
        self.assertEqual(self.request("/api/settings", self.settings(), {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request("/api/bootstrap", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request("/api/bootstrap", headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request("/api/history", token=False)[0], 403)
        self.assertEqual(self.request("/api/bootstrap", token=False)[0], 200)
        self.assertEqual(self.request("/.local/settings.json")[0], 404)

    def test_analysis_history_roundtrip_and_deletion(self):
        result = {**valid_result(), "sentence": "She smiled.", "model": "test", "created_at": "2026-12-15T10:00:00+08:00"}
        with patch("app.request_analysis", return_value=copy.deepcopy(result)):
            status, saved = self.request("/api/analyze", {"sentence": "She smiled.", "detail": "concise"})
        self.assertEqual(status, 200)
        self.assertEqual(self.request("/api/history")[1][0]["id"], saved["id"])
        self.assertEqual(self.request("/api/history/" + saved["id"])[1], saved)
        self.assertEqual(len(app.State(self.temp.name).history()), 1)
        self.request("/api/history/delete", {"id": saved["id"]})
        self.assertEqual(self.request("/api/history")[1], [])
        self.assertEqual(self.request("/api/history/" + saved["id"])[0], 404)

    def test_input_and_settings_validation(self):
        for value in ["", " " * 3, "a" * 4001, 123]:
            with self.subTest(value=str(value)[:10]):
                self.assertEqual(self.request("/api/analyze", {"sentence": value})[0], 400)
        self.assertEqual(self.request("/api/settings", self.settings(model=""))[0], 400)
        self.assertEqual(self.request("/api/settings", self.settings(api_key="bad\nkey"))[0], 400)
        self.assertEqual(self.request("/api/settings", self.settings(base_url="http://remote.example"))[0], 400)
        with patch("app.request_analysis", side_effect=app.UserError("接口失败", 502)):
            self.assertEqual(self.request("/api/analyze", {"sentence": "She smiled."})[0], 502)
        self.assertEqual(self.request("/api/history")[1], [])

    def test_codex_default_settings_and_status(self):
        self.assertEqual(self.state.settings["provider"], "codex")
        self.assertTrue(self.request("/api/bootstrap", token=False)[1]["settings"]["codex_status"]["ready"])
        self.assertTrue(self.request("/api/codex/status")[1]["ready"])
        self.assertEqual(self.request("/api/codex/status", token=False)[0], 403)
        self.assertIn("running", self.request("/api/codex/runtime")[1])
        self.assertEqual(self.request("/api/codex/runtime", token=False)[0], 403)
        status, saved = self.request("/api/settings", {"provider": "codex", "api_key": "discard-this", "remember": True})
        self.assertEqual(status, 200)
        self.assertEqual(saved["base_url"], "")
        self.assertFalse(saved["has_key"])
        self.assertFalse(saved["remember"])
        self.assertNotIn("discard-this", self.state.settings_path.read_text())

    def test_concurrent_analysis_is_not_submitted_twice(self):
        self.state.analysis_lock.acquire()
        try:
            with patch("app.request_analysis") as analyze:
                self.assertEqual(self.request("/api/analyze", {"sentence": "She smiled."})[0], 409)
                analyze.assert_not_called()
        finally:
            self.state.analysis_lock.release()

    def test_real_http_roundtrip_to_local_test_provider(self):
        received = []

        class TestProvider(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                received.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                payload = json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(valid_result())}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        upstream = ThreadingHTTPServer(("127.0.0.1", 0), TestProvider)
        thread = threading.Thread(target=upstream.serve_forever, daemon=True)
        thread.start()
        try:
            settings = self.settings(provider="custom", base_url=f"http://127.0.0.1:{upstream.server_port}/v1", api_key="", model="test-local-only")
            self.assertEqual(self.request("/api/settings", settings)[0], 200)
            status, result = self.request("/api/analyze", {"sentence": "She smiled.", "detail": "concise"})
            self.assertEqual(status, 200)
            self.assertEqual(result["translation"], "她笑了。")
            self.assertEqual(result["model"], "test-local-only")
            self.assertEqual(received[0][0], "/v1/chat/completions")
            self.assertIn("She smiled.", received[0][1]["messages"][-1]["content"])
            self.assertEqual(len(self.request("/api/history")[1]), 1)
        finally:
            upstream.shutdown()
            upstream.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
