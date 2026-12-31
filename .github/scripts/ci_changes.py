"""変更されたファイルから、CI で実行するジョブを決める。

判定はファイル単位で行う。各ファイルに RULES を上から順に当てはめ、最初に当たった規則だけを
適用する(first-match)。変更された全ファイルの結果の和集合が、実行するものになる。
どの規則にも当たらないファイルは、影響範囲を限定できないので全件を実行する。

判定に失敗したとき(git の失敗、比較基準の取得不能、イベント種別の不明)も全件に倒す。
schedule と workflow_dispatch は、変更検知をせず全件を実行する。

入力(環境変数): GITHUB_EVENT_NAME、GITHUB_EVENT_PATH(イベントの JSON)
出力: GITHUB_OUTPUT に `key=value` を追記する(未設定なら標準出力のみ)。
依存関係の表の正本はこのファイル。表を変えるときは README の表も一緒に更新する。
"""

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass

# 出力する JSON 配列の並び順もこの順にする。
COMPONENTS = ("indexer", "crawler", "api", "mcp", "chat")

# 変更検知をせず、常に全件を実行するイベント。
FULL_RUN_EVENTS = frozenset({"schedule", "workflow_dispatch"})

# git の引数として渡すので、`-` で始まる値などを通さないよう 16 進数だけを許す。
_COMMIT_SHA_PATTERN = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_ZERO_SHA_PATTERN = re.compile(r"0+")


class ChangeDetectionError(Exception):
    """変更ファイルを判定できなかった。呼び出し側で全件実行に倒す。"""


@dataclass(frozen=True)
class Selection:
    """実行するジョブの選択。"""

    python_components: frozenset[str] = frozenset()
    web: bool = False
    openapi: bool = False
    e2e: bool = False
    it_components: frozenset[str] = frozenset()
    admin_real_backend: bool = False
    ci_scripts: bool = False
    run_all: bool = False

    def union(self, other: "Selection") -> "Selection":
        return Selection(
            python_components=self.python_components | other.python_components,
            web=self.web or other.web,
            openapi=self.openapi or other.openapi,
            e2e=self.e2e or other.e2e,
            it_components=self.it_components | other.it_components,
            admin_real_backend=self.admin_real_backend or other.admin_real_backend,
            ci_scripts=self.ci_scripts or other.ci_scripts,
            run_all=self.run_all or other.run_all,
        )


@dataclass(frozen=True)
class Decision:
    selection: Selection
    reason: str


RUN_NOTHING = Selection()
RUN_ALL = Selection(
    python_components=frozenset(COMPONENTS),
    web=True,
    openapi=True,
    e2e=True,
    it_components=frozenset(COMPONENTS),
    admin_real_backend=True,
    ci_scripts=True,
    run_all=True,
)
# compose のスタック全体を使うテスト(全コンポーネントの IT と、実バックエンドのスモーク)。
_ALL_STACK_TESTS = Selection(it_components=frozenset(COMPONENTS), admin_real_backend=True)


@dataclass(frozen=True)
class Rule:
    pattern: re.Pattern[str]
    select: Callable[[re.Match[str]], Selection]


def _rule(pattern: str, selection: Selection) -> Rule:
    return Rule(re.compile(pattern), lambda _match: selection)


def _it_of_matched_component(match: re.Match[str]) -> Selection:
    return Selection(it_components=frozenset({match["component"]}))


_COMPONENT_GROUP = "(?P<component>indexer|crawler|api|mcp|chat)"

