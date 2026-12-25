import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import ci_result

ALL_COMPONENTS_JSON = '["indexer","crawler","api","mcp","chat"]'


def make_outputs(
    python_components: str = "[]",
    web: str = "false",
    openapi: str = "false",
    e2e: str = "false",
    it_components: str = "[]",
    admin_real_backend: str = "false",
    ci_scripts: str = "false",
    **extra: str,
) -> dict[str, str]:
    return {
        "python_components": python_components,
        "web": web,
        "openapi": openapi,
        "e2e": e2e,
        "it_components": it_components,
        "admin_real_backend": admin_real_backend,
        "ci_scripts": ci_scripts,
        "all": "false",
        "reason": "テスト",
        **extra,
    }


def make_needs(
    outputs: dict[str, str] | None = None,
    results: dict[str, str] | None = None,
    changes_result: str = "success",
) -> dict[str, dict[str, object]]:
    """全ジョブが skipped の needs を作り、results で上書きする。"""
    needs: dict[str, dict[str, object]] = {
        name: {"result": "skipped", "outputs": {}} for name in ci_result.EXPECTED_JOBS
    }
    needs["changes"] = {
        "result": changes_result,
        "outputs": make_outputs() if outputs is None else outputs,
    }
    for name, result in (results or {}).items():
        needs[name]["result"] = result
    return needs


def evaluate(needs: object) -> ci_result.Verdict:
    return ci_result.evaluate(json.dumps(needs))


ALL_REQUIRED_OUTPUTS = make_outputs(
    python_components=ALL_COMPONENTS_JSON,
    web="true",
    openapi="true",
    e2e="true",
    it_components=ALL_COMPONENTS_JSON,
    admin_real_backend="true",
    ci_scripts="true",
)
ALL_SUCCESS = {name: "success" for name in ci_result.EXPECTED_JOBS}


