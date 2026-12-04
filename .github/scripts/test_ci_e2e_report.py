import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

import ci_e2e_report


def write_report_json(path: Path, **stats: object) -> None:
    values = {"expected": 10, "skipped": 0, "unexpected": 0, "flaky": 0, **stats}
    path.write_text(json.dumps({"stats": values}), encoding="utf-8")


class ReportTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.blob_dir = self.root / "all-blob-reports"
        self.report_json = self.root / "results.json"

    def make_blobs(self, count: int) -> None:
        self.blob_dir.mkdir(exist_ok=True)
        for index in range(1, count + 1):
            (self.blob_dir / f"report-{index}.zip").write_bytes(b"")

    def build(self, expected_shards: int = 4) -> ci_e2e_report.Report:
        return ci_e2e_report.build_report(self.blob_dir, self.report_json, expected_shards)


class BuildReportTest(ReportTestCase):
    def test_all_blobs_and_no_problem_passes_without_html(self) -> None:
        self.make_blobs(4)
        write_report_json(self.report_json, expected=729)
        report = self.build()
        self.assertTrue(report.passed)
        self.assertFalse(report.needs_html_report)
        self.assertEqual(report.blob_count, 4)

    def test_missing_shard_fails_but_keeps_merged_stats(self) -> None:
        self.make_blobs(3)
        write_report_json(self.report_json)
        report = self.build()
        self.assertFalse(report.passed)
        self.assertTrue(report.needs_html_report)
        self.assertIsNotNone(report.stats)
        self.assertIn("3 個しかない", report.problems[0])

    def test_no_blob_directory_counts_zero(self) -> None:
        report = self.build()
        self.assertEqual(report.blob_count, 0)
        self.assertFalse(report.passed)

    def test_non_zip_files_are_not_counted(self) -> None:
        self.make_blobs(4)
        (self.blob_dir / "note.txt").write_text("x", encoding="utf-8")
        self.assertEqual(self.build().blob_count, 4)

    def test_flaky_passes_but_requests_html(self) -> None:
        self.make_blobs(4)
        write_report_json(self.report_json, flaky=2)
        report = self.build()
        self.assertTrue(report.passed)
        self.assertTrue(report.needs_html_report)
        self.assertEqual(report.stats.flaky, 2)

    def test_unexpected_does_not_fail_report_but_requests_html(self) -> None:
        # 失敗は e2e ジョブの結果が ci-result に伝わる。ここは集計の信頼性だけを見る。
        self.make_blobs(4)
        write_report_json(self.report_json, unexpected=1)
        report = self.build()
        self.assertTrue(report.passed)
        self.assertTrue(report.needs_html_report)

    def test_zero_executed_tests_fails_even_if_all_blobs_exist(self) -> None:
        self.make_blobs(4)
        # skipped は実行されていないので、数えない。
        write_report_json(self.report_json, expected=0, skipped=5)
        report = self.build()
        self.assertFalse(report.passed)
        self.assertTrue(report.needs_html_report)
        self.assertIn("0 件", report.problems[0])

    def test_any_executed_test_is_enough(self) -> None:
        self.make_blobs(4)
        for stats in ({"expected": 1}, {"unexpected": 1}, {"flaky": 1}):
            with self.subTest(stats=stats):
                write_report_json(self.report_json, **{"expected": 0, **stats})
                self.assertTrue(self.build().passed)

    def test_missing_json_fails_and_requests_html(self) -> None:
        self.make_blobs(4)
        report = self.build()
        self.assertFalse(report.passed)
        self.assertTrue(report.needs_html_report)
        self.assertIsNone(report.stats)

    def test_invalid_json_shapes_fail(self) -> None:
        self.make_blobs(4)
        invalid_contents = [
            "not json",
            "[]",
            "{}",
            '{"stats": {"expected": 1}}',
            '{"stats": {"expected": 1, "skipped": 0, "unexpected": "0", "flaky": 0}}',
            '{"stats": {"expected": 1, "skipped": 0, "unexpected": 0, "flaky": true}}',
            '{"stats": {"expected": 1, "skipped": 0, "unexpected": -1, "flaky": 0}}',
        ]
        for content in invalid_contents:
            with self.subTest(content=content):
                self.report_json.write_text(content, encoding="utf-8")
                report = self.build()
                self.assertFalse(report.passed)
                self.assertIsNone(report.stats)


class RenderTest(ReportTestCase):
    def test_outputs_include_counts_when_stats_are_available(self) -> None:
        self.make_blobs(4)
        write_report_json(self.report_json, flaky=1, unexpected=2)
        outputs = ci_e2e_report.render_outputs(self.build())
        self.assertEqual(
            outputs.splitlines(),
            ["blob_count=4", "upload_html=true", "flaky_count=1", "unexpected_count=2"],
        )

    def test_outputs_omit_counts_when_stats_are_unavailable(self) -> None:
        self.make_blobs(4)
        outputs = ci_e2e_report.render_outputs(self.build())
        self.assertNotIn("flaky_count", outputs)
        self.assertIn("upload_html=true", outputs)

    def test_summary_shows_totals_and_problems(self) -> None:
        self.make_blobs(3)
        write_report_json(self.report_json, expected=100, skipped=1, flaky=2)
        summary = ci_e2e_report.render_summary(self.build())
        self.assertIn("失敗", summary)
        self.assertIn("blob: 3 / 4", summary)
        self.assertIn("flaky(リトライで成功): 2", summary)
        self.assertIn("合計: 103", summary)


