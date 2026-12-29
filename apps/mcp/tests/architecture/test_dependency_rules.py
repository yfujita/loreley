"""依存の規則(MM 3 章)。AST で import 文を調べる(動的な import は検出できない)。"""

import ast
from pathlib import Path

import pytest

PACKAGE = "loreley_mcp"
PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "src" / PACKAGE

# モジュール → import してよい内部モジュール。`__init__`(版の定数)はどこからでもよい。
ALLOWED_INTERNAL: dict[str, frozenset[str]] = {
    "__init__": frozenset(),
    "server": frozenset({"tools", "descriptions", "limits", "search_api", "config", "bearer"}),
    "tools": frozenset({"results", "errors", "limits", "search_api", "bearer"}),
    "results": frozenset({"search_api"}),
    "errors": frozenset({"search_api"}),
    "limits": frozenset(),
    "bearer": frozenset(),
    "search_api": frozenset(),
    "access_log": frozenset(),
    "descriptions": frozenset(),
    "logging_setup": frozenset(),
    "config": frozenset(),
}
ALLOWED_INTERNAL["main"] = frozenset(ALLOWED_INTERNAL)

# 持ち主を限るライブラリ。`httpx2` を `search_api` だけにして、Search API 以外に接続する経路が
# できるのを防ぐ(MA 5.2)。
LIBRARY_OWNERS: dict[str, frozenset[str]] = {
    "httpx2": frozenset({"search_api"}),
    "httpx": frozenset(),
    "requests": frozenset(),
    "aiohttp": frozenset(),
    "urllib3": frozenset(),
    "loreley_api": frozenset(),
    "uvicorn": frozenset({"main"}),
    "mcp": frozenset({"server", "tools"}),
    "anyio": frozenset({"tools", "limits"}),
    "starlette": frozenset({"main", "server", "access_log", "bearer"}),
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

    assert {"main", "server", "config"} <= {path.stem for path in paths}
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
        ("tools", "from httpx2 import AsyncClient"),
        ("main", "def f():\n    import httpx2._client"),
        ("server", "import anyio"),
        ("search_api", "from loreley_mcp.config import McpConfig"),
        ("search_api", "from . import config"),
        ("access_log", "from .server import create_app"),
        ("config", "import loreley_mcp.server"),
        ("main", "import loreley_api"),
        ("unknown", ""),
    ],
)
def test_the_checker_detects_a_violation(module: str, source: str) -> None:
    assert violations_of(module, source) != []


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("search_api", "import httpx2"),
        ("server", "from loreley_mcp import __version__"),
        ("server", "from loreley_mcp.config import McpConfig"),
    ],
)
def test_the_checker_accepts_an_allowed_import(module: str, source: str) -> None:
    assert violations_of(module, source) == []
