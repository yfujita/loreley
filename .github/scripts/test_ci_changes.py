import contextlib
import io
import itertools
import json
import os
import subprocess
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest import mock

import ci_changes
from ci_changes import (
    COMPONENTS,
    RUN_ALL,
    RUN_NOTHING,
    ChangeDetectionError,
    Decision,
    Selection,
)

BASE_SHA = "a" * 40
HEAD_SHA = "b" * 40
ZERO_SHA = "0" * 40


def select(*paths: str) -> Selection:
    return ci_changes.decide_from_paths(paths).selection


def expected(
    python: Sequence[str] = (),
    web: bool = False,
    openapi: bool = False,
    e2e: bool = False,
    it: Sequence[str] = (),
    admin_real_backend: bool = False,
    ci_scripts: bool = False,
) -> Selection:
    return Selection(
        python_components=frozenset(python),
        web=web,
        openapi=openapi,
        e2e=e2e,
        it_components=frozenset(it),
        admin_real_backend=admin_real_backend,
        ci_scripts=ci_scripts,
    )


# apps/web/.* の選択(apps/web/tests/real-backend/ と .md を除く)。
WEB_SOURCE_SELECTION = expected(
    web=True, openapi=True, e2e=True, it=["api", "chat"], admin_real_backend=True
)


