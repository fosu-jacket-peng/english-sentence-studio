import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import codex_bridge as bridge
from test_app import valid_result


class CodexBridgeTests(unittest.TestCase):
    def test_environment_removes_api_credentials_without_changing_parent(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "secret-openai", "CODEX_API_KEY": "secret-codex", "CODEX_HOME": "test-home"}):
            env = bridge.cli_environment()
            self.assertNotIn("OPENAI_API_KEY", env)
            self.assertNotIn("CODEX_API_KEY", env)
            self.assertEqual(env["CODEX_HOME"], "test-home")
            self.assertEqual(os.environ["OPENAI_API_KEY"], "secret-openai")

    def test_login_status_requires_chatgpt(self):
        with patch("codex_bridge.shutil.which", return_value="codex.exe"), patch("codex_bridge.subprocess.run") as run:
            for output, expected in [("Logged in using ChatGPT", True), ("Logged in using an API key", False), ("Not logged in", False)]:
                run.return_value = subprocess.CompletedProcess([], 0, "", output)
                self.assertEqual(bridge.codex_status()["ready"], expected)
        with patch("codex_bridge.shutil.which", return_value=None):
            self.assertFalse(bridge.codex_status()["installed"])

    def test_structured_analysis_runs_in_isolated_read_only_process(self):
        def complete(args, **kwargs):
            self.assertEqual(args[0], "codex.exe")
            for flag in ["--no-daemon", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check"]:
                self.assertIn(flag, args)
            self.assertEqual(args[args.index("--sandbox") + 1], "read-only")
            self.assertEqual(args[args.index("--ask-for-approval") + 1], "never")
            self.assertIn("shell_tool", args)
            self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", args)
            self.assertNotIn("--model", args)
            self.assertEqual(args[-1], "-")
            self.assertEqual(kwargs["input"], "Test prompt")
            self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
            output = Path(args[args.index("--output-last-message") + 1])
            self.assertEqual(str(output.parent), args[args.index("--cd") + 1])
            output.write_text(json.dumps(valid_result()), encoding="utf-8")
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("codex_bridge.codex_status", return_value={"ready": True}), patch("codex_bridge.shutil.which", return_value="codex.exe"), patch("codex_bridge.subprocess.run", side_effect=complete):
            self.assertEqual(json.loads(bridge.run_codex("Test prompt"))["translation"], "她笑了。")

    def test_unready_login_does_not_start_analysis(self):
        with patch("codex_bridge.codex_status", return_value={"ready": False, "message": "请登录 ChatGPT"}), patch("codex_bridge.subprocess.run") as run:
            with self.assertRaisesRegex(bridge.CodexError, "请登录"):
                bridge.run_codex("test")
            run.assert_not_called()

    def test_timeout_and_quota_errors_do_not_fall_back_to_api(self):
        for error, match in [(subprocess.TimeoutExpired("codex", 240), "超时"), (subprocess.CompletedProcess([], 1, "", "usage limit reached; private details"), "额度")]:
            with self.subTest(error=error), patch("codex_bridge.codex_status", return_value={"ready": True}), patch("codex_bridge.shutil.which", return_value="codex.exe"), patch("codex_bridge.subprocess.run") as run, patch("app.urllib.request.build_opener") as api:
                if isinstance(error, Exception):
                    run.side_effect = error
                else:
                    run.return_value = error
                with self.assertRaisesRegex(app.UserError, match) as exc:
                    app.request_analysis({"provider": "codex"}, "She smiled.", "concise")
                api.assert_not_called()
                self.assertNotIn("private details", str(exc.exception))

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
        self.assertEqual(schema["$defs"]["part"]["properties"]["children"]["items"], {"$ref": "#/$defs/part"})


if __name__ == "__main__":
    unittest.main()