# 上から順に当てはめ、最初に当たった規則を使う。順序が意味を持つ(優先 1 → 5)。
RULES: tuple[Rule, ...] = (
    # 優先 1: CI 自身の変更はすべてを確かめる。
    _rule(r"\.github/.*", RUN_ALL),
    # 優先 2: apps/web の prettier は .md も検査するので web の品質検査は要るが、
    # E2E・IT は要らない。
    _rule(r"apps/web/.*\.md", Selection(web=True)),
    # 優先 3: コンポーネントごとの依存関係。
    # 実バックエンドのスモーク(admin_real_backend)は web → api → crawler / indexer → OpenSearch を
    # つないで確かめるので、どのコンポーネントの変更でも実行する。
    # chat・mcp・llm-stub の変更でも実行するのは、Chat の画面のスモーク(web → chat → mcp → api。LLM は
    # スタブ)があるため。
    _rule(
        r"apps/indexer/.*",
        Selection(
            python_components=frozenset({"indexer"}),
            it_components=frozenset(COMPONENTS),
            admin_real_backend=True,
        ),
    ),
    _rule(
        r"apps/crawler/.*",
        Selection(
            python_components=frozenset({"crawler"}),
            it_components=frozenset({"crawler", "api"}),
            admin_real_backend=True,
        ),
    ),
    # mcp と chat の IT は、Search API との契約のずれを見つけるためにも実行する。
    _rule(
        r"apps/api/.*",
        Selection(
            python_components=frozenset({"api"}),
            openapi=True,
            it_components=frozenset({"api", "mcp", "chat"}),
            admin_real_backend=True,
        ),
    ),
    # mcp は Search API を呼ぶだけで、OpenAPI・E2E には影響しない。
    # chat の IT は、Tool の契約と許可する Host のずれを見つけるために実行する。
    _rule(
        r"apps/mcp/.*",
        Selection(
            python_components=frozenset({"mcp"}),
            it_components=frozenset({"mcp", "chat"}),
            admin_real_backend=True,
        ),
    ),
    _rule(
        r"apps/chat/.*",
        Selection(
            python_components=frozenset({"chat"}),
            it_components=frozenset({"chat"}),
            admin_real_backend=True,
        ),
    ),
    # LLM のスタブは、chat の IT と実バックエンドのスモークが使う。
    _rule(
        r"tests/integration/llm-stub/.*",
        Selection(it_components=frozenset({"chat"}), admin_real_backend=True),
    ),
    # スモークの spec と設定は、モック E2E・OpenAPI・api の IT に影響しない。
    # web の lint・format・型検査の対象なので、web の品質検査は要る。apps/web/.* より前に置く。
    _rule(r"apps/web/tests/real-backend/.*", Selection(web=True, admin_real_backend=True)),
    _rule(
        r"apps/web/.*",
        Selection(
            web=True,
            openapi=True,
            e2e=True,
            it_components=frozenset({"api", "chat"}),
            admin_real_backend=True,
        ),
    ),
    # tests/integration/<x>/ には samples/*.md などテスト対象のデータもあるので、
    # 拡張子では除外しない。
    Rule(re.compile(rf"tests/integration/{_COMPONENT_GROUP}/.*"), _it_of_matched_component),
    # スモーク専用の compose の上書き設定など。IT からは使わない。
    _rule(r"tests/integration/admin-real-backend/.*", Selection(admin_real_backend=True)),
    # ci-scripts の test_compose.py が、本番用の compose を読む。
    _rule(r"deploy/compose/.*", _ALL_STACK_TESTS.union(Selection(ci_scripts=True))),
    Rule(
        re.compile(rf"scripts/run-{_COMPONENT_GROUP}-integration-test\.sh"),
        _it_of_matched_component,
    ),
    _rule(r"scripts/run-admin-real-backend-test\.sh", Selection(admin_real_backend=True)),
    # スモークのスクリプトも scripts/lib/it-common.sh を使う。
    _rule(r"scripts/lib/.*", _ALL_STACK_TESTS),
    # api の単体テスト(tests/contract/test_schema_contract.py)と、crawler の単体テスト
    # (tests/infrastructure/opensearch/test_crawl_state_store.py)が infra/opensearch/schema を読む。
    _rule(
        r"infra/opensearch/.*",
        Selection(
            python_components=frozenset({"api", "crawler"}),
            it_components=frozenset(COMPONENTS),
            admin_real_backend=True,
        ),
    ),
    # 優先 4: テストに影響しないと明示したパスだけ、何も実行しない。
    _rule(
        r"docs/.*|agent_tasks/.*|\.claude/.*|[^/]+\.md"
        r"|scripts/new-task\.sh|scripts/archive_task\.sh"
        r"|\.agent-dev-workflow\.lock\.json",
        RUN_NOTHING,
    ),
)


def classify_path(path: str) -> Selection:
    """1 ファイルに実行するものを返す。どの規則にも当たらなければ全件(優先 5)。"""
    for rule in RULES:
        match = rule.pattern.fullmatch(path)
        if match:
            return rule.select(match)
    return RUN_ALL


def decide_from_paths(paths: Iterable[str]) -> Decision:
    """変更ファイルの一覧から、実行するものを決める。空の一覧は「変更なし」として何も実行しない。"""
    changed_paths = [path for path in paths if path]
    if not changed_paths:
        # git が成功して差分が空なら、実際に変更がない(空コミットなど)。
        # テストの対象がないので全件にはしない。
        # 差分を取れなかった場合は、ここではなく ChangeDetectionError で全件に倒れる。
        return Decision(RUN_NOTHING, "変更ファイルなし")

    selection = RUN_NOTHING
    first_path_running_all: str | None = None
    for path in changed_paths:
        path_selection = classify_path(path)
        if path_selection.run_all and first_path_running_all is None:
            first_path_running_all = path
        selection = selection.union(path_selection)

    if first_path_running_all is not None:
        return Decision(selection, f"全件実行: {first_path_running_all} は影響範囲を限定できない")
    return Decision(selection, f"変更ファイル {len(changed_paths)} 件を判定")


def _read_sha(value: object, label: str) -> str:
    if not isinstance(value, str) or not _COMMIT_SHA_PATTERN.fullmatch(value):
        raise ChangeDetectionError(f"{label} のコミット SHA が不正または未取得")
    if _ZERO_SHA_PATTERN.fullmatch(value):
        raise ChangeDetectionError(f"{label} が全て 0(比較できる基準がない)")
    return value


