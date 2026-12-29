"""`infrastructure/auth_store` の呼び出しの制限(認証・認可 設計書 14.1)の AST 検査。

- 書き込み(`create`・`index`・`delete`・`delete_by_query`・`indices.refresh`)は `writer.py` だけ。
- 書き込みの索引は、設定の 2 つ(`self._users_index`・`self._sessions_index`)だけ。
- ほかのファイルが呼んでよいのは、読み取りと `close` だけ。

限界は `test_read_only_rules.py` と同じ(名前に `client` を含む属性チェーンの呼び出しだけを見る)。
"""

import ast
from collections.abc import Mapping

import pytest

from tests.architecture.test_read_only_rules import attribute_chain, find_client_calls, load_sources

AUTH_STORE_DIRECTORY = "infrastructure/auth_store"
WRITER_FILE = f"{AUTH_STORE_DIRECTORY}/writer.py"

ALLOWED_WRITE_CALLS = frozenset({"create", "index", "delete", "delete_by_query", "indices.refresh"})
ALLOWED_OTHER_CALLS = frozenset({"get", "search", "indices.exists", "close"})
ALLOWED_INDEX_ARGUMENTS = (["self", "_users_index"], ["self", "_sessions_index"])


def find_disallowed_calls(sources: Mapping[str, str]) -> list[str]:
    problems: list[str] = []
    for path, source in sorted(sources.items()):
        allowed = ALLOWED_WRITE_CALLS if path == WRITER_FILE else ALLOWED_OTHER_CALLS
        problems += [
            f"{path}:{call.line} calls {call.name}"
            for call in find_client_calls(ast.parse(source))
            if call.name not in allowed or call.forwards_arbitrary_arguments
        ]
    return problems


def find_writes_to_other_indices(source: str) -> list[int]:
    """`index=` が、設定の 2 索引の属性そのものでない書き込みの行番号。"""
    write_lines = {
        call.line
        for call in find_client_calls(ast.parse(source))
        if call.name in ALLOWED_WRITE_CALLS
    }
    problems: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and node.lineno in write_lines):
            continue
        indices = [keyword.value for keyword in node.keywords if keyword.arg == "index"]
        if len(indices) != 1 or attribute_chain(indices[0]) not in ALLOWED_INDEX_ARGUMENTS:
            problems.append(node.lineno)
    return problems


def test_the_auth_store_calls_only_the_allowed_apis() -> None:
    sources = load_sources(AUTH_STORE_DIRECTORY)

    assert WRITER_FILE in sources
    assert find_disallowed_calls(sources) == []


def test_the_writer_calls_every_allowed_write_and_only_on_the_two_indices() -> None:
    source = load_sources(AUTH_STORE_DIRECTORY)[WRITER_FILE]

    assert {call.name for call in find_client_calls(ast.parse(source))} == ALLOWED_WRITE_CALLS
    assert find_writes_to_other_indices(source) == []


@pytest.mark.parametrize("api", sorted(ALLOWED_WRITE_CALLS | {"bulk", "indices.delete"}))
def test_a_write_outside_the_writer_is_detected(api: str) -> None:
    sources = {f"{AUTH_STORE_DIRECTORY}/store.py": f"self._write_client.{api}(index='x')"}

    assert len(find_disallowed_calls(sources)) == 1


@pytest.mark.parametrize("api", ["bulk", "update", "update_by_query", "indices.delete"])
def test_an_api_outside_the_list_is_detected_in_the_writer(api: str) -> None:
    sources = {WRITER_FILE: f"self._write_client.{api}(index=self._users_index)"}

    assert len(find_disallowed_calls(sources)) == 1


@pytest.mark.parametrize(
    "arguments",
    ["index='loreley-jobs'", "index=index", "index=self._jobs_index", "body=body"],
)
def test_a_write_to_another_index_is_detected(arguments: str) -> None:
    assert find_writes_to_other_indices(f"self._write_client.delete({arguments})") == [1]