class ClassifyPathTest(unittest.TestCase):
    """依存関係の表の各行(優先 1 → 5)。"""

    def test_github_runs_everything(self) -> None:
        self.assertEqual(select(".github/workflows/ci.yml"), RUN_ALL)
        self.assertEqual(select(".github/scripts/ci_changes.py"), RUN_ALL)
        self.assertTrue(select(".github/workflows/ci.yml").ci_scripts)
        self.assertTrue(select(".github/workflows/ci.yml").admin_real_backend)

    def test_web_markdown_runs_only_web_checks(self) -> None:
        self.assertEqual(select("apps/web/README.md"), expected(web=True))
        self.assertEqual(select("apps/web/docs/guide/intro.md"), expected(web=True))
        # .md の規則がスモークの規則より先に当たる(文書だけの変更でスタックを起動しない)。
        self.assertEqual(select("apps/web/tests/real-backend/README.md"), expected(web=True))

    def test_indexer(self) -> None:
        self.assertEqual(
            select("apps/indexer/src/loreley_indexer/main.py"),
            expected(python=["indexer"], it=COMPONENTS, admin_real_backend=True),
        )

    def test_crawler(self) -> None:
        self.assertEqual(
            select("apps/crawler/src/x.py"),
            expected(python=["crawler"], it=["crawler", "api"], admin_real_backend=True),
        )

    def test_api(self) -> None:
        self.assertEqual(
            select("apps/api/src/x.py"),
            expected(python=["api"], openapi=True, it=["api", "mcp", "chat"], admin_real_backend=True),
        )

    def test_mcp(self) -> None:
        for path in ["apps/mcp/src/x.py", "apps/mcp/README.md", "apps/mcp/Dockerfile"]:
            with self.subTest(path=path):
                self.assertEqual(
                    select(path),
                    expected(python=["mcp"], it=["mcp", "chat"], admin_real_backend=True),
                )

    def test_chat(self) -> None:
        for path in ["apps/chat/src/x.py", "apps/chat/README.md", "apps/chat/Dockerfile"]:
            with self.subTest(path=path):
                self.assertEqual(
                    select(path),
                    expected(python=["chat"], it=["chat"], admin_real_backend=True),
                )

    def test_llm_stub_runs_the_tests_that_use_it(self) -> None:
        self.assertEqual(
            select("tests/integration/llm-stub/server.py"),
            expected(it=["chat"], admin_real_backend=True),
        )

    def test_web_source(self) -> None:
        self.assertEqual(select("apps/web/src/x.ts"), WEB_SOURCE_SELECTION)

    def test_real_backend_smoke_runs_only_web_checks_and_smoke(self) -> None:
        # モック E2E・OpenAPI・api の IT には影響しないので実行しない。
        for path in [
            "apps/web/tests/real-backend/admin/x.spec.ts",
            "apps/web/tests/real-backend/playwright.config.ts",
            "apps/web/tests/real-backend/support/adminApi.ts",
        ]:
            with self.subTest(path=path):
                self.assertEqual(select(path), expected(web=True, admin_real_backend=True))

    def test_other_web_tests_use_the_web_rule(self) -> None:
        for path in [
            "apps/web/tests/e2e/admin/x.spec.ts",
            # 前方が似ているだけのディレクトリを、スモークの規則に含めない。
            "apps/web/tests/real-backendx/x.spec.ts",
            "apps/web/tests/real-backend",
        ]:
            with self.subTest(path=path):
                self.assertEqual(select(path), WEB_SOURCE_SELECTION)

    def test_component_readme_is_not_excluded_by_extension(self) -> None:
        self.assertEqual(
            select("apps/api/README.md"),
            expected(python=["api"], openapi=True, it=["api", "mcp", "chat"], admin_real_backend=True),
        )
        self.assertEqual(
            select("apps/crawler/README.md"),
            expected(python=["crawler"], it=["crawler", "api"], admin_real_backend=True),
        )

    def test_integration_tests_run_only_that_it(self) -> None:
        for component in COMPONENTS:
            with self.subTest(component=component):
                self.assertEqual(
                    select(f"tests/integration/{component}/test_x.py"),
                    expected(it=[component]),
                )

    def test_integration_sample_markdown_runs_that_it(self) -> None:
        self.assertEqual(
            select("tests/integration/crawler/samples/sample.md"), expected(it=["crawler"])
        )
        self.assertEqual(
            select("tests/integration/indexer/samples/sample.md"), expected(it=["indexer"])
        )

    def test_unknown_integration_directory_runs_everything(self) -> None:
        self.assertEqual(select("tests/integration/conftest.py"), RUN_ALL)
        self.assertEqual(select("tests/integration/other/test_x.py"), RUN_ALL)
        self.assertEqual(select("tests/integration/admin-real-backendx/x.yaml"), RUN_ALL)

    def test_smoke_integration_directory_runs_only_smoke(self) -> None:
        for path in [
            "tests/integration/admin-real-backend/compose.test.yaml",
            "tests/integration/admin-real-backend/data/x.md",
        ]:
            with self.subTest(path=path):
                self.assertEqual(select(path), expected(admin_real_backend=True))

    def test_compose_runs_all_it_smoke_and_ci_scripts(self) -> None:
        self.assertEqual(
            select("deploy/compose/compose.yaml"),
            expected(it=COMPONENTS, admin_real_backend=True, ci_scripts=True),
        )

    def test_it_script_runs_that_it(self) -> None:
        for component in COMPONENTS:
            with self.subTest(component=component):
                self.assertEqual(
                    select(f"scripts/run-{component}-integration-test.sh"),
                    expected(it=[component]),
                )

    def test_unknown_it_script_runs_everything(self) -> None:
        self.assertEqual(select("scripts/run-foo-integration-test.sh"), RUN_ALL)

    def test_smoke_script_runs_only_smoke(self) -> None:
        self.assertEqual(
            select("scripts/run-admin-real-backend-test.sh"), expected(admin_real_backend=True)
        )

    def test_scripts_lib_runs_all_it_and_smoke(self) -> None:
        self.assertEqual(
            select("scripts/lib/it-common.sh"), expected(it=COMPONENTS, admin_real_backend=True)
        )

    def test_opensearch_runs_all_it_smoke_and_schema_reading_python(self) -> None:
        self.assertEqual(
            select("infra/opensearch/schema/x.json"),
            expected(python=["crawler", "api"], it=COMPONENTS, admin_real_backend=True),
        )

    def test_paths_without_tests(self) -> None:
        paths = [
            "docs/v0.x/product-design/x.md",
            "docs/mockups/index.html",
            "agent_tasks/20261204_introduce_ci/STATUS.md",
            ".claude/rules/task-workflow.md",
            "README.md",
            "CLAUDE.md",
            "scripts/new-task.sh",
            "scripts/archive_task.sh",
            ".agent-dev-workflow.lock.json",
        ]
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(select(path), RUN_NOTHING)

    def test_root_markdown_only_excludes_top_level(self) -> None:
        self.assertEqual(select("README.md"), RUN_NOTHING)
        # 直下以外の .md は、拡張子だけでは除外しない(表にないパスなので全件)。
        self.assertEqual(select("tests/README.md"), RUN_ALL)
        self.assertEqual(select("infra/README.md"), RUN_ALL)

    def test_unknown_paths_run_everything(self) -> None:
        for path in [
            "Dockerfile",
            "Makefile",
            "apps/newapp/x.py",
            "scripts/other.sh",
            "pyproject.toml",
            "skills-lock.json",
            "other.lock.json",
            "tools/.agent-dev-workflow.lock.json",
        ]:
            with self.subTest(path=path):
                self.assertEqual(select(path), RUN_ALL)

    def test_similar_prefix_is_not_matched(self) -> None:
        self.assertEqual(select("apps/webfoo/x.ts"), RUN_ALL)
        self.assertEqual(select("docsx/a.md"), RUN_ALL)

    def test_pattern_must_match_the_whole_path(self) -> None:
        # 規則の先頭部分だけが当たる(前方一致)パスを、除外・限定の対象にしない。
        for path in [
            "README.mdx",
            "README.md.bak",
            "README.md/x",
            "scripts/new-task.sh.bak",
            "scripts/archive_task.sh.bak",
            ".agent-dev-workflow.lock.json.bak",
            "scripts/run-api-integration-test.sh.orig",
            "scripts/run-admin-real-backend-test.sh.orig",
        ]:
            with self.subTest(path=path):
                self.assertEqual(select(path), RUN_ALL)

    def test_dot_in_a_pattern_is_not_a_wildcard(self) -> None:
        # 規則の `.` をエスケープし忘れると、`.` の位置が別の文字のパスまで当たってしまう。
        for path in [
            "aclaude/x.py",
            "READMExmd",
            "scripts/new-taskxsh",
            "scripts/archive_taskxsh",
            "xagent-dev-workflow.lock.json",
            ".agent-dev-workflowxlock.json",
            ".agent-dev-workflow.lockxjson",
            "scripts/run-api-integration-testxsh",
            "scripts/run-admin-real-backend-testxsh",
        ]:
            with self.subTest(path=path):
                self.assertEqual(select(path), RUN_ALL)
        # apps/web/.*\.md の `.` が任意の文字になると、web の検査だけに絞られてしまう。
        self.assertEqual(select("apps/web/xmd"), WEB_SOURCE_SELECTION)

    def test_exact_it_script_runs_only_that_it(self) -> None:
        self.assertEqual(select("scripts/run-api-integration-test.sh"), expected(it=["api"]))