class MainTest(ReportTestCase):
    def run_main(self, **overrides: str) -> tuple[int, str, str, str]:
        output_path = self.root / "github_output"
        env = {
            "E2E_BLOB_DIR": str(self.blob_dir),
            "E2E_REPORT_JSON": str(self.report_json),
            "E2E_EXPECTED_SHARDS": "4",
            "GITHUB_OUTPUT": str(output_path),
            "GITHUB_STEP_SUMMARY": str(self.root / "summary.md"),
            **overrides,
        }
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            status = ci_e2e_report.main(env)
        output = output_path.read_text(encoding="utf-8") if output_path.exists() else ""
        summary_path = self.root / "summary.md"
        summary = summary_path.read_text(encoding="utf-8") if summary_path.exists() else ""
        return status, output, summary, stderr.getvalue()

    def test_success_writes_outputs_and_summary(self) -> None:
        self.make_blobs(4)
        write_report_json(self.report_json)
        status, output, summary, stderr = self.run_main()
        self.assertEqual(status, 0)
        self.assertIn("flaky_count=0", output)
        self.assertIn("E2E のレポート: 成功", summary)
        self.assertEqual(stderr, "")
        self.assertNotIn("### 問題", summary)

    def test_missing_shard_returns_failure_but_still_writes_outputs(self) -> None:
        self.make_blobs(2)
        write_report_json(self.report_json, flaky=1)
        status, output, summary, stderr = self.run_main()
        self.assertEqual(status, 1)
        self.assertIn("flaky_count=1", output)
        self.assertIn("upload_html=true", output)
        # 欠損は、ログの注釈(::error::)と Step Summary の問題節の両方に出す。
        self.assertTrue(stderr.startswith("::error::"), stderr)
        self.assertIn("2 個しかない", stderr)
        self.assertIn("### 問題", summary)
        self.assertIn("- blob が 2 個しかない", summary)
        self.assertIn("E2E のレポート: 失敗", summary)

    def test_zero_executed_tests_is_reported_as_error(self) -> None:
        self.make_blobs(4)
        write_report_json(self.report_json, expected=0)
        status, _, summary, stderr = self.run_main()
        self.assertEqual(status, 1)
        self.assertTrue(stderr.startswith("::error::"), stderr)
        self.assertIn("0 件", stderr)
        self.assertIn("### 問題", summary)
        self.assertIn("- 実行されたテストが 0 件", summary)

    def test_every_problem_gets_its_own_error_annotation(self) -> None:
        # blob の欠損と JSON の欠損が重なっても、問題ごとに 1 行ずつ出す。
        self.make_blobs(2)
        _, _, summary, stderr = self.run_main()
        error_lines = stderr.splitlines()
        self.assertEqual(len(error_lines), 2, stderr)
        self.assertTrue(all(line.startswith("::error::") for line in error_lines), stderr)
        self.assertIn("個しかない", error_lines[0])
        self.assertIn("結合結果を読めない", error_lines[1])
        self.assertIn("### 問題", summary)

    def test_without_github_output_still_writes_summary(self) -> None:
        self.make_blobs(4)
        write_report_json(self.report_json)
        env = {
            "E2E_BLOB_DIR": str(self.blob_dir),
            "E2E_REPORT_JSON": str(self.report_json),
            "E2E_EXPECTED_SHARDS": "4",
            "GITHUB_STEP_SUMMARY": str(self.root / "summary.md"),
        }
        self.assertEqual(ci_e2e_report.main(env), 0)
        self.assertFalse((self.root / "github_output").exists())
        self.assertIn("E2E のレポート: 成功", (self.root / "summary.md").read_text("utf-8"))

    def test_without_step_summary_prints_to_stdout(self) -> None:
        self.make_blobs(4)
        write_report_json(self.report_json)
        env = {
            "E2E_BLOB_DIR": str(self.blob_dir),
            "E2E_REPORT_JSON": str(self.report_json),
            "E2E_EXPECTED_SHARDS": "4",
        }
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(ci_e2e_report.main(env), 0)
        self.assertIn("E2E のレポート: 成功", stdout.getvalue())

    def test_default_paths_are_relative_to_the_working_directory(self) -> None:
        # ワークフローは env でパスを渡すが、env を省いたときの既定値も確かめる。
        self.blob_dir = self.root / "all-blob-reports"
        self.report_json = self.root / "merged-report" / "results.json"
        self.make_blobs(4)
        self.report_json.parent.mkdir()
        write_report_json(self.report_json)
        previous_cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, previous_cwd)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(ci_e2e_report.main({"E2E_EXPECTED_SHARDS": "4"}), 0)
        self.assertIn("blob: 4 / 4", stdout.getvalue())

    def test_invalid_expected_shards_fails(self) -> None:
        for value in ("", "0", "abc", "-1"):
            with self.subTest(value=value):
                status, output, summary, stderr = self.run_main(E2E_EXPECTED_SHARDS=value)
                self.assertEqual(status, 1)
                self.assertTrue(stderr.startswith("::error::E2E_EXPECTED_SHARDS"), stderr)
                # シャード数が分からないと集計できないので、何も書かない。
                self.assertEqual(output, "")
                self.assertEqual(summary, "")


if __name__ == "__main__":
    unittest.main()
