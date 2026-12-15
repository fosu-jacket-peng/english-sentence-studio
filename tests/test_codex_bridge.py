import json
import os
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import codex_bridge as bridge
from test_app import valid_result

REAL_POPEN = subprocess.Popen
FIXTURE = Path(__file__).with_name("fake_codex_server.py")


class ResidentServiceTests(unittest.TestCase):
    def setUp(self):
        self.mode = "normal"
        self.commands = []
        self.service = bridge.CodexService()
        self.addCleanup(self.service.close)
        self.which = patch("codex_bridge.shutil.which", return_value="codex.exe")
        self.which.start()
        self.addCleanup(self.which.stop)

        def launch(args, **kwargs):
            self.commands.append(args)
            return REAL_POPEN([sys.executable, str(FIXTURE), self.mode], **kwargs)
        self.popen = patch("codex_bridge.subprocess.Popen", side_effect=launch)
        self.popen.start()
        self.addCleanup(self.popen.stop)

    def test_reuses_process_but_creates_independent_ephemeral_threads(self):
        first = json.loads(self.service.run("first sentence"))
        second = json.loads(self.service.run("second sentence"))
        self.assertEqual(first["pid"], second["pid"])
        self.assertEqual(self.service.starts, 1)
        self.assertEqual(self.service.completed, 2)
        self.assertNotEqual(first["thread_id"], second["thread_id"])
        self.assertEqual(second["answer"], "second sentence")
        options = first["thread_options"]
        self.assertTrue(options["ephemeral"])
        self.assertEqual(options["sandbox"], "read-only")
        self.assertEqual(options["approvalPolicy"], "never")
        self.assertEqual(options["modelProvider"], "openai")
        self.assertEqual(options["config"]["mcp_servers"]["server.with.dot"], {"enabled": False})
        self.assertFalse(options["config"]["features"]["shell_tool"])
        self.assertTrue(self.service.last_timing["reused_service"])
        command = self.commands[0]
        self.assertIn("app-server", command)
        self.assertIn("--stdio", command)
        self.assertNotIn("exec", command)
        self.assertNotIn("--model", command)

    def test_warmup_does_not_run_a_model_turn(self):
        self.service.warm_up()
        self.assertTrue(self.service.snapshot()["running"])
        self.assertEqual(self.service.completed, 0)
        self.service.run("after warmup")
        self.assertEqual(self.service.starts, 1)
        self.assertTrue(self.service.last_timing["reused_service"])

    def test_effort_is_explicit_on_thread_and_turn_without_changing_shared_defaults(self):
        low = json.loads(self.service.run("quick", effort="low"))
        self.assertEqual(low["thread_options"]["config"]["model_reasoning_effort"], "low")
        self.assertEqual(low["turn_effort"], "low")
        self.assertEqual(self.service.last_timing["reasoning_effort"], "low")
        high = json.loads(self.service.run("detailed", effort="high"))
        self.assertEqual(high["pid"], low["pid"])
        self.assertEqual(high["thread_options"]["config"]["model_reasoning_effort"], "high")
        self.assertEqual(high["turn_effort"], "high")
        self.assertEqual(self.service.last_timing["reasoning_effort"], "high")
        self.assertNotIn("model_reasoning_effort", self.service.thread_config)

    def test_unconfirmed_effort_does_not_silently_submit_at_a_higher_setting(self):
        self.mode = "wrong_effort"
        with self.assertRaisesRegex(bridge.CodexError, "未确认"):
            self.service.run("quick", effort="low")
        self.assertEqual(self.service.completed, 0)

    def test_stopped_process_is_restarted_on_next_explicit_request(self):
        first = json.loads(self.service.run("first"))
        self.service.process.kill()
        self.service.process.wait(timeout=3)
        second = json.loads(self.service.run("second"))
        self.assertNotEqual(first["pid"], second["pid"])
        self.assertEqual(self.service.starts, 2)
        self.assertFalse(self.service.last_timing["reused_service"])

    def test_crash_is_reported_without_replaying_the_submitted_request(self):
        self.mode = "crash"
        with self.assertRaisesRegex(bridge.CodexError, "意外退出"):
            self.service.run("must not retry")
        self.assertEqual(self.service.starts, 1)
        self.assertFalse(self.service.snapshot()["running"])
        self.mode = "normal"
        self.assertEqual(json.loads(self.service.run("new request"))["answer"], "new request")
        self.assertEqual(self.service.starts, 2)

    def test_timeout_resets_service(self):
        self.mode = "timeout"
        with patch("codex_bridge.TIMEOUT", 0.2):
            with self.assertRaisesRegex(bridge.CodexError, "超时"):
                self.service.run("timeout")
        self.assertFalse(self.service.snapshot()["running"])
        self.assertIsNone(self.service.process)

    def test_quota_error_keeps_service_and_does_not_expose_raw_diagnostics(self):
        self.mode = "quota"
        with self.assertRaisesRegex(bridge.CodexError, "额度") as exc:
            self.service.run("quota")
        self.assertNotIn("PRIVATE DIAGNOSTICS", str(exc.exception))
        self.assertTrue(self.service.snapshot()["running"])
        self.assertEqual(self.service.starts, 1)

    def test_api_key_login_is_rejected(self):
        self.mode = "apikey"
        with self.assertRaisesRegex(bridge.CodexError, "ChatGPT 登录"):
            self.service.run("do not submit")
        self.assertFalse(self.service.snapshot()["running"])
        self.assertEqual(self.service.completed, 0)

    def test_authentication_changes_are_checked_on_existing_connection(self):
        self.mode = "auth_change"
        self.service.warm_up()
        with self.assertRaisesRegex(bridge.CodexError, "ChatGPT 登录"):
            self.service.run("do not submit")
        self.assertEqual(self.service.completed, 0)
        self.assertEqual(self.service.starts, 1)

    def test_unexpected_tool_requests_are_denied(self):
        self.mode = "tool_request"
        self.assertTrue(json.loads(self.service.run("test"))["request_denied"])

    def test_close_removes_process_and_temporary_directory(self):
        self.service.warm_up()
        process = self.service.process
        directory = Path(self.service.directory.name)
        self.service.close()
        self.assertIsNotNone(process.poll())
        self.assertFalse(directory.exists())
        self.assertFalse(self.service.snapshot()["running"])
        with self.assertRaisesRegex(bridge.CodexError, "关闭"):
            self.service.run("must not restart")

    def test_close_interrupts_an_active_wait(self):
        self.mode = "timeout"
        self.service.warm_up()
        entered = threading.Event()
        original_rpc = self.service._rpc
        errors = []

        def rpc(method, *args, **kwargs):
            if method == "turn/start":
                entered.set()
            return original_rpc(method, *args, **kwargs)

        def run():
            try:
                self.service.run("interrupt")
            except bridge.CodexError as exc:
                errors.append(exc)

        with patch.object(self.service, "_rpc", side_effect=rpc):
            worker = threading.Thread(target=run)
            worker.start()
            self.assertTrue(entered.wait(timeout=5))
            self.service.close()
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors), 1)