class DecideFromPathsTest(unittest.TestCase):
    def test_union_of_files(self) -> None:
        self.assertEqual(
            select("apps/crawler/src/x.py", "apps/api/src/y.py"),
            expected(
                python=["crawler", "api"],
                openapi=True,
                it=["crawler", "api", "mcp", "chat"],
                admin_real_backend=True,
            ),
        )

    def test_docs_and_code_together(self) -> None:
        self.assertEqual(
            select("docs/x.md", "apps/crawler/src/x.py"),
            expected(python=["crawler"], it=["crawler", "api"], admin_real_backend=True),
        )

    def test_web_markdown_with_web_source_also_runs_e2e_and_api_it(self) -> None:
        self.assertEqual(
            select("apps/web/README.md", "apps/web/src/x.ts"),
            WEB_SOURCE_SELECTION,
        )

    def test_smoke_spec_with_api_it_change_runs_both(self) -> None:
        self.assertEqual(
            select("apps/web/tests/real-backend/admin/x.spec.ts", "tests/integration/api/x.py"),
            expected(web=True, it=["api"], admin_real_backend=True),
        )

    def test_union_does_not_depend_on_file_order(self) -> None:
        cases = [
            (("Dockerfile", "docs/x.md"), RUN_ALL),
            (("docs/x.md", "Dockerfile"), RUN_ALL),
            (("apps/web/src/x.ts", "docs/x.md"), WEB_SOURCE_SELECTION),
            (("docs/x.md", "apps/web/src/x.ts"), WEB_SOURCE_SELECTION),
            (("apps/web/src/x.ts", "apps/web/README.md"), WEB_SOURCE_SELECTION),
            (("apps/web/README.md", "apps/web/src/x.ts"), WEB_SOURCE_SELECTION),
        ]
        for paths, expected_selection in cases:
            with self.subTest(paths=paths):
                self.assertEqual(select(*paths), expected_selection)

    def test_ci_scripts_is_set_regardless_of_order(self) -> None:
        self.assertTrue(select(".github/workflows/ci.yml", "docs/x.md").ci_scripts)
        self.assertTrue(select("docs/x.md", ".github/workflows/ci.yml").ci_scripts)

    def test_every_permutation_gives_the_same_selection(self) -> None:
        path_sets = [
            ("apps/crawler/src/x.py", "apps/api/src/y.py", "docs/x.md", "apps/web/README.md"),
            ("apps/web/src/x.ts", "apps/indexer/x.py", "docs/x.md", "README.md", "Dockerfile"),
            (
                "apps/web/tests/real-backend/admin/x.spec.ts",
                "tests/integration/crawler/x.py",
                "scripts/run-admin-real-backend-test.sh",
                "apps/web/README.md",
            ),
        ]
        for paths in path_sets:
            baseline = select(*paths)
            for permutation in itertools.permutations(paths):
                with self.subTest(permutation=permutation):
                    self.assertEqual(select(*permutation), baseline)

    def test_single_unknown_file_makes_everything_run(self) -> None:
        decision = ci_changes.decide_from_paths(["docs/x.md", "Dockerfile"])
        self.assertEqual(decision.selection, RUN_ALL)
        self.assertIn("Dockerfile", decision.reason)

    def test_empty_change_runs_nothing(self) -> None:
        decision = ci_changes.decide_from_paths([])
        self.assertEqual(decision.selection, RUN_NOTHING)
        self.assertFalse(decision.selection.run_all)
        self.assertEqual(decision.reason, "変更ファイルなし")

    def test_blank_paths_are_ignored(self) -> None:
        self.assertEqual(select("", "docs/x.md"), RUN_NOTHING)

    def test_run_all_is_set_only_when_a_rule_runs_everything(self) -> None:
        self.assertTrue(select("Dockerfile").run_all)
        self.assertTrue(select(".github/workflows/ci.yml").run_all)
        self.assertFalse(select("apps/web/src/x.ts").run_all)

    def test_ci_scripts_is_not_set_for_application_code(self) -> None:
        self.assertFalse(select("apps/api/src/x.py").ci_scripts)
        self.assertTrue(select("Dockerfile").ci_scripts)