class EvaluateTest(unittest.TestCase):
    def test_all_required_and_success_passes(self) -> None:
        verdict = evaluate(make_needs(ALL_REQUIRED_OUTPUTS, ALL_SUCCESS))
        self.assertTrue(verdict.passed, verdict.problems)

    def test_nothing_required_and_everything_skipped_passes(self) -> None:
        verdict = evaluate(make_needs(make_outputs(), {"changes": "success"}))
        self.assertTrue(verdict.passed, verdict.problems)
        self.assertEqual(
            [row.name for row in verdict.rows if row.required is False],
            [name for name in ci_result.EXPECTED_JOBS if name != "changes"],
        )

    def test_partial_selection_passes_with_other_jobs_skipped(self) -> None:
        outputs = make_outputs(python_components='["crawler"]', it_components='["crawler","api"]')
        verdict = evaluate(make_needs(outputs, {"python": "success", "it": "success"}))
        self.assertTrue(verdict.passed, verdict.problems)

    def test_failure_fails(self) -> None:
        for job in ci_result.EXPECTED_JOBS[1:]:
            with self.subTest(job):
                results = {**ALL_SUCCESS, job: "failure"}
                self.assertFalse(evaluate(make_needs(ALL_REQUIRED_OUTPUTS, results)).passed)

    def test_cancelled_fails(self) -> None:
        for job in ci_result.EXPECTED_JOBS[1:]:
            with self.subTest(job):
                results = {**ALL_SUCCESS, job: "cancelled"}
                self.assertFalse(evaluate(make_needs(ALL_REQUIRED_OUTPUTS, results)).passed)

    def test_required_but_skipped_fails(self) -> None:
        for job in ci_result.EXPECTED_JOBS[1:]:
            with self.subTest(job):
                results = {**ALL_SUCCESS, job: "skipped"}
                verdict = evaluate(make_needs(ALL_REQUIRED_OUTPUTS, results))
                self.assertFalse(verdict.passed)
                self.assertTrue(any(job in problem for problem in verdict.problems))

    def test_each_flag_requires_its_job(self) -> None:
        cases = {
            "ci-scripts": make_outputs(ci_scripts="true"),
            "python": make_outputs(python_components='["api"]'),
            "web": make_outputs(web="true"),
            "openapi": make_outputs(openapi="true"),
            "it": make_outputs(it_components='["indexer"]'),
            "admin-real-backend": make_outputs(admin_real_backend="true"),
        }
        for job, outputs in cases.items():
            with self.subTest(job):
                self.assertFalse(evaluate(make_needs(outputs)).passed)
                self.assertTrue(evaluate(make_needs(outputs, {job: "success"})).passed)

    def test_e2e_requires_both_e2e_and_e2e_report(self) -> None:
        outputs = make_outputs(e2e="true")
        self.assertFalse(evaluate(make_needs(outputs)).passed)
        self.assertFalse(evaluate(make_needs(outputs, {"e2e": "success"})).passed)
        self.assertFalse(evaluate(make_needs(outputs, {"e2e-report": "success"})).passed)
        self.assertTrue(
            evaluate(make_needs(outputs, {"e2e": "success", "e2e-report": "success"})).passed
        )

    def test_admin_real_backend_is_required_only_when_selected(self) -> None:
        # 不要なら skipped で成功。必要なら success 以外(skipped・failure・cancelled)は失敗。
        others_success = {name: "success" for name in ci_result.EXPECTED_JOBS[1:]}
        not_selected = make_outputs(
            python_components=ALL_COMPONENTS_JSON,
            web="true",
            openapi="true",
            e2e="true",
            it_components=ALL_COMPONENTS_JSON,
            ci_scripts="true",
        )
        skipped = {**others_success, "admin-real-backend": "skipped"}
        self.assertTrue(evaluate(make_needs(not_selected, skipped)).passed)
        for result in ("skipped", "failure", "cancelled"):
            with self.subTest(result):
                results = {**others_success, "admin-real-backend": result}
                verdict = evaluate(make_needs(ALL_REQUIRED_OUTPUTS, results))
                self.assertFalse(verdict.passed)
                self.assertTrue(
                    any("admin-real-backend" in problem for problem in verdict.problems)
                )

    def test_e2e_report_skipped_after_successful_e2e_fails(self) -> None:
        verdict = evaluate(make_needs(make_outputs(e2e="true"), {"e2e": "success"}))
        self.assertFalse(verdict.passed)
        self.assertTrue(any("e2e-report" in problem for problem in verdict.problems))

    def test_not_required_job_that_failed_or_was_cancelled_still_fails(self) -> None:
        for result in ("failure", "cancelled"):
            with self.subTest(result):
                verdict = evaluate(make_needs(make_outputs(), {"web": result}))
                self.assertFalse(verdict.passed)
                self.assertTrue(any("web" in problem for problem in verdict.problems))

    def test_changes_not_success_fails(self) -> None:
        for changes_result in ("failure", "cancelled", "skipped"):
            with self.subTest(changes_result):
                # changes が失敗していても、出力に何が入っていても成功にしない。
                downstream_success = {**ALL_SUCCESS, "changes": changes_result}
                needs = make_needs(ALL_REQUIRED_OUTPUTS, downstream_success)
                needs["changes"]["result"] = changes_result
                self.assertFalse(evaluate(needs).passed)

    def test_changes_failure_without_outputs_fails(self) -> None:
        needs = make_needs({}, {}, "failure")
        verdict = evaluate(needs)
        self.assertFalse(verdict.passed)
        # 空のリストだと all() が常に真になるので、件数も確かめる。
        self.assertEqual(len(verdict.rows), len(ci_result.EXPECTED_JOBS))
        self.assertTrue(all(row.required is None for row in verdict.rows))


