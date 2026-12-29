"""依存の規則(CMS 3 章)。AST で import 文を調べる(動的な import は検出できない)。"""

import ast
from pathlib import Path

import pytest

PACKAGE = "loreley_chat"
PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "src" / PACKAGE

# モジュール → import してよい内部モジュール。`__init__`(版の定数)はどこからでもよい。
ALLOWED_INTERNAL: dict[str, frozenset[str]] = {
    "__init__": frozenset(),
    "server": frozenset(
        {"answer", "auth", "contract", "request_guard", "config", "llm", "mcp_client"}
    ),
    "auth": frozenset({"contract"}),
    "answer": frozenset(
        {"prompt", "tools", "citations", "outcome", "contract", "llm", "mcp_client"}
    ),
    "prompt": frozenset({"contract"}),
    "citations": frozenset({"contract"}),
    "outcome": frozenset({"contract"}),
    "tools": frozenset({"mcp_client"}),
    "llm": frozenset({"llm_errors"}),
    "llm_errors": frozenset(),
    "mcp_client": frozenset(),
    "request_guard": frozenset({"contract"}),
    "access_log": frozenset({"contract"}),
    "contract": frozenset(),
    "config": frozenset(),
    "logging_setup": frozenset(),
}
ALLOWED_INTERNAL["main"] = frozenset(ALLOWED_INTERNAL)

# 持ち主を限るライブラリ。接続する経路を LLM・MCP・認証の確認の 3 つに限る(CAA 6.2)。
LIBRARY_OWNERS: dict[str, frozenset[str]] = {
    "httpx2": frozenset({"llm", "mcp_client", "auth"}),
    "mcp": frozenset({"mcp_client"}),
    "httpx": frozenset(),
    "requests": frozenset(),
    "aiohttp": frozenset(),
    "urllib3": frozenset(),
    "socket": frozenset(),
    "loreley_api": frozenset(),
    "loreley_mcp": frozenset(),
    "loreley_indexer": frozenset(),
    "uvicorn": frozenset({"main"}),
    "fastapi": frozenset({"server"}),
    "anyio": frozenset({"server", "answer", "llm"}),
    "starlette": frozenset({"main", "server", "request_guard", "access_log"}),
}


def imported_names(source: str) -> list[str]:
    """import しているドット名。`from a import b` は `a.b` にする。"""
    names: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            # パッケージは平らなので、相対 import の起点は常にパッケージ直下。
            base = ".".join(filter(None, [PACKAGE if node.level else "", node.module]))
            names += [f"{base}.{alias.name}" for alias in node.names]
    return names


def violations_of(module: str, source: str) -> list[str]:
    if module not in ALLOWED_INTERNAL:
        return [f"{module}: unclassified module"]
    violations: list[str] = []
    for name in imported_names(source):
        top, _, rest = name.partition(".")
        if top == PACKAGE:
            target = rest.partition(".")[0]
            if target in ALLOWED_INTERNAL and target not in ALLOWED_INTERNAL[module]:
                violations.append(f"{module}: must not import {target}")
        elif top in LIBRARY_OWNERS and module not in LIBRARY_OWNERS[top]:
            violations.append(f"{module}: must not import {top}")
    return violations


def test_actual_sources_follow_the_dependency_rules() -> None:
    paths = list(PACKAGE_ROOT.rglob("*.py"))

    assert {"main", "server", "answer", "llm", "mcp_client"} <= {path.stem for path in paths}
    assert [
        violation
        for path in paths
        for violation in violations_of(
            path.relative_to(PACKAGE_ROOT).with_suffix("").as_posix(),
            path.read_text(encoding="utf-8"),
        )
    ] == []


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("server", "import httpx2"),
        ("answer", "from httpx2 import AsyncClient"),
        ("tools", "from mcp import Client"),
        ("llm", "from mcp.types import TextContent"),
        ("llm_errors", "from loreley_chat.contract import ErrorCode"),
        ("tools", "from . import answer"),
        ("main", "import loreley_api"),
        ("unknown", ""),
    ],
)
def test_the_checker_detects_a_violation(module: str, source: str) -> None:
    assert violations_of(module, source) != []


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("llm", "import httpx2"),
        ("mcp_client", "from mcp import Client"),
        ("server", "from loreley_chat import __version__"),
    ],
)
def test_the_checker_accepts_an_allowed_import(module: str, source: str) -> None:
    assert violations_of(module, source) == []