class ResolveRevisionsTest(unittest.TestCase):
    def test_pull_request_uses_three_dot_range(self) -> None:
        event = {"pull_request": {"base": {"sha": BASE_SHA}, "head": {"sha": HEAD_SHA}}}
        self.assertEqual(
            ci_changes.resolve_revisions("pull_request", event), (f"{BASE_SHA}...{HEAD_SHA}",)
        )

    def test_push_uses_before_and_after(self) -> None:
        event = {"before": BASE_SHA, "after": HEAD_SHA}
        self.assertEqual(ci_changes.resolve_revisions("push", event), (BASE_SHA, HEAD_SHA))

    def test_failures_raise(self) -> None:
        cases = {
            "push before が全 0": ("push", {"before": ZERO_SHA, "after": HEAD_SHA}),
            "push before なし": ("push", {"after": HEAD_SHA}),
            "push after なし": ("push", {"before": BASE_SHA}),
            "push に -- で始まる値": ("push", {"before": "--output=x", "after": HEAD_SHA}),
            "push に短縮 SHA": ("push", {"before": "abc123", "after": HEAD_SHA}),
            "PR に pull_request なし": ("pull_request", {}),
            "PR の base なし": (
                "pull_request",
                {"pull_request": {"head": {"sha": HEAD_SHA}}},
            ),
            "PR の head.sha が文字列でない": (
                "pull_request",
                {"pull_request": {"base": {"sha": BASE_SHA}, "head": {"sha": None}}},
            ),
            "未知のイベント": ("merge_group", {}),
            "イベント名なし": ("", {}),
        }
        for label, (event_name, event) in cases.items():
            with self.subTest(label), self.assertRaises(ChangeDetectionError):
                ci_changes.resolve_revisions(event_name, event)


