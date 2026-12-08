"""ci.yml と CI スクリプトの間で、手で揃えている値が食い違っていないことを確かめる。

標準ライブラリに YAML パーサがないので、ci.yml を行単位・正規表現で読む。
ci.yml の書き方(ジョブは 2 スペース、キーは 4 スペースのインデント)に依存するので、
書き方を変えて読めなくなったときは、失敗メッセージに従ってこのテストの読み方を直す。
"""

import re
import unittest
from pathlib import Path

import ci_changes
import ci_e2e_report
import ci_result

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_PATH = REPOSITORY_ROOT / ".github" / "workflows" / "ci.yml"
WORKFLOW_LINES = WORKFLOW_PATH.read_text(encoding="utf-8").splitlines()

_JOB_HEADER = re.compile(r"^  ([A-Za-z_][A-Za-z0-9_-]*):\s*(#.*)?$")
_TRIGGER_HEADER = re.compile(r"^  ([a-z_]+):")
_STEP_OUTPUT_REFERENCE = re.compile(r"steps\.([A-Za-z0-9_-]+)\.outputs\.([A-Za-z0-9_-]+)")
_SHA_PINNED_ACTION = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def _strip_comment(line: str) -> str:
    return line.split("#", 1)[0].rstrip()


def code_lines(lines: list[str]) -> list[str]:
    """コメントを除いた、空でない行。"""
    return [code for code in map(_strip_comment, lines) if code.strip()]


def read_jobs(lines: list[str]) -> dict[str, list[str]]:
    """`jobs:` 配下のジョブ名から、そのジョブの行(コメントを含む)への対応を返す。"""
    jobs: dict[str, list[str]] = {}
    current: list[str] | None = None
    in_jobs = False
    for line in lines:
        if line.startswith("jobs:"):
            in_jobs = True
            continue
        if not in_jobs:
            continue
        header = _JOB_HEADER.match(line)
        if header:
            current = jobs.setdefault(header[1], [])
        elif current is not None:
            current.append(line)
    return jobs


JOBS = read_jobs(WORKFLOW_LINES)


def single_match(job_name: str, pattern: str, explanation: str) -> re.Match[str]:
    """ジョブの中から、パターンに当たる行をちょうど 1 つ探す。"""
    matches = [
        match
        for line in code_lines(JOBS[job_name])
        if (match := re.search(pattern, line)) is not None
    ]
    if len(matches) != 1:
        raise AssertionError(
            f"ci.yml の {job_name} ジョブに、{explanation}がちょうど 1 つあること"
            f"(パターン {pattern!r} に当たる行: {len(matches)} 件)"
        )
    return matches[0]


def parse_flow_list(text: str) -> list[str]:
    return [item.strip().strip("\"'") for item in text.split(",") if item.strip()]


def read_top_level_block(key: str) -> list[str]:
    """トップレベルのキー(`on:` など)の配下の行を返す。"""
    block: list[str] = []
    for line in WORKFLOW_LINES[WORKFLOW_LINES.index(f"{key}:") + 1 :]:
        if line and not line.startswith(" "):
            break
        block.append(line)
    return block


def read_triggers() -> dict[str, list[str]]:
    """`on:` 配下のトリガー名から、そのトリガーの設定行(コメントを除く)への対応を返す。"""
    triggers: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in code_lines(read_top_level_block("on")):
        header = _TRIGGER_HEADER.match(line)
        if header:
            current = triggers.setdefault(header[1], [])
        elif current is not None:
            current.append(line)
    return triggers


def read_steps(job_name: str) -> list[list[str]]:
    """ジョブの steps を、ステップごとの行(コメントを除く)に分けて返す。"""
    lines = code_lines(JOBS[job_name])
    steps: list[list[str]] = []
    for line in lines[lines.index("    steps:") + 1 :]:
        if line.startswith("      - "):
            steps.append([])
        steps[-1].append(line)
    return steps


def find_step(job_name: str, pattern: str) -> list[str]:
    """パターンに当たる行を含むステップを、ちょうど 1 つ返す。"""
    steps = [
        step for step in read_steps(job_name) if any(re.search(pattern, line) for line in step)
    ]
    if len(steps) != 1:
        raise AssertionError(
            f"ci.yml の {job_name} ジョブに、パターン {pattern!r} を含むステップが"
            f"ちょうど 1 つあること(該当: {len(steps)} 件)"
        )
    return steps[0]


