import json
import unittest
from unittest.mock import patch

import app
import test_app as base_tests

valid_result = base_tests.valid_result


def quick_result():
    value = valid_result()
    for key in ("literal_translation", "skeleton_translation", "reading_steps"):
        value.pop(key)
    for part in value["parts"]:
        part.pop("label")
    for point in value["grammar_points"]:
        point.pop("title")
    return value


class QuickAnalysisTests(unittest.TestCase):
    def test_quick_schema_omits_optional_lessons_and_generated_labels(self):
        schema = app.OUTPUT_SCHEMAS["concise"]
        self.assertEqual(set(schema["properties"]), set(quick_result()))
        self.assertNotIn("label", schema["$defs"]["part"]["properties"])
        self.assertNotIn("title", schema["properties"]["grammar_points"]["items"]["properties"])
        self.assertEqual(schema["properties"]["grammar_points"]["maxItems"], 2)

    def test_normalizes_only_the_required_four_sections(self):
        result = app.parse_model_json(json.dumps(quick_result()), "concise")
        self.assertEqual(result["translation"], "她笑了。")
        self.assertEqual(result["parts"][0]["label"], "主语")
        self.assertEqual(result["parts"][1]["label"], "谓语")
        self.assertEqual(result["grammar_points"][0]["title"], "语法要点 1")
        self.assertEqual(result["literal_translation"], "")
        self.assertEqual(result["skeleton_translation"], "")
        self.assertEqual(result["reading_steps"], [])

    def test_quick_mode_still_rejects_missing_structure_and_excess_points(self):
        for change in [{"translation": ""}, {"parts": []}, {"parts": [{"text": "She"}]}, {"grammar_points": [{}]}, {"grammar_points": quick_result()["grammar_points"] * 3}]:
            with self.subTest(change=change), self.assertRaises(app.UserError):
                app.validate_analysis({**quick_result(), **change}, "concise")

    def test_modes_send_different_prompts_and_output_schemas(self):
        for mode, response in [("concise", quick_result()), ("detailed", valid_result())]:
            with self.subTest(mode=mode), patch("app.run_codex", return_value=json.dumps(response)) as model:
                result = app.request_analysis({"provider": "codex"}, "She smiled.", mode)
                self.assertEqual(result["detail"], mode)
                self.assertIs(model.call_args.kwargs["schema"], app.OUTPUT_SCHEMAS[mode])
                self.assertEqual(model.call_args.kwargs["effort"], "low" if mode == "concise" else "high")
                if mode == "concise":
                    self.assertIn("最多两", model.call_args.args[0])
                    self.assertEqual(result["reading_steps"], [])
                else:
                    self.assertTrue(result["literal_translation"])
                    self.assertTrue(result["reading_steps"])


class ExpansionHTTPTests(unittest.TestCase):
    # 复用本机 HTTP 测试环境的助手，不继承其测试用例。
    setUp = base_tests.StorageAndHTTPTests.setUp
    tearDown = base_tests.StorageAndHTTPTests.tearDown
    request = base_tests.StorageAndHTTPTests.request

    def record(self):
        return self.state.add_history({**valid_result(), "literal_translation": "", "skeleton_translation": "", "reading_steps": [],
                                      "sentence": "She smiled.", "model": "test", "created_at": "2026-12-15T10:00:00+08:00", "detail": "concise"})

    def detailed(self):
        return {**valid_result(), "sentence": "She smiled.", "model": "test", "created_at": "2026-12-15T10:01:00+08:00", "detail": "detailed"}

    def test_expansion_upgrades_one_record_preserves_quick_view_and_is_cached(self):
        original = self.record()
        with patch("app.request_analysis", return_value=self.detailed()) as model:
            status, expanded = self.request("/api/expand", {"id": original["id"]})
            self.assertEqual(status, 200)
            self.assertEqual(model.call_args.args[1:], ("She smiled.", "detailed"))
            self.assertEqual(expanded["id"], original["id"])
            self.assertEqual(expanded["concise_version"], original)
            self.assertEqual(len(self.state.history()), 1)
            self.assertEqual(self.request("/api/history/" + original["id"])[1], expanded)
            second_status, second = self.request("/api/expand", {"id": original["id"]})
            self.assertEqual(second_status, 200)
            self.assertEqual(second, expanded)
            self.assertEqual(model.call_count, 1)

    def test_failure_keeps_the_quick_record_and_releases_the_request_lock(self):
        original = self.record()
        with patch("app.request_analysis", side_effect=app.UserError("模型调用失败", 502)):
            self.assertEqual(self.request("/api/expand", {"id": original["id"]})[0], 502)
        self.assertEqual(self.state.get_history(original["id"]), original)
        self.assertFalse(self.state.analysis_lock.locked())

    def test_invalid_ids_and_cross_site_requests_do_not_submit_a_model_call(self):
        original = self.record()
        with patch("app.request_analysis") as model:
            self.assertEqual(self.request("/api/expand", {"id": "not-found"})[0], 404)
            self.assertEqual(self.request("/api/expand", {"id": 12})[0], 400)
            self.assertEqual(self.request("/api/expand", {"id": original["id"]}, token=False)[0], 403)
            self.assertEqual(self.request("/api/expand", {"id": original["id"]}, {"Origin": "https://evil.example"})[0], 403)
            model.assert_not_called()

    def test_legacy_detailed_records_are_returned_without_reanalysis(self):
        legacy = self.detailed()
        legacy.pop("detail")
        saved = self.state.add_history(legacy)
        with patch("app.request_analysis") as model:
            self.assertEqual(self.request("/api/expand", {"id": saved["id"]})[1], saved)
            model.assert_not_called()

    def test_deleted_record_is_not_resurrected_during_expansion(self):
        original = self.record()

        def deleted(*args):
            with self.state.db() as db:
                db.execute("DELETE FROM history WHERE id = ?", (original["id"],))
            return self.detailed()

        with patch("app.request_analysis", side_effect=deleted):
            self.assertEqual(self.request("/api/expand", {"id": original["id"]})[0], 404)
        self.assertEqual(self.state.history(), [])

    def test_busy_request_does_not_generate_details_twice(self):
        original = self.record()
        self.state.analysis_lock.acquire()
        try:
            with patch("app.request_analysis") as model:
                self.assertEqual(self.request("/api/expand", {"id": original["id"]})[0], 409)
                model.assert_not_called()
        finally:
            self.state.analysis_lock.release()


if __name__ == "__main__":
    unittest.main()