class CommitShaBoundaryTest(unittest.TestCase):
    def resolve_push_before(self, before: str) -> tuple[str, ...]:
        return ci_changes.resolve_revisions("push", {"before": before, "after": HEAD_SHA})

    def test_real_sha_starting_with_zero_is_accepted(self) -> None:
        # 先頭が 0 でも、全てが 0 でなければ本物の SHA。全 0(ブランチ新規作成)と誤判定しない。
        leading_zero_sha = "0" + "a" * 39
        self.assertEqual(self.resolve_push_before(leading_zero_sha), (leading_zero_sha, HEAD_SHA))

    def test_sha256_object_id_is_accepted(self) -> None:
        sha256 = "a" * 64
        self.assertEqual(self.resolve_push_before(sha256), (sha256, HEAD_SHA))

    def test_all_zero_sha256_is_rejected(self) -> None:
        with self.assertRaises(ChangeDetectionError):
            self.resolve_push_before("0" * 64)

    def test_trailing_garbage_or_wrong_length_is_rejected(self) -> None:
        # 先頭だけが 16 進数で、後ろに余計な文字が続く値を、git の引数に渡さない。
        for value in ["a" * 40 + "x", "a" * 41, "a" * 39, "a" * 63, "a" * 65, "a" * 40 + "\n"]:
            with self.subTest(value=value), self.assertRaises(ChangeDetectionError):
                self.resolve_push_before(value)

    def test_uppercase_hex_is_rejected(self) -> None:
        with self.assertRaises(ChangeDetectionError):
            self.resolve_push_before("A" * 40)


class DecideTest(unittest.TestCase):
    @staticmethod
    def _unreachable_event() -> dict[str, object]:
        raise AssertionError("変更検知をしないイベントでイベントを読んではいけない")

    @staticmethod
    def _unreachable_diff(_revisions: Sequence[str]) -> list[str]:
        raise AssertionError("変更検知をしないイベントで git を呼んではいけない")

    def test_schedule_and_dispatch_run_everything_without_detection(self) -> None:
        for event_name in ("schedule", "workflow_dispatch"):
            with self.subTest(event_name):
                decision = ci_changes.decide(
                    event_name, self._unreachable_event, self._unreachable_diff
                )
                self.assertEqual(decision.selection, RUN_ALL)

    def test_pull_request_uses_diff_result(self) -> None:
        event = {"pull_request": {"base": {"sha": BASE_SHA}, "head": {"sha": HEAD_SHA}}}
        received: list[Sequence[str]] = []

        def diff_paths(revisions: Sequence[str]) -> list[str]:
            received.append(revisions)
            return ["docs/x.md"]

        decision = ci_changes.decide("pull_request", lambda: event, diff_paths)
        self.assertEqual(decision.selection, RUN_NOTHING)
        self.assertEqual(received, [(f"{BASE_SHA}...{HEAD_SHA}",)])

    def test_git_failure_runs_everything(self) -> None:
        event = {"before": BASE_SHA, "after": HEAD_SHA}

        def failing_diff(_revisions: Sequence[str]) -> list[str]:
            raise ChangeDetectionError("git diff が失敗")

        decision = ci_changes.decide("push", lambda: event, failing_diff)
        self.assertEqual(decision.selection, RUN_ALL)
        self.assertIn("判定に失敗", decision.reason)

    def test_zero_before_runs_everything(self) -> None:
        event = {"before": ZERO_SHA, "after": HEAD_SHA}
        decision = ci_changes.decide("push", lambda: event, self._unreachable_diff)
        self.assertEqual(decision.selection, RUN_ALL)

    def test_unreadable_event_runs_everything(self) -> None:
        def broken_event() -> dict[str, object]:
            raise ChangeDetectionError("イベントの JSON を読めない")

        decision = ci_changes.decide("pull_request", broken_event, self._unreachable_diff)
        self.assertEqual(decision.selection, RUN_ALL)

    def test_unknown_event_runs_everything(self) -> None:
        decision = ci_changes.decide("merge_group", lambda: {}, self._unreachable_diff)
        self.assertEqual(decision.selection, RUN_ALL)

    def test_empty_diff_from_successful_git_runs_nothing(self) -> None:
        event = {"before": BASE_SHA, "after": HEAD_SHA}
        decision = ci_changes.decide("push", lambda: event, lambda _revisions: [])
        self.assertEqual(decision.selection, RUN_NOTHING)