def step_value(step: list[str], key: str) -> str:
    """ステップの `key: value` の value を返す(前後の引用符は外す)。"""
    values = [
        match[1].strip("\"'")
        for line in step
        if (match := re.match(rf"^\s+(?:- )?{re.escape(key)}:\s*(.+?)\s*$", line)) is not None
    ]
    if len(values) != 1:
        raise AssertionError(f"ステップに {key}: がちょうど 1 つあること(該当: {len(values)} 件)")
    return values[0]


def step_block(step: list[str], key: str) -> list[str]:
    """ステップの `key: |`(ブロック形式)の中身を、前後の空白を除いた行で返す。"""
    starts = [
        (index, len(match[1]))
        for index, line in enumerate(step)
        if (match := re.match(rf"^(\s+)(?:- )?{re.escape(key)}:\s*\|$", line)) is not None
    ]
    if len(starts) != 1:
        raise AssertionError(f"ステップに {key}: | がちょうど 1 つあること(該当: {len(starts)} 件)")
    start_index, key_indent = starts[0]
    block: list[str] = []
    for line in step[start_index + 1 :]:
        if len(line) - len(line.lstrip()) <= key_indent:
            break
        block.append(line.strip())
    return block


def read_job_outputs(job_name: str) -> dict[str, str]:
    """ジョブの `outputs:` のキーと値を返す。"""
    lines = JOBS[job_name]
    outputs: dict[str, str] = {}
    for line in lines[lines.index("    outputs:") + 1 :]:
        match = re.match(r"^      ([a-z0-9_]+):\s*(.+)$", line)
        if match is None:
            break
        outputs[match[1]] = match[2]
    return outputs


class JobsTest(unittest.TestCase):
    def test_jobs_are_read(self) -> None:
        self.assertIn("ci-result", JOBS, "ci.yml から jobs を読み取れなかった")

    def test_job_header_with_trailing_comment_is_read(self) -> None:
        # コメント付きの見出しを読み落とすと、そのジョブが ci-result の needs の検証から漏れる。
        lines = [
            "name: CI",
            "jobs:",
            "  plain:",
            "    name: plain",
            "  extra: # note",
            "    name: extra",
            "  # ジョブではないコメント行",
            "  last:   ",
            "    name: last",
        ]
        self.assertEqual(
            read_jobs(lines),
            {
                "plain": ["    name: plain"],
                "extra": ["    name: extra", "  # ジョブではないコメント行"],
                "last": ["    name: last"],
            },
        )

    def test_nested_keys_are_not_job_headers(self) -> None:
        lines = ["jobs:", "  a:", "    outputs:", "      b:", "    steps:"]
        self.assertEqual(list(read_jobs(lines)), ["a"])

    def test_ci_result_needs_match_expected_jobs(self) -> None:
        match = single_match(
            "ci-result", r"^    needs:\s*\[(.*)\]$", "`needs: [a, b, ...]` の 1 行(フロー形式)"
        )
        self.assertCountEqual(
            parse_flow_list(match[1]),
            ci_result.EXPECTED_JOBS,
            "ci-result の needs と ci_result.EXPECTED_JOBS が一致していない",
        )

    def test_expected_jobs_are_all_the_jobs_except_ci_result(self) -> None:
        # ci-result の needs に入れ忘れたジョブは、失敗しても品質ゲートが気づかない。
        self.assertCountEqual(
            set(JOBS) - {"ci-result"},
            ci_result.EXPECTED_JOBS,
            "ci.yml のジョブ(ci-result を除く)と ci_result.EXPECTED_JOBS が一致していない",
        )


class E2eShardsTest(unittest.TestCase):
    def test_shard_count_is_consistent(self) -> None:
        matrix = single_match("e2e", r"^        shard:\s*\[(.*)\]$", "`shard: [1, 2, ...]` の 1 行")
        shards = parse_flow_list(matrix[1])
        expected_shards = single_match(
            "e2e-report",
            r'^          E2E_EXPECTED_SHARDS:\s*["\']?(\d+)["\']?$',
            "E2E_EXPECTED_SHARDS",
        )
        self.assertEqual(
            shards,
            [str(number) for number in range(1, len(shards) + 1)],
            "e2e の matrix.shard は 1 から連番にする(--shard=<i>/<N> の i になる)",
        )
        self.assertEqual(
            int(expected_shards[1]),
            len(shards),
            "e2e-report の E2E_EXPECTED_SHARDS と e2e の matrix.shard の要素数が一致していない",
        )

        shard_option = single_match("e2e", r"--shard=.*$", "`--shard=` を渡す行")[0]
        # 分子が固定値だと、全シャードが同じ範囲を実行し、残りのテストが実行されない。
        self.assertTrue(
            shard_option.startswith("--shard=${{ matrix.shard }}/"),
            f"--shard の分子が matrix.shard ではない: {shard_option}",
        )
        denominator = shard_option.rpartition("/")[2]
        # job-total は matrix の要素数なので、上の確認と合わせて一致が保証される。
        self.assertIn(
            denominator,
            ("${{ strategy.job-total }}", str(len(shards))),
            f"--shard の分母がシャード数({len(shards)})と一致しない: {shard_option}",
        )