class CodexBridgeTests(unittest.TestCase):
    def test_environment_removes_api_credentials_without_changing_parent(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "secret-openai", "CODEX_API_KEY": "secret-codex", "OPENAI_BASE_URL": "https://unused.example", "CODEX_HOME": "test-home"}):
            env = bridge.cli_environment()
            self.assertNotIn("OPENAI_API_KEY", env)
            self.assertNotIn("CODEX_API_KEY", env)
            self.assertNotIn("OPENAI_BASE_URL", env)
            self.assertEqual(env["CODEX_HOME"], "test-home")
            self.assertEqual(os.environ["OPENAI_API_KEY"], "secret-openai")

    def test_login_status_requires_chatgpt(self):
        with patch("codex_bridge.shutil.which", return_value="codex.exe"), patch("codex_bridge.subprocess.run") as run:
            for output, expected in [("Logged in using ChatGPT", True), ("Logged in using an API key", False), ("Not logged in", False)]:
                run.return_value = subprocess.CompletedProcess([], 0, "", output)
                self.assertEqual(bridge.codex_status()["ready"], expected)
        with patch("codex_bridge.shutil.which", return_value=None):
            self.assertFalse(bridge.codex_status()["installed"])

    def test_errors_never_fall_back_to_api(self):
        with patch("app.run_codex", side_effect=bridge.CodexError("会员额度不足")), patch("app.urllib.request.build_opener") as api:
            with self.assertRaisesRegex(app.UserError, "额度"):
                app.request_analysis({"provider": "codex"}, "She smiled.", "concise")
            api.assert_not_called()

    def test_codex_result_uses_existing_validation_and_metadata(self):
        with patch("app.run_codex", return_value=json.dumps(valid_result())):
            result = app.request_analysis({"provider": "codex"}, "She smiled.", "detailed")
        self.assertEqual(result["provider"], "codex")
        self.assertEqual(result["sentence"], "She smiled.")
        self.assertIn("ChatGPT", result["model"])
        with patch("app.run_codex", return_value='{"translation":"incomplete"}'):
            with self.assertRaises(app.UserError):
                app.request_analysis({"provider": "codex"}, "She smiled.", "concise")

    def test_schema_fields_match_renderer_contract(self):
        schema = json.loads(bridge.SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(set(schema["required"]), set(app.SCHEMA))
        self.assertFalse(schema["additionalProperties"])


if __name__ == "__main__":
    unittest.main()