class FormatOutputsTest(unittest.TestCase):
    def test_nothing(self) -> None:
        outputs = ci_changes.format_outputs(Decision(RUN_NOTHING, "変更ファイルなし"))
        self.assertEqual(
            outputs,
            {
                "python_components": "[]",
                "web": "false",
                "openapi": "false",
                "e2e": "false",
                "it_components": "[]",
                "admin_real_backend": "false",
                "ci_scripts": "false",
                "all": "false",
                "reason": "変更ファイルなし",
            },
        )

    def test_all(self) -> None:
        outputs = ci_changes.format_outputs(Decision(RUN_ALL, "全件"))
        self.assertEqual(outputs["python_components"], '["indexer","crawler","api","mcp","chat"]')
        self.assertEqual(outputs["it_components"], '["indexer","crawler","api","mcp","chat"]')
        self.assertEqual(outputs["all"], "true")
        self.assertEqual(outputs["ci_scripts"], "true")
        self.assertEqual(outputs["admin_real_backend"], "true")

    def test_asymmetric_selections_fill_every_key(self) -> None:
        # 値が 1 つずつ違うので、キーの取り違えを検出できる。
        cases = [
            (
                Selection(
                    python_components=frozenset({"api", "crawler"}),
                    web=True,
                    it_components=frozenset({"api"}),
                    ci_scripts=True,
                ),
                {
                    "python_components": '["crawler","api"]',
                    "web": "true",
                    "openapi": "false",
                    "e2e": "false",
                    "it_components": '["api"]',
                    "admin_real_backend": "false",
                    "ci_scripts": "true",
                    "all": "false",
                    "reason": "r",
                },
            ),
            (
                Selection(
                    openapi=True,
                    e2e=True,
                    it_components=frozenset({"indexer", "crawler"}),
                    admin_real_backend=True,
                    run_all=True,
                ),
                {
                    "python_components": "[]",
                    "web": "false",
                    "openapi": "true",
                    "e2e": "true",
                    "it_components": '["indexer","crawler"]',
                    "admin_real_backend": "true",
                    "ci_scripts": "false",
                    "all": "true",
                    "reason": "r",
                },
            ),
        ]
        for selection, expected_outputs in cases:
            with self.subTest(expected_outputs=expected_outputs):
                self.assertEqual(
                    ci_changes.format_outputs(Decision(selection, "r")), expected_outputs
                )

    def test_components_are_in_fixed_order(self) -> None:
        selection = expected(python=["api", "indexer"])
        outputs = ci_changes.format_outputs(Decision(selection, "x"))
        self.assertEqual(outputs["python_components"], '["indexer","api"]')

    def test_reason_is_single_line(self) -> None:
        outputs = ci_changes.format_outputs(Decision(RUN_ALL, "a\nb  c"))
        self.assertEqual(outputs["reason"], "a b c")