class ChangesOutputsTest(unittest.TestCase):
    def test_outputs_match_ci_changes_keys(self) -> None:
        outputs = read_job_outputs("changes")
        detect_step = find_step("changes", r"ci_changes\.py")
        step_id = step_value(detect_step, "id")

        script_outputs = ci_changes.format_outputs(ci_changes.Decision(ci_changes.RUN_NOTHING, ""))
        self.assertEqual(
            set(outputs),
            set(script_outputs),
            "changes ジョブの outputs と ci_changes.py の出力キーが一致していない",
        )
        for key, value in outputs.items():
            self.assertEqual(
                value, f"${{{{ steps.{step_id}.outputs.{key} }}}}", f"outputs.{key} の参照先が違う"
            )

    def test_changes_job_checks_out_full_history_and_runs_the_script(self) -> None:
        # 比較基準のコミットを取得できないと、判定が全件実行に倒れ続ける。
        checkout_step = find_step("changes", r"uses:\s*actions/checkout@")
        self.assertEqual(step_value(checkout_step, "fetch-depth"), "0")
        run_step = find_step("changes", r"ci_changes\.py")
        self.assertEqual(step_value(run_step, "run"), "python3 .github/scripts/ci_changes.py")


class StepOutputContractTest(unittest.TestCase):
    """ステップの出力の参照が、スクリプトの出力キーと食い違っていない(綴り違いの検出)。"""

    @staticmethod
    def _e2e_report_output_keys() -> set[str]:
        report = ci_e2e_report.Report(
            expected_shards=4,
            blob_count=4,
            stats=ci_e2e_report.Stats(expected=1, skipped=0, unexpected=0, flaky=0),
        )
        return {
            line.partition("=")[0] for line in ci_e2e_report.render_outputs(report).splitlines()
        }

    def test_references_use_keys_the_scripts_write(self) -> None:
        script_keys_by_step_id = {
            "detect": set(
                ci_changes.format_outputs(ci_changes.Decision(ci_changes.RUN_NOTHING, ""))
            ),
            "summary": self._e2e_report_output_keys(),
        }
        references = [
            (match[1], match[2])
            for line in code_lines(WORKFLOW_LINES)
            for match in _STEP_OUTPUT_REFERENCE.finditer(line)
        ]
        for step_id, key in references:
            script_keys = script_keys_by_step_id.get(step_id)
            if script_keys is None:
                continue  # アクション自身の出力(cache-hit など)は、ここでは確かめない
            with self.subTest(reference=f"steps.{step_id}.outputs.{key}"):
                self.assertIn(key, script_keys)
        # スクリプトのステップを参照していない(= 検証が素通りしている)状態にしない。
        self.assertIn("detect", {step_id for step_id, _ in references})
        self.assertIn("summary", {step_id for step_id, _ in references})

    def test_summary_step_is_the_one_running_the_report_script(self) -> None:
        step = find_step("e2e-report", r"ci_e2e_report\.py")
        self.assertEqual(step_value(step, "id"), "summary")
        self.assertEqual(step_value(step, "run"), "python3 .github/scripts/ci_e2e_report.py")

    def test_flaky_output_name_matches_what_ci_result_reads(self) -> None:
        outputs = read_job_outputs("e2e-report")
        self.assertIn(ci_result.FLAKY_OUTPUT_NAME, outputs)
        self.assertEqual(
            outputs[ci_result.FLAKY_OUTPUT_NAME],
            f"${{{{ steps.summary.outputs.{ci_result.FLAKY_OUTPUT_NAME} }}}}",
        )
        self.assertIn(ci_result.FLAKY_OUTPUT_NAME, self._e2e_report_output_keys())