class InvalidInputTest(unittest.TestCase):
    def assert_fails(self, verdict: ci_result.Verdict) -> None:
        self.assertFalse(verdict.passed)
        self.assertTrue(any("入力が不正" in problem for problem in verdict.problems))

    def test_missing_or_broken_json_fails(self) -> None:
        for raw in (None, "", "   ", "{", "not json"):
            with self.subTest(raw):
                self.assert_fails(ci_result.evaluate(raw))

    def test_unexpected_json_shape_fails(self) -> None:
        for value in ([], "text", 1, None):
            with self.subTest(value):
                self.assert_fails(evaluate(value))

    def test_missing_job_fails(self) -> None:
        for job in ci_result.EXPECTED_JOBS:
            with self.subTest(job):
                needs = make_needs()
                del needs[job]
                self.assert_fails(evaluate(needs))

    def test_job_entry_is_not_object_fails(self) -> None:
        needs = make_needs()
        needs["web"] = "success"  # type: ignore[assignment]
        self.assert_fails(evaluate(needs))

    def test_unexpected_result_value_fails(self) -> None:
        for result in ("succeeded", "Success", "", None, 0):
            with self.subTest(result):
                needs = make_needs()
                needs["web"]["result"] = result
                self.assert_fails(evaluate(needs))

    def test_missing_flag_in_changes_outputs_fails(self) -> None:
        flags = (
            "python_components",
            "web",
            "openapi",
            "e2e",
            "it_components",
            "admin_real_backend",
            "ci_scripts",
        )
        for flag in flags:
            with self.subTest(flag):
                outputs = make_outputs()
                del outputs[flag]
                self.assert_fails(evaluate(make_needs(outputs)))

    def test_missing_changes_outputs_fails(self) -> None:
        needs = make_needs()
        del needs["changes"]["outputs"]
        self.assert_fails(evaluate(needs))

    def test_invalid_boolean_flag_fails(self) -> None:
        for value in ("True", "1", "", "yes", True):
            with self.subTest(value):
                self.assert_fails(evaluate(make_needs(make_outputs(web=value))))  # type: ignore[arg-type]
                self.assert_fails(
                    evaluate(make_needs(make_outputs(admin_real_backend=value)))  # type: ignore[arg-type]
                )

    def test_invalid_component_flag_fails(self) -> None:
        for value in ("", "api", "{}", '["web"]', "[1]", '"api"', "[", "null"):
            with self.subTest(value):
                self.assert_fails(evaluate(make_needs(make_outputs(python_components=value))))
                self.assert_fails(evaluate(make_needs(make_outputs(it_components=value))))

    def test_outputs_not_object_fails(self) -> None:
        needs = make_needs()
        needs["changes"]["outputs"] = "oops"
        self.assert_fails(evaluate(needs))

    def test_invalid_changes_outputs_keep_rows_without_requirement(self) -> None:
        verdict = evaluate(make_needs(make_outputs(web="maybe"), ALL_SUCCESS))
        self.assert_fails(verdict)
        self.assertEqual(len(verdict.rows), len(ci_result.EXPECTED_JOBS))
        self.assertTrue(all(row.required is None for row in verdict.rows))

    def test_invalid_input_never_passes_even_if_all_jobs_succeeded(self) -> None:
        outputs = dict(ALL_REQUIRED_OUTPUTS)
        outputs["web"] = "maybe"
        self.assertFalse(evaluate(make_needs(outputs, ALL_SUCCESS)).passed)


class FlakyCountTest(unittest.TestCase):
    def _needs_with_flaky(self, value: object | None) -> dict[str, dict[str, object]]:
        needs = make_needs(make_outputs(e2e="true"), {"e2e": "success", "e2e-report": "success"})
        if value is not None:
            needs["e2e-report"]["outputs"] = {ci_result.FLAKY_OUTPUT_NAME: value}
        return needs

    def test_flaky_count_is_read(self) -> None:
        verdict = evaluate(self._needs_with_flaky("3"))
        self.assertTrue(verdict.passed)
        self.assertEqual(verdict.flaky_count, "3")

    def test_flaky_count_omitted_when_not_given(self) -> None:
        self.assertIsNone(evaluate(self._needs_with_flaky(None)).flaky_count)
        self.assertIsNone(evaluate(self._needs_with_flaky("")).flaky_count)

    def test_invalid_flaky_count_does_not_change_the_verdict(self) -> None:
        verdict = evaluate(self._needs_with_flaky("many"))
        self.assertTrue(verdict.passed)
        self.assertIn("不明", verdict.flaky_count or "")