class MainTest(unittest.TestCase):
    def test_writes_github_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = Path(tmp_dir) / "output"
            env = {"GITHUB_EVENT_NAME": "schedule", "GITHUB_OUTPUT": str(output_path)}
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ci_changes.main(env), 0)
            lines = output_path.read_text(encoding="utf-8").splitlines()
        self.assertIn('python_components=["indexer","crawler","api","mcp","chat"]', lines)
        self.assertIn("web=true", lines)
        self.assertIn("admin_real_backend=true", lines)
        self.assertIn("all=true", lines)
        # JSON 配列の値に改行を含まないので、1 行 1 値になる。
        self.assertTrue(all("=" in line for line in lines))

    def _run_main_and_read_output(self, env: dict[str, str]) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = Path(tmp_dir) / "output"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ci_changes.main({**env, "GITHUB_OUTPUT": str(output_path)}), 0)
            return output_path.read_text(encoding="utf-8").splitlines()

    def test_unreadable_event_file_runs_everything(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            env = {
                "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_EVENT_PATH": str(Path(tmp_dir) / "missing.json"),
            }
            lines = self._run_main_and_read_output(env)
        self.assertIn("all=true", lines)
        self.assertTrue(any(line.startswith("reason=全件実行: 判定に失敗") for line in lines))

    def test_git_not_found_runs_everything(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            event_path = Path(tmp_dir) / "event.json"
            event_path.write_text(
                json.dumps({"before": BASE_SHA, "after": HEAD_SHA}), encoding="utf-8"
            )
            env = {"GITHUB_EVENT_NAME": "push", "GITHUB_EVENT_PATH": str(event_path)}
            with mock.patch.object(
                ci_changes.subprocess, "run", side_effect=FileNotFoundError("git")
            ):
                lines = self._run_main_and_read_output(env)
        self.assertIn("all=true", lines)
        self.assertTrue(any("git を実行できない" in line for line in lines))


class LoadEventTest(unittest.TestCase):
    def test_invalid_event_files_raise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            not_json = Path(tmp_dir) / "not_json"
            not_json.write_text("{", encoding="utf-8")
            not_object = Path(tmp_dir) / "not_object"
            not_object.write_text("[]", encoding="utf-8")
            for path in (str(not_json), str(not_object), str(Path(tmp_dir) / "missing")):
                with self.subTest(path), self.assertRaises(ChangeDetectionError):
                    ci_changes.load_event(path)

    def test_reads_event(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "event.json"
            path.write_text(json.dumps({"before": BASE_SHA}), encoding="utf-8")
            self.assertEqual(ci_changes.load_event(str(path)), {"before": BASE_SHA})


class GitDiffPathsTest(unittest.TestCase):
    """実際の git リポジトリで、リネームの前後と失敗を確かめる。"""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp_dir.cleanup)
        self.repo = Path(self._tmp_dir.name)
        self._previous_cwd = os.getcwd()
        os.chdir(self.repo)
        self.addCleanup(os.chdir, self._previous_cwd)
        self._git("init", "-q")

    def _git(self, *args: str) -> str:
        completed = subprocess.run(
            [
                "git",
                "-c",
                "user.name=ci-test",
                "-c",
                "user.email=ci-test@example.com",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        )
        return completed.stdout.strip()

    def _commit_files(self, files: dict[str, str | None]) -> str:
        for name, content in files.items():
            path = self.repo / name
            if content is None:
                path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        self._git("add", "-A")
        self._git("commit", "-q", "--allow-empty", "-m", "commit")
        return self._git("rev-parse", "HEAD")

    def test_rename_counts_both_old_and_new_paths(self) -> None:
        body = "line\n" * 50
        before = self._commit_files({"apps/api/old.py": body})
        (self.repo / "docs").mkdir()
        self._git("mv", "apps/api/old.py", "docs/new.md")
        after = self._commit_files({})

        paths = ci_changes.git_diff_paths((before, after))

        self.assertCountEqual(paths[:-1], ["apps/api/old.py", "docs/new.md"])
        # 変更前のパスを数えるので、docs への移動でも api のテストが選ばれる。
        self.assertEqual(
            ci_changes.decide_from_paths(paths).selection,
            expected(python=["api"], openapi=True, it=["api", "mcp", "chat"], admin_real_backend=True),
        )

    def test_three_dot_range_uses_merge_base(self) -> None:
        base = self._commit_files({"docs/a.md": "a"})
        self._git("checkout", "-q", "-b", "topic")
        head = self._commit_files({"apps/api/x.py": "x"})
        self._git("checkout", "-q", "-")
        self._commit_files({"docs/main-only.md": "m"})

        paths = ci_changes.git_diff_paths((f"{base}...{head}",))

        self.assertEqual([path for path in paths if path], ["apps/api/x.py"])

    def test_non_ascii_path_is_not_quoted(self) -> None:
        before = self._commit_files({"docs/a.md": "a"})
        after = self._commit_files({"docs/日本語.md": "b"})
        self.assertIn("docs/日本語.md", ci_changes.git_diff_paths((before, after)))

    def _commit_path_with_invalid_utf8(self, path: bytes) -> str:
        """作業ツリーを介さず、インデックスに非 UTF-8 のパスを直接登録してコミットする。

        macOS のファイルシステムは非 UTF-8 のファイル名を作れないので、git の配管コマンドを使う。
        """
        blob_sha = subprocess.run(
            ["git", "hash-object", "-w", "--stdin"],
            cwd=self.repo,
            input=b"x",
            capture_output=True,
            check=True,
        ).stdout.strip()
        subprocess.run(
            ["git", "update-index", "--add", "--index-info"],
            cwd=self.repo,
            input=b"100644 " + blob_sha + b"\t" + path + b"\n",
            capture_output=True,
            check=True,
        )
        self._git("commit", "-q", "-m", "invalid utf-8 path")
        return self._git("rev-parse", "HEAD")

    def test_non_utf8_path_raises_and_everything_runs(self) -> None:
        before = self._commit_files({"docs/a.md": "a"})
        after = self._commit_path_with_invalid_utf8(b"docs/\xff.md")

        with self.assertRaisesRegex(ChangeDetectionError, "UTF-8"):
            ci_changes.git_diff_paths((before, after))

        decision = ci_changes.decide(
            "push",
            lambda: {"before": before, "after": after},
            ci_changes.git_diff_paths,
        )
        self.assertEqual(decision.selection, RUN_ALL)
        # 非 UTF-8 のパスが reason に混ざらないので、出力の書き込みも失敗しない。
        decision.reason.encode("utf-8")

    def test_unknown_commit_raises(self) -> None:
        self._commit_files({"docs/a.md": "a"})
        with self.assertRaises(ChangeDetectionError):
            ci_changes.git_diff_paths(("c" * 40, "d" * 40))

    def test_empty_diff_returns_no_paths(self) -> None:
        commit = self._commit_files({"docs/a.md": "a"})
        self.assertEqual([path for path in ci_changes.git_diff_paths((commit, commit)) if path], [])


class GitFailureMessageTest(unittest.TestCase):
    def _fail_with(self, stderr: bytes) -> str:
        completed = subprocess.CompletedProcess(args=[], returncode=128, stdout=b"", stderr=stderr)
        with (
            mock.patch.object(ci_changes.subprocess, "run", return_value=completed),
            self.assertRaises(ChangeDetectionError) as context,
        ):
            ci_changes.git_diff_paths(("a" * 40,))
        return str(context.exception)

    def test_first_stderr_line_is_included_with_normalized_spaces(self) -> None:
        message = self._fail_with(b"\n  fatal:   bad  revision 'x'\nsecond line\n")
        self.assertEqual(message, "git diff が失敗(終了コード 128): fatal: bad revision 'x'")

    def test_empty_stderr_is_omitted(self) -> None:
        self.assertEqual(self._fail_with(b" \n"), "git diff が失敗(終了コード 128)")

    def test_undecodable_stderr_does_not_crash(self) -> None:
        message = self._fail_with(b"fatal: bad \xff path\n")
        self.assertIn("fatal: bad", message)

    def test_failure_reason_is_single_line_in_outputs(self) -> None:
        event = {"before": BASE_SHA, "after": HEAD_SHA}
        completed = subprocess.CompletedProcess(
            args=[], returncode=128, stdout=b"", stderr=b"fatal: a\tb\n"
        )
        with mock.patch.object(ci_changes.subprocess, "run", return_value=completed):
            decision = ci_changes.decide("push", lambda: event, ci_changes.git_diff_paths)
        outputs = ci_changes.format_outputs(decision)
        self.assertIn("fatal: a b", outputs["reason"])
        self.assertNotIn("\n", outputs["reason"])


if __name__ == "__main__":
    unittest.main()