class E2eReportPathsTest(unittest.TestCase):
    """e2e-report ジョブの各ステップが、同じ場所を指している。"""

    def test_script_reads_where_blobs_are_downloaded_and_merged(self) -> None:
        summary_step = find_step("e2e-report", r"ci_e2e_report\.py")
        download_step = find_step("e2e-report", r"uses:\s*actions/download-artifact@")
        merge_step = find_step("e2e-report", r"playwright merge-reports")

        working_directory = step_value(merge_step, "working-directory")
        merge_command = step_value(merge_step, "run")
        blob_dir_for_merge = merge_command.rpartition(" ")[2]
        self.assertEqual(
            step_value(summary_step, "E2E_BLOB_DIR"), step_value(download_step, "path")
        )
        self.assertEqual(
            step_value(summary_step, "E2E_BLOB_DIR"), f"{working_directory}/{blob_dir_for_merge}"
        )
        self.assertEqual(
            step_value(summary_step, "E2E_REPORT_JSON"),
            f"{working_directory}/{step_value(merge_step, 'PLAYWRIGHT_JSON_OUTPUT_FILE')}",
        )
        self.assertIn("--reporter=html,json", merge_command)

    def test_uploaded_html_report_is_where_merge_writes_it(self) -> None:
        merge_step = find_step("e2e-report", r"playwright merge-reports")
        upload_step = find_step("e2e-report", r"uses:\s*actions/upload-artifact@")
        self.assertEqual(
            step_value(upload_step, "path"),
            f"{step_value(merge_step, 'working-directory')}/"
            f"{step_value(merge_step, 'PLAYWRIGHT_HTML_OUTPUT_DIR')}",
        )


class AdminRealBackendJobTest(unittest.TestCase):
    """実バックエンドのスモーク(admin-real-backend ジョブ)の配線。"""

    JOB = "admin-real-backend"

    def test_runs_only_when_changes_selects_it(self) -> None:
        single_match(self.JOB, r"^    needs:\s*changes$", "`needs: changes`")
        condition = single_match(self.JOB, r"^    if:\s*(.+)$", "`if:`")[1]
        self.assertEqual(condition, "${{ needs.changes.outputs.admin_real_backend == 'true' }}")

    def _run_lines(self) -> list[str]:
        return step_block(find_step(self.JOB, r"run-admin-real-backend-test\.sh"), "run")

    def test_runs_the_script_and_keeps_its_exit_code(self) -> None:
        run_lines = self._run_lines()
        # pipefail がないと、tee の終了コード(0)でテストの失敗が隠れる。
        self.assertEqual(run_lines[0], "set -o pipefail")
        self.assertRegex(
            run_lines[1], r"^scripts/run-admin-real-backend-test\.sh 2>&1 \| tee \S+\.log$"
        )

    def test_uploads_logs_and_reports_even_when_the_job_succeeds(self) -> None:
        # リトライで成功(flaky)したときも、初回の失敗の trace を調べられるようにする。
        upload_step = find_step(self.JOB, r"uses:\s*actions/upload-artifact@")
        self.assertEqual(step_value(upload_step, "if"), "${{ always() }}")
        # ステップ自身の `name:` と区別するため、`with:` の下(10 スペース)の行で確かめる。
        self.assertIn("          name: admin-real-backend-logs", upload_step)
        self.assertEqual(step_value(upload_step, "retention-days"), "14")
        self.assertEqual(step_value(upload_step, "overwrite"), "true")

        log_file = self._run_lines()[1].rpartition(" ")[2]
        self.assertCountEqual(
            step_block(upload_step, "path"),
            [
                log_file,
                "apps/web/test-results/real-backend/",
                "apps/web/playwright-report/real-backend/",
                "tests/integration/admin-real-backend/results/",
            ],
        )

    def test_uploaded_reports_are_where_playwright_writes_them(self) -> None:
        # Playwright の設定の出力先を変えたのに CI のアップロードを直し忘れると、成果物が空になっても気づけない。
        config_path = REPOSITORY_ROOT / "apps/web/tests/real-backend/playwright.config.ts"
        config_text = config_path.read_text(encoding="utf-8")
        uploaded_paths = step_block(
            find_step(self.JOB, r"uses:\s*actions/upload-artifact@"), "path"
        )
        for key in ("outputDir", "outputFolder"):
            with self.subTest(key=key):
                matches = re.findall(rf"\b{key}:\s*'([^']+)'", config_text)
                self.assertEqual(
                    len(matches), 1, f"playwright.config.ts に {key} がちょうど 1 つあること"
                )
                # 設定の相対パスは、設定ファイルのあるディレクトリが基準(Playwright の仕様)。
                output_path = (config_path.parent / matches[0]).resolve()
                self.assertIn(f"{output_path.relative_to(REPOSITORY_ROOT)}/", uploaded_paths)