def _read_object(event: Mapping[str, object], key: str) -> Mapping[str, object]:
    value = event.get(key)
    if not isinstance(value, dict):
        raise ChangeDetectionError(f"イベントに {key} がない")
    return value


def resolve_revisions(event_name: str, event: Mapping[str, object]) -> tuple[str, ...]:
    """イベントから、`git diff` に渡す比較対象を決める。"""
    if event_name == "pull_request":
        pull_request = _read_object(event, "pull_request")
        base_sha = _read_sha(_read_object(pull_request, "base").get("sha"), "PR の base")
        head_sha = _read_sha(_read_object(pull_request, "head").get("sha"), "PR の head")
        return (f"{base_sha}...{head_sha}",)
    if event_name == "push":
        before_sha = _read_sha(event.get("before"), "push の before")
        after_sha = _read_sha(event.get("after"), "push の after")
        return (before_sha, after_sha)
    raise ChangeDetectionError(f"未対応のイベント種別: {event_name or '(未設定)'}")


def load_event(event_path: str) -> Mapping[str, object]:
    try:
        with open(event_path, encoding="utf-8") as event_file:
            event = json.load(event_file)
    except (OSError, ValueError) as error:
        raise ChangeDetectionError(f"イベントの JSON を読めない: {error}") from error
    if not isinstance(event, dict):
        raise ChangeDetectionError("イベントの JSON がオブジェクトではない")
    return event


def _first_stderr_line(stderr: bytes) -> str:
    """git の失敗理由として、stderr の最初の空でない行を返す。空白は 1 つに正規化する。"""
    for line in stderr.decode("utf-8", errors="replace").splitlines():
        normalized = " ".join(line.split())
        if normalized:
            return normalized
    return ""


def git_diff_paths(revisions: Sequence[str]) -> list[str]:
    """変更されたパスを返す。`--no-renames` でリネームを削除と追加に分け、前後の両パスを数える。"""
    command = ["git", "diff", "--name-only", "--no-renames", "-z", *revisions, "--"]
    try:
        completed = subprocess.run(command, capture_output=True, check=False)
    except OSError as error:
        raise ChangeDetectionError(f"git を実行できない: {error}") from error
    if completed.returncode != 0:
        message = f"git diff が失敗(終了コード {completed.returncode})"
        stderr_line = _first_stderr_line(completed.stderr)
        raise ChangeDetectionError(f"{message}: {stderr_line}" if stderr_line else message)
    # ロケールに依存しないよう、バイト列を UTF-8 として自分でデコードする。
    # surrogateescape で読み進めると、非 UTF-8 のパスが reason や GITHUB_OUTPUT への書き込みで
    # 例外になる。読めないパスは影響範囲を判断できないので、全件実行に倒す。
    try:
        stdout = completed.stdout.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ChangeDetectionError("git の出力を UTF-8 として読めない(非 UTF-8 のパス)") from error
    # -z は NUL 区切りで出力する。日本語などのパスがエスケープされない。
    return stdout.split("\0")


def decide(
    event_name: str,
    read_event: Callable[[], Mapping[str, object]],
    diff_paths: Callable[[Sequence[str]], list[str]],
) -> Decision:
    if event_name in FULL_RUN_EVENTS:
        return Decision(RUN_ALL, f"全件実行: {event_name} は変更検知をしない")
    try:
        revisions = resolve_revisions(event_name, read_event())
        paths = diff_paths(revisions)
    except ChangeDetectionError as error:
        return Decision(RUN_ALL, f"全件実行: 判定に失敗したため({error})")
    return decide_from_paths(paths)


def _json_array(components: frozenset[str]) -> str:
    return json.dumps([name for name in COMPONENTS if name in components], separators=(",", ":"))


def format_outputs(decision: Decision) -> dict[str, str]:
    """ジョブの `if:` にそのまま使える値にする。配列は JSON 文字列、真偽値は true / false。"""
    selection = decision.selection
    return {
        "python_components": _json_array(selection.python_components),
        "web": str(selection.web).lower(),
        "openapi": str(selection.openapi).lower(),
        "e2e": str(selection.e2e).lower(),
        "it_components": _json_array(selection.it_components),
        "admin_real_backend": str(selection.admin_real_backend).lower(),
        "ci_scripts": str(selection.ci_scripts).lower(),
        "all": str(selection.run_all).lower(),
        # GITHUB_OUTPUT は 1 行 1 値なので、改行を含めない。
        "reason": " ".join(decision.reason.split()),
    }


def main(env: Mapping[str, str]) -> int:
    event_name = env.get("GITHUB_EVENT_NAME", "")
    event_path = env.get("GITHUB_EVENT_PATH", "")
    decision = decide(event_name, lambda: load_event(event_path), git_diff_paths)

    lines = [f"{key}={value}" for key, value in format_outputs(decision).items()]
    print("\n".join(lines))
    output_path = env.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output_file:
            output_file.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