class RenderSummaryTest(unittest.TestCase):
    def test_success_summary(self) -> None:
        outputs = make_outputs(python_components='["crawler"]', web="false")
        needs = make_needs(outputs, {"python": "success"})
        summary = ci_result.render_summary(evaluate(needs))
        self.assertIn("CI の結果: 成功", summary)
        self.assertIn("| python | success | 必要 |", summary)
        self.assertIn("| web | skipped | 不要 |", summary)
        self.assertNotIn("flaky", summary)

    def test_not_required_list_contains_only_not_required_jobs(self) -> None:
        outputs = make_outputs(python_components='["crawler"]', web="true")
        needs = make_needs(outputs, {"python": "success", "web": "success"})
        summary = ci_result.render_summary(evaluate(needs))
        line = next(
            line
            for line in summary.splitlines()
            if line.startswith("変更検知で不要と判断されたジョブ:")
        )
        listed_jobs = [name.strip() for name in line.partition(":")[2].split(",")]
        # 必要なジョブ(changes を含む)を載せず、不要なジョブをすべて載せる。
        self.assertEqual(
            listed_jobs,
            ["ci-scripts", "openapi", "e2e", "e2e-report", "it", "admin-real-backend"],
            line,
        )

    def test_failure_summary_lists_problems(self) -> None:
        needs = make_needs(make_outputs(web="true"))
        summary = ci_result.render_summary(evaluate(needs))
        self.assertIn("CI の結果: 失敗", summary)
        self.assertIn("web ジョブは必要だが skipped", summary)

    def test_flaky_is_shown_when_given(self) -> None:
        needs = make_needs(make_outputs(e2e="true"), {"e2e": "success", "e2e-report": "success"})
        needs["e2e-report"]["outputs"] = {ci_result.FLAKY_OUTPUT_NAME: "2"}
        summary = ci_result.render_summary(evaluate(needs))
        self.assertIn("flaky(リトライで成功した E2E)の件数: 2", summary)

    def test_invalid_flaky_value_is_shown_as_code_span(self) -> None:
        # 出力の値は外部から来るので、Markdown を壊さないようコードスパンにする。
        needs = make_needs(make_outputs(e2e="true"), {"e2e": "success", "e2e-report": "success"})
        needs["e2e-report"]["outputs"] = {ci_result.FLAKY_OUTPUT_NAME: "a`b|c"}
        summary = ci_result.render_summary(evaluate(needs))
        self.assertIn("件数: 不明(値: `` a`b|c ``)", summary)

    def test_changes_reason_is_shown_as_code_span(self) -> None:
        outputs = make_outputs(reason="全件実行: docs/*.md と `a_b` は <限定> できない")
        summary = ci_result.render_summary(evaluate(make_needs(outputs)))
        self.assertIn(
            "変更検知の判定理由: `` 全件実行: docs/*.md と `a_b` は <限定> できない ``", summary
        )

    def test_changes_reason_with_edge_backticks_and_newline_stays_in_one_span(self) -> None:
        outputs = make_outputs(reason="`start` and ``double``\nend`")
        summary = ci_result.render_summary(evaluate(make_needs(outputs)))
        self.assertIn("変更検知の判定理由: ``` `start` and ``double`` end` ```", summary)

    def test_changes_reason_is_omitted_when_empty(self) -> None:
        summary = ci_result.render_summary(evaluate(make_needs(make_outputs(reason=""))))
        self.assertNotIn("変更検知の判定理由", summary)

    def test_invalid_input_summary(self) -> None:
        summary = ci_result.render_summary(ci_result.evaluate("{"))
        self.assertIn("CI の結果: 失敗", summary)
        self.assertIn("入力が不正", summary)


class MainTest(unittest.TestCase):
    def test_exit_code_and_step_summary_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            summary_path = Path(tmp_dir) / "summary.md"
            passing = {
                "NEEDS_JSON": json.dumps(make_needs()),
                "GITHUB_STEP_SUMMARY": str(summary_path),
            }
            self.assertEqual(ci_result.main(passing), 0)
            self.assertIn("CI の結果: 成功", summary_path.read_text(encoding="utf-8"))

            failing = {**passing, "NEEDS_JSON": json.dumps(make_needs(changes_result="failure"))}
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ci_result.main(failing), 1)
            self.assertIn("CI の結果: 失敗", summary_path.read_text(encoding="utf-8"))

    def test_problems_are_reported_as_error_annotations_on_stderr(self) -> None:
        needs = make_needs(make_outputs(web="true"), {"python": "failure"})
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp_dir:
            env = {
                "NEEDS_JSON": json.dumps(needs),
                "GITHUB_STEP_SUMMARY": str(Path(tmp_dir) / "summary.md"),
            }
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(ci_result.main(env), 1)
        self.assertEqual(
            stderr.getvalue().splitlines(),
            ["::error::python ジョブが failure", "::error::web ジョブは必要だが skipped"],
        )

    def test_summary_goes_to_stdout_without_step_summary_path(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(ci_result.main({"NEEDS_JSON": json.dumps(make_needs())}), 0)
        self.assertIn("CI の結果: 成功", stdout.getvalue())

    def test_missing_needs_json_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            env = {"GITHUB_STEP_SUMMARY": str(Path(tmp_dir) / "summary.md")}
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ci_result.main(env), 1)


if __name__ == "__main__":
    unittest.main()