class SafetyTest(unittest.TestCase):
    def test_matrix_jobs_do_not_fail_fast(self) -> None:
        matrix_jobs = [
            name for name, lines in JOBS.items() if any(line == "      matrix:" for line in lines)
        ]
        # matrix を持つジョブが 0 件だと、下の検証が素通りする。
        self.assertCountEqual(matrix_jobs, ["python", "e2e", "it"])
        for name in matrix_jobs:
            with self.subTest(job=name):
                self.assertIn(
                    "      fail-fast: false",
                    code_lines(JOBS[name]),
                    f"{name} ジョブの matrix に fail-fast: false がない",
                )

    def test_top_level_permissions_are_read_only(self) -> None:
        self.assertEqual(
            code_lines(read_top_level_block("permissions")),
            ["  contents: read"],
            "トップレベルの permissions は `contents: read` だけにする",
        )

    def test_no_job_overrides_permissions(self) -> None:
        # ジョブ単位の permissions で権限を広げられないようにする(最小権限)。
        for name, lines in JOBS.items():
            with self.subTest(job=name):
                overrides = [
                    line for line in code_lines(lines) if line.startswith("    permissions:")
                ]
                self.assertEqual(overrides, [], f"{name} ジョブで permissions を上書きしている")

    def test_pull_request_target_is_not_used(self) -> None:
        offending = [line for line in code_lines(WORKFLOW_LINES) if "pull_request_target" in line]
        self.assertEqual(offending, [], "pull_request_target を使ってはいけない")

    def test_every_action_is_pinned_to_a_commit_sha(self) -> None:
        references = [
            match[1]
            for line in code_lines(WORKFLOW_LINES)
            if (match := re.search(r"\buses:\s*(\S+)", line)) is not None
        ]
        self.assertGreater(len(references), 0, "uses: を 1 つも読み取れなかった")
        for reference in references:
            with self.subTest(reference=reference):
                self.assertRegex(
                    reference,
                    _SHA_PINNED_ACTION,
                    f"{reference} が 40 桁のコミット SHA で固定されていない",
                )


class QualityGateTest(unittest.TestCase):
    """ci-result を必須チェックにする設定(Ruleset)が、実際に機能する配線を守る。"""

    def test_job_name_is_fixed_to_ci_result(self) -> None:
        # Ruleset の必須チェック名と一致させる。変えると、ゲートが報告されずマージできなくなる。
        single_match("ci-result", r"^    name:\s*ci-result$", "`name: ci-result`")

    def test_runs_even_when_needed_jobs_fail_or_are_skipped(self) -> None:
        # `!cancelled()` だと、キャンセル時にゲートが skipped になり、必須チェックを満たしてしまう。
        single_match(
            "ci-result",
            r"^    if:\s*(\$\{\{\s*always\(\)\s*\}\}|always\(\))$",
            "`if: ${{ always() }}`",
        )

    def test_passes_needs_to_the_script_and_runs_it(self) -> None:
        step = find_step("ci-result", r"ci_result\.py")
        self.assertEqual(step_value(step, "NEEDS_JSON"), "${{ toJSON(needs) }}")
        self.assertEqual(step_value(step, "run"), "python3 .github/scripts/ci_result.py")

    def test_no_continue_on_error(self) -> None:
        # 失敗しても成功扱いになり、品質ゲートに伝わらない。
        offending = [line for line in code_lines(WORKFLOW_LINES) if "continue-on-error" in line]
        self.assertEqual(offending, [], "continue-on-error を使ってはいけない")


class TriggerTest(unittest.TestCase):
    def test_all_triggers_exist(self) -> None:
        self.assertEqual(
            set(read_triggers()), {"pull_request", "push", "schedule", "workflow_dispatch"}
        )

    def test_pull_request_has_no_path_or_branch_filter(self) -> None:
        # フィルタで CI が起動しない PR は、必須チェックが報告されずマージできなくなる。
        self.assertEqual(
            self._filters("pull_request", "paths|paths-ignore|branches|branches-ignore"), []
        )

    def test_push_has_no_path_filter(self) -> None:
        self.assertEqual(self._filters("push", "paths|paths-ignore"), [])

    @staticmethod
    def _filters(trigger: str, keys: str) -> list[str]:
        return [line for line in read_triggers()[trigger] if re.match(rf"^    ({keys})\s*:", line)]

    def test_push_is_limited_to_main(self) -> None:
        self.assertEqual(read_triggers()["push"], ["    branches: [main]"])

    def test_single_nightly_schedule(self) -> None:
        crons = [
            match[1]
            for line in code_lines(WORKFLOW_LINES)
            if (match := re.search(r"\bcron:\s*[\"']([^\"']*)[\"']", line)) is not None
        ]
        self.assertEqual(crons, ["15 17 * * *"], "定期実行は 2:15 JST の 1 件だけにする")
        self.assertEqual(len(read_triggers()["schedule"]), 1)


if __name__ == "__main__":
    unittest.main()
