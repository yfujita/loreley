"""依存ルールのテスト(D 6章 R1〜R6・R12)。

実際のソースツリー全体を検査するテストと、検査器自体が違反を検出できることを
合成ソースで確かめるテスト(正例・負例。ルールが空振りしていないことの確認)に分かれる。
"""

from pathlib import Path

import pytest

from tests.architecture.dependency_rules import (
    ADMIN_SUBMODULES,
    COMMON,
    EXTERNAL_LIBRARY_OWNERS,
    FEATURE_INFRASTRUCTURE_MODULES,
    FEATURE_PACKAGES,
    INFRASTRUCTURE_MODULES,
    OPENSEARCH,
    SEARCH_DIRECT_FILES,
    SEARCH_MODULES_WITHOUT_HTTP,
    SEARCH_SUBMODULES,
    build_allowed,
    dotted_name_of_file,
    find_cycles,
    find_violations,
    module_of,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "src" / "loreley_api"


def load_package_sources() -> dict[str, str]:
    return {
        path.relative_to(PACKAGE_ROOT).as_posix(): path.read_text(encoding="utf-8")
        for path in PACKAGE_ROOT.rglob("*.py")
    }


def violations_of(
    sources: dict[str, str], feature_packages: frozenset[str] = FEATURE_PACKAGES
) -> list[str]:
    return [str(v) for v in find_violations(sources, feature_packages)]


# --- 実際のソースツリー ---


def test_package_sources_are_found() -> None:
    sources = load_package_sources()
    assert {"main.py", "config.py", "server/app.py", "health/router.py", "admin/app.py"} <= set(
        sources
    )
    assert "common/http/middleware.py" in sources
    assert "admin/routers/request_input.py" in sources
    assert "search/criteria/search.py" in sources
    assert "infrastructure/opensearch/config.py" in sources


def test_actual_sources_follow_the_dependency_rules() -> None:
    violations = find_violations(load_package_sources())
    assert [str(v) for v in violations] == []


def test_actual_sources_have_no_import_cycles_between_modules() -> None:
    assert find_cycles(load_package_sources()) == []


def test_every_actual_file_is_classified() -> None:
    """未分類のファイルは違反になる。分類漏れがあれば、ここで名前が分かる。"""
    unclassified = [
        path for path in load_package_sources() if module_of(dotted_name_of_file(path)) is None
    ]
    assert unclassified == []


def test_health_admin_and_search_are_feature_packages() -> None:
    assert {"health", "admin", "search"} <= FEATURE_PACKAGES


def test_server_does_not_import_a_feature_package() -> None:
    """プランの受け入れ基準: `server` は `health` を import しない(R3)。"""
    server_sources = {
        path: source
        for path, source in load_package_sources().items()
        if path.startswith("server/")
    }
    assert "server/app.py" in server_sources
    assert violations_of(server_sources) == []
    assert build_allowed()["server"] == frozenset()


def test_common_is_a_leaf_in_the_rules() -> None:
    assert build_allowed()[COMMON] == frozenset()


def test_no_module_other_than_main_depends_on_config() -> None:
    importers = {module for module, allowed in build_allowed().items() if "config" in allowed}
    assert importers == {"main"}


def test_only_main_and_config_may_import_the_feature_packages() -> None:
    """`config` は、設定型を持つ `admin` の入口だけを import できる(`health` は不可)。"""
    importers = {
        module
        for module, allowed in build_allowed().items()
        if allowed & FEATURE_PACKAGES  # 機能パッケージを import できるモジュール
    }
    assert importers == {"main", "config"}
    assert build_allowed()["config"] & FEATURE_PACKAGES == {"admin"}


def test_the_allowed_table_is_fixed() -> None:
    """許可表の全辺。辺を足す・減らすときは、この期待値を意図して更新する(R1〜R6・R12・R-S3・R-S4)。"""
    infrastructure = set(INFRASTRUCTURE_MODULES)
    feature_infrastructure = set(FEATURE_INFRASTRUCTURE_MODULES)
    expected = {
        "main": {
            "config",
            "server",
            "identity",
            "health",
            "admin",
            "search",
            "auth",
            *infrastructure,
        },
        "config": {"admin", *infrastructure},
        "server": set(),
        "health": set(),
        "auth": {"identity"},
        "identity": {"infrastructure.auth_store"},
        "namespace": set(),
        "common": set(),
        "admin": {
            "admin.routers",
            "admin.services",
            "admin.schemas",
            "admin.base",
            "identity",
            *feature_infrastructure,
        },
        "admin.routers": {"admin.services", "admin.schemas", "admin.base", "identity"},
        "admin.services": {
            "admin.derivation",
            "admin.crawler_mapping",
            "admin.failures",
            "admin.schemas",
            "admin.base",
            "identity",
            *feature_infrastructure,
        },
        "admin.crawler_mapping": {"admin.base", "infrastructure.crawler_client"},
        "admin.failures": {"admin.base"},
        "admin.derivation": {"admin.base"},
        "admin.schemas": {"admin.base"},
        "admin.base": set(),
        "search": {
            "search.routers",
            "search.services",
            "search.schemas",
            "search.base",
            *feature_infrastructure,
        },
        "search.routers": {
            "search.services",
            "search.schemas",
            "search.criteria",
            "search.base",
        },
        "search.services": {
            "search.query",
            "search.derivation",
            "search.base",
            *feature_infrastructure,
        },
        "search.criteria": {"search.base"},
        "search.query": {"search.base"},
        "search.derivation": {"search.base"},
        "search.schemas": {"search.base"},
        "search.base": set(),
        "infrastructure.opensearch": set(),
        "infrastructure.crawler_client": set(),
        "infrastructure.probes": set(),
        "infrastructure.auth_store": set(),
    }
    assert {module: set(allowed) for module, allowed in build_allowed().items()} == expected


# --- 検査器の自己テスト(合成ソース) ---
#
# 制約: 検査は AST の import 文だけを見る。`importlib.import_module(...)` や `__import__(...)`
# などの動的な import、文字列から組み立てたモジュール名は検出できない。

# 合成の 2 つ目の機能パッケージ。ルールが `health` 固有の書き方でないことの確認。
TWO_FEATURES = frozenset({"health", "dummy"})


def test_any_module_may_import_common() -> None:
    sources = {
        "common/http/errors.py": "",
        "server/app.py": "from loreley_api.common.http import install_common_http",
        "health/router.py": "from loreley_api.common.http.errors import ApiError",
        "config.py": "from loreley_api.common import http",
        "dummy/router.py": "from ..common.http import errors",
    }
    assert violations_of(sources, TWO_FEATURES) == []


# 許可された経路(正例)。許可表の書き間違いで、必要な依存まで塞がないことの確認。
@pytest.mark.parametrize(
    ("path", "import_statement"),
    [
        ("main.py", "from loreley_api.config import load_settings"),
        ("main.py", "from loreley_api.server import create_app"),
        ("main.py", "from loreley_api.health import create_health_router"),
        ("main.py", "from loreley_api.dummy import create_dummy_router"),
        ("main.py", "from loreley_api.common.logging_setup import configure_logging"),
        ("server/app.py", "from loreley_api.server import app"),
        ("health/router.py", "from loreley_api.health import router"),
        ("dummy/router.py", "from loreley_api.dummy import schemas"),
    ],
)
def test_allowed_import_paths_have_no_violations(path: str, import_statement: str) -> None:
    sources = {
        "health/__init__.py": "",
        "dummy/__init__.py": "",
        "dummy/schemas.py": "",
        "server/__init__.py": "",
        "server/app.py": "",
        "health/router.py": "",
        "dummy/router.py": "",
        "common/logging_setup.py": "",
        "config.py": "",
    } | {path: import_statement}
    assert violations_of(sources, TWO_FEATURES) == []


def test_fastapi_and_starlette_are_not_restricted() -> None:
    """HTTP の枠組み(fastapi・starlette)は、どのモジュールも使ってよい。"""
    sources = {
        "common/http/middleware.py": "from starlette.requests import Request",
        "server/app.py": "from fastapi import FastAPI\nfrom starlette.types import Lifespan",
        "health/router.py": "from fastapi import APIRouter",
    }
    assert violations_of(sources) == []


def test_common_must_not_import_other_modules() -> None:  # R12
    sources = {
        "common/x.py": "from loreley_api.server import create_app",
        "server/__init__.py": "",
    }
    assert violations_of(sources) == [
        "common/x.py: common must not import server (imports 'server'; allowed: ['common'])"
    ]


@pytest.mark.parametrize(
    "importer",
    ["common/x.py", "server/app.py", "health/router.py"],
)
def test_nothing_but_main_may_import_config(importer: str) -> None:
    sources = {importer: "from loreley_api.config import Settings"}
    [violation] = violations_of(sources)
    assert violation.startswith(f"{importer}: ")
    assert "must not import config" in violation


def test_server_must_not_import_a_feature_package() -> None:  # R3
    sources = {
        "server/app.py": "from loreley_api.health import create_health_router",
        "health/__init__.py": "",
    }
    [violation] = violations_of(sources)
    assert violation.startswith("server/app.py: server must not import health")


def test_a_plain_import_statement_is_checked_too() -> None:
    sources = {
        "health/router.py": "import loreley_api.server.app",
        "server/app.py": "",
        "server/__init__.py": "",
    }
    [violation] = violations_of(sources)
    assert violation.startswith("health/router.py: health must not import server")


def test_a_feature_package_must_not_import_server() -> None:  # R1(下の層から上の層へ)
    sources = {
        "health/router.py": "from loreley_api.server import create_app",
        "server/__init__.py": "",
    }
    [violation] = violations_of(sources)
    assert violation.startswith("health/router.py: health must not import server")


def test_feature_packages_must_not_import_each_other() -> None:  # R2
    """2 つ目の機能(合成の `dummy`)を足すと、`health` との相互の import が違反になる。"""
    sources = {
        "health/router.py": "from loreley_api.dummy import create_dummy_router",
        "dummy/router.py": "from loreley_api.health import create_health_router",
        "health/__init__.py": "",
        "dummy/__init__.py": "",
    }
    violations = violations_of(sources, TWO_FEATURES)
    assert len(violations) == 2
    assert "dummy/router.py: dummy must not import health" in violations[0]
    assert "health/router.py: health must not import dummy" in violations[1]


def test_a_feature_package_is_unclassified_until_it_is_added_to_the_rules() -> None:
    """`FEATURE_PACKAGES` に足さない機能のディレクトリは、ルールの更新を促す違反になる。"""
    sources = {"dummy/router.py": ""}
    assert violations_of(sources) == [
        "dummy/router.py: unclassified file (update dependency rules)"
    ]


def test_importing_an_unclassified_module_is_a_violation() -> None:
    sources = {"main.py": "from loreley_api.unknown import x"}
    assert violations_of(sources) == ["main.py: imports unclassified module 'unknown'"]


def test_relative_imports_are_checked() -> None:
    sources = {
        "health/router.py": "from .. import server",
        "server/__init__.py": "",
    }
    [violation] = violations_of(sources)
    assert violation.startswith("health/router.py: health must not import server")


def test_imports_inside_functions_and_type_checking_blocks_are_checked() -> None:
    sources = {
        "health/router.py": (
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            "    from loreley_api.server import SubAppMount\n"
            "def f():\n"
            "    from loreley_api.server import create_app\n"
        ),
        "server/__init__.py": "",
    }
    assert len(violations_of(sources)) == 2


@pytest.mark.parametrize(
    "statement",
    [
        "import requests",
        "import httpx",
        "import httpx2",
        "from httpx2 import Client",
        "import aiohttp",
    ],
)
@pytest.mark.parametrize(
    "path",
    ["main.py", "server/app.py", "health/router.py", "common/x.py", "infrastructure/probes/x.py"],
)
def test_nobody_may_import_a_library_that_has_no_owner(path: str, statement: str) -> None:
    [violation] = violations_of({path: statement})
    assert violation.startswith(f"{path}: ")
    assert "must not import" in violation
    assert "no module" in violation


# R5: 所有者の割り当て(正例と負例)
@pytest.mark.parametrize(
    ("path", "statement"),
    [
        ("infrastructure/opensearch/readonly_client.py", "from opensearchpy import OpenSearch"),
        ("infrastructure/opensearch/x.py", "import opensearchpy"),
        ("infrastructure/crawler_client/http_client.py", "import urllib3"),
        ("infrastructure/crawler_client/http_client.py", "from urllib3 import PoolManager"),
        ("infrastructure/probes/http_probe.py", "from urllib3 import PoolManager, Timeout"),
        ("infrastructure/crawler_client/classification.py", "from urllib3.exceptions import X"),
        ("common/concurrency.py", "import anyio"),
        ("common/concurrency.py", "from anyio import to_thread"),
        ("infrastructure/auth_store/writer.py", "from opensearchpy import OpenSearch"),
        ("identity/passwords.py", "import argon2"),
        ("identity/passwords.py", "from argon2.exceptions import VerifyMismatchError"),
        # `urllib3.exceptions` の型だけは、OpenSearch の例外の分類の 2 ファイルが import できる。
        ("infrastructure/opensearch/failure.py", "from urllib3.exceptions import HTTPError"),
        ("infrastructure/opensearch/failure.py", "from urllib3 import exceptions"),
        ("infrastructure/opensearch/failure.py", "import urllib3.exceptions"),
        ("infrastructure/opensearch/health_probe.py", "from urllib3.exceptions import HTTPError"),
        # EP-15 の中継の層は、`urllib3` の本体をファイル単位で import できる。
        ("infrastructure/opensearch/request_relay.py", "import urllib3"),
        ("infrastructure/opensearch/request_relay.py", "from urllib3 import PoolManager, Timeout"),
    ],
)
def test_the_owner_of_an_external_library_may_import_it(path: str, statement: str) -> None:
    assert violations_of({path: statement}) == []


@pytest.mark.parametrize(
    ("path", "statement", "library"),
    [
        ("main.py", "import opensearchpy", "opensearchpy"),
        ("identity/x.py", "import opensearchpy", "opensearchpy"),
        ("auth/x.py", "import argon2", "argon2"),
        ("main.py", "from argon2 import PasswordHasher", "argon2"),
        ("admin/services/x.py", "from opensearchpy import OpenSearch", "opensearchpy"),
        ("infrastructure/crawler_client/x.py", "import opensearchpy", "opensearchpy"),
        ("infrastructure/probes/x.py", "from opensearchpy import OpenSearch", "opensearchpy"),
        ("main.py", "from urllib3 import PoolManager", "urllib3"),
        ("admin/services/x.py", "import urllib3", "urllib3"),
        ("infrastructure/opensearch/x.py", "import urllib3", "urllib3"),
        (
            "infrastructure/opensearch/x.py",
            "from urllib3.exceptions import X",
            "urllib3.exceptions",
        ),
        ("health/router.py", "from urllib3.exceptions import HTTPError", "urllib3.exceptions"),
        # 例外の 2 ファイルでも、`PoolManager` などは import できない。
        ("infrastructure/opensearch/failure.py", "import urllib3", "urllib3"),
        ("infrastructure/opensearch/failure.py", "from urllib3 import PoolManager", "urllib3"),
        ("infrastructure/opensearch/health_probe.py", "from urllib3.util import Retry", "urllib3"),
        # `request_relay.py` だけが `urllib3` の本体を import できる。`infrastructure.opensearch` の
        # 他のファイルは、既存のものも含めて拒否される。
        ("infrastructure/opensearch/readonly_client.py", "import urllib3", "urllib3"),
        ("infrastructure/opensearch/connection.py", "from urllib3 import PoolManager", "urllib3"),
        ("infrastructure/opensearch/ports.py", "import urllib3", "urllib3"),
        ("infrastructure/opensearch/search_index_reader.py", "import urllib3", "urllib3"),
        ("infrastructure/opensearch/request_relay_helper.py", "import urllib3", "urllib3"),
        ("infrastructure/opensearch/sub/request_relay.py", "import urllib3", "urllib3"),
        # 最長一致: `urllib3.exceptions` の所有者は別(2 ファイル)で、`request_relay.py` は含まない。
        (
            "infrastructure/opensearch/request_relay.py",
            "from urllib3.exceptions import HTTPError",
            "urllib3.exceptions",
        ),
        # `urllib3` の本体の許可は、他のモジュールの同名のファイルには広がらない。
        ("admin/services/request_relay.py", "import urllib3", "urllib3"),
        ("common/request_relay.py", "import urllib3", "urllib3"),
        # `anyio` は `common/concurrency.py` だけ(`common` 全体ではない)。
        ("common/x.py", "import anyio", "anyio"),
        ("server/app.py", "from anyio import to_thread", "anyio"),
        ("infrastructure/probes/x.py", "import anyio", "anyio"),
        ("main.py", "import anyio", "anyio"),
    ],
)
def test_a_non_owner_must_not_import_an_external_library(
    path: str, statement: str, library: str
) -> None:  # R5
    [violation] = violations_of({path: statement})
    assert violation.startswith(f"{path}: ")
    assert f"must not import {library} " in violation


def test_every_external_library_owner_is_a_known_module_or_file() -> None:
    sources = load_package_sources()
    for library, owners in EXTERNAL_LIBRARY_OWNERS.items():
        assert owners.modules <= set(build_allowed()) | {COMMON}, library
        for owner_file in owners.files:
            assert module_of(dotted_name_of_file(owner_file)) is not None, owner_file
            assert owner_file in sources, owner_file  # 実在する(名前の変更で許可が空振りしない)
    assert "common/concurrency.py" in sources


def test_urllib3_is_allowed_in_the_opensearch_module_only_for_the_request_relay_file() -> (
    None
):  # R5
    owners = EXTERNAL_LIBRARY_OWNERS["urllib3"]

    assert owners.files == {"infrastructure/opensearch/request_relay.py"}
    assert OPENSEARCH not in owners.modules  # モジュール単位では許さない
    assert EXTERNAL_LIBRARY_OWNERS["urllib3.exceptions"].files == {
        "infrastructure/opensearch/failure.py",
        "infrastructure/opensearch/health_probe.py",
    }


@pytest.mark.parametrize("library", ["fastapi", "starlette"])
@pytest.mark.parametrize("module", INFRASTRUCTURE_MODULES)
def test_infrastructure_must_not_import_the_http_framework(module: str, library: str) -> None:  # R5
    path = f"{module.replace('.', '/')}/x.py"
    for statement in (f"import {library}", f"from {library}.responses import JSONResponse"):
        [violation] = violations_of({path: statement})
        assert violation == f"{path}: {module} must not import {library} (HTTP framework)"


@pytest.mark.parametrize(
    "statement",
    [
        "from loreley_api.common.http import install_common_http",
        "from loreley_api.common.http.errors import ApiError",
        "import loreley_api.common.http.handlers",
        "from loreley_api.common import http",
        "from ...common import http",
    ],
)
def test_infrastructure_must_not_import_common_http(statement: str) -> None:  # R12
    sources = {
        "infrastructure/opensearch/x.py": statement,
        "common/http/__init__.py": "",
    }
    [violation] = violations_of(sources)
    assert violation.startswith(
        "infrastructure/opensearch/x.py: infrastructure.opensearch must not"
    )
    assert "common.http" in violation


@pytest.mark.parametrize(
    "statement",
    [
        "from loreley_api.common.results import Ok, Failed",
        "from loreley_api.common import results",
        "from loreley_api.common.probe_outcome import ProbeOutcome",
    ],
)
def test_infrastructure_may_import_the_other_common_parts(statement: str) -> None:
    sources = {
        "infrastructure/opensearch/x.py": statement,
        "common/http/__init__.py": "",
        "common/results.py": "",
    }
    assert violations_of(sources) == []


@pytest.mark.parametrize("importer", INFRASTRUCTURE_MODULES)
def test_infrastructure_modules_must_not_import_each_other(importer: str) -> None:  # R6
    for other in INFRASTRUCTURE_MODULES:
        if other == importer:
            continue
        path = f"{importer.replace('.', '/')}/x.py"
        sources = {
            path: f"from loreley_api.{other} import y",
            f"{other.replace('.', '/')}/y.py": "",
        }
        [violation] = violations_of(sources)
        assert violation.startswith(f"{path}: {importer} must not import {other}")


@pytest.mark.parametrize("importer", INFRASTRUCTURE_MODULES)
@pytest.mark.parametrize(
    "statement",
    [
        "from loreley_api.admin.base import codes",
        "from loreley_api.admin import AdminSettings",
        "from loreley_api.server import create_app",
        "from loreley_api.health import create_health_router",
        "from loreley_api.config import ApiConfig",
    ],
)
def test_infrastructure_must_not_import_upper_layers(importer: str, statement: str) -> None:  # R1
    path = f"{importer.replace('.', '/')}/x.py"
    sources = {path: statement, "admin/__init__.py": "", "admin/base/__init__.py": ""}
    [violation] = violations_of(sources)
    assert violation.startswith(f"{path}: {importer} must not import ")


# R4: admin の内部は一方向
@pytest.mark.parametrize(
    ("importer", "imported"),
    [
        ("admin/routers/x.py", "infrastructure.opensearch"),
        ("admin/routers/x.py", "infrastructure.crawler_client"),
        ("admin/routers/x.py", "admin.derivation"),
        ("admin/routers/x.py", "admin.crawler_mapping"),
        ("admin/routers/x.py", "admin.failures"),
        ("admin/routers/x.py", "admin"),  # 直下(`dependencies.py` など)への逆向きの依存
        ("admin/services/x.py", "admin.routers"),
        ("admin/services/x.py", "admin"),
        ("admin/derivation/x.py", "admin.schemas"),
        ("admin/derivation/x.py", "admin.services"),
        ("admin/derivation/x.py", "infrastructure.opensearch"),
        ("admin/derivation/x.py", "admin.failures"),
        ("admin/schemas/x.py", "admin.derivation"),
        ("admin/schemas/x.py", "admin.services"),
        ("admin/failures/x.py", "admin.schemas"),
        ("admin/failures/x.py", "admin.derivation"),
        ("admin/crawler_mapping/x.py", "infrastructure.opensearch"),
        ("admin/crawler_mapping/x.py", "infrastructure.probes"),
        ("admin/crawler_mapping/x.py", "admin.schemas"),
        ("admin/base/x.py", "admin.schemas"),
        ("admin/base/x.py", "admin.failures"),
        ("admin/base/x.py", "infrastructure.opensearch"),
    ],
)
def test_admin_internal_dependencies_run_in_one_direction(importer: str, imported: str) -> None:
    importer_module = module_of(dotted_name_of_file(importer))
    sources = {importer: f"import loreley_api.{imported}"}
    [violation] = violations_of(sources)
    assert violation.startswith(f"{importer}: {importer_module} must not import ")


@pytest.mark.parametrize(
    ("importer", "imported"),
    [
        ("admin/app.py", "admin.routers"),
        ("admin/app.py", "admin.base"),
        ("admin/dependencies.py", "admin.services"),
        ("admin/dependencies.py", "infrastructure.opensearch"),
        ("admin/routers/x.py", "admin.services"),
        ("admin/routers/x.py", "admin.schemas"),
        ("admin/routers/x.py", "admin.base"),
        ("admin/services/x.py", "admin.derivation"),
        ("admin/services/x.py", "admin.crawler_mapping"),
        ("admin/services/x.py", "admin.failures"),
        ("admin/services/x.py", "infrastructure.opensearch"),
        ("admin/services/x.py", "infrastructure.crawler_client"),
        ("admin/services/x.py", "infrastructure.probes"),
        ("admin/crawler_mapping/x.py", "admin.base"),
        ("admin/crawler_mapping/x.py", "infrastructure.crawler_client"),
        ("admin/failures/x.py", "admin.base"),
        ("admin/derivation/x.py", "admin.base"),
        ("admin/schemas/x.py", "admin.base"),
        ("admin/base/x.py", "common.http.errors"),
        ("admin/routers/x.py", "common.http.body"),
        ("config.py", "admin"),
        ("config.py", "infrastructure.opensearch"),
        ("main.py", "admin"),
        ("main.py", "infrastructure.crawler_client"),
    ],
)
def test_admin_allowed_dependencies_have_no_violations(importer: str, imported: str) -> None:
    sources = {
        importer: f"import loreley_api.{imported}",
        "admin/__init__.py": "",
        "infrastructure/__init__.py": "",
    }
    assert violations_of(sources) == []


def test_other_modules_must_not_import_the_admin_internals() -> None:  # R2・R3
    for importer in ("server/app.py", "health/router.py", "common/x.py", "main.py"):
        sources = {importer: "from loreley_api.admin.routers import create_admin_router"}
        [violation] = violations_of(sources)
        if importer == "main.py":
            assert "main must not import admin.routers" in violation
        else:
            assert f"{importer}: " in violation
            assert "must not import admin.routers" in violation


def test_admin_files_are_classified_by_their_place() -> None:
    assert module_of("admin") == "admin"
    assert module_of("admin.app") == "admin"
    assert module_of("admin.dependencies") == "admin"
    assert module_of("admin.settings") == "admin"
    assert module_of("admin.openapi_export") == "admin"
    for name in ADMIN_SUBMODULES:
        assert module_of(f"admin.{name}") == f"admin.{name}"
        assert module_of(f"admin.{name}.deep.module") == f"admin.{name}"
    # 未知のファイル・ディレクトリは、ルールの更新を促すため分類しない。
    assert module_of("admin.unknown") is None
    assert module_of("admin.unknown.x") is None
    assert module_of("admin.app.x") is None


def test_infrastructure_files_are_classified_by_their_place() -> None:
    assert module_of("infrastructure") == "namespace"
    for module in INFRASTRUCTURE_MODULES:
        assert module_of(f"{module}.x.y") == module
    assert module_of("infrastructure.unknown") is None


def test_an_unclassified_admin_or_infrastructure_file_is_a_violation() -> None:
    sources = {"admin/unknown/x.py": "", "infrastructure/unknown/x.py": ""}
    assert violations_of(sources) == [
        "admin/unknown/x.py: unclassified file (update dependency rules)",
        "infrastructure/unknown/x.py: unclassified file (update dependency rules)",
    ]


def test_a_cycle_inside_admin_is_detected() -> None:
    sources = {
        "admin/routers/a.py": "from loreley_api.admin.services import y",
        "admin/services/b.py": "from loreley_api.admin.routers import x",
        "admin/routers/__init__.py": "",
        "admin/services/__init__.py": "",
    }
    assert find_cycles(sources) == [["admin.routers", "admin.services", "admin.routers"]]


def test_a_cycle_between_modules_is_detected() -> None:
    sources = {
        "server/a.py": "from loreley_api.health import x",
        "health/b.py": "from loreley_api.server import y",
        "health/__init__.py": "",
        "server/__init__.py": "",
    }
    assert find_cycles(sources) == [["health", "server", "health"]]


def test_modules_without_cycles_are_not_reported() -> None:
    sources = {
        "main.py": "from loreley_api.server import create_app\nfrom loreley_api.health import x",
        "server/app.py": "from loreley_api.common import http",
        "health/router.py": "from loreley_api.common import http",
        "common/__init__.py": "",
        "server/__init__.py": "",
        "health/__init__.py": "",
    }
    assert find_cycles(sources) == []


# --- search(R-S1〜R-S4。SD' 6章) ---


def test_search_files_are_classified_by_their_place() -> None:
    assert module_of("search") == "search"
    assert module_of("search.app") == "search"
    assert module_of("search.dependencies") == "search"
    assert module_of("search.openapi_export") == "search"
    for name in SEARCH_SUBMODULES:
        assert module_of(f"search.{name}") == f"search.{name}"
        assert module_of(f"search.{name}.deep.module") == f"search.{name}"
    # 未知のファイル・ディレクトリは、ルールの更新を促すため分類しない。
    assert module_of("search.unknown") is None
    assert module_of("search.unknown.x") is None
    assert module_of("search.app.x") is None
    # 分類できる直下のファイルは、入口の 3 つだけ(`admin` の `settings` は持たない)。
    assert {"app", "dependencies", "openapi_export"} == SEARCH_DIRECT_FILES
    assert module_of("search.settings") is None


def test_search_is_unclassified_until_it_is_a_feature_package() -> None:
    """`FEATURE_PACKAGES` に含めない設定では、`search` のファイルは分類されない(`admin` と同じ)。"""
    assert module_of("search.base", frozenset({"health", "admin"})) is None


def test_an_unclassified_search_file_is_a_violation() -> None:
    sources = {"search/unknown/x.py": "", "search/settings.py": ""}
    assert violations_of(sources) == [
        "search/settings.py: unclassified file (update dependency rules)",
        "search/unknown/x.py: unclassified file (update dependency rules)",
    ]


def test_the_http_free_search_modules_are_the_five_modules_of_r_s1() -> None:
    assert {
        "search.base",
        "search.criteria",
        "search.query",
        "search.derivation",
        "search.services",
    } == SEARCH_MODULES_WITHOUT_HTTP


# R-S3: search の内部は一方向
@pytest.mark.parametrize(
    ("importer", "imported"),
    [
        ("search/routers/x.py", "infrastructure.opensearch"),
        ("search/routers/x.py", "search.derivation"),
        ("search/routers/x.py", "search.query"),
        ("search/routers/x.py", "search"),  # 直下(`dependencies.py` など)への逆向きの依存
        ("search/services/x.py", "search.routers"),
        ("search/services/x.py", "search.schemas"),
        # `criteria` を import するのは routers だけ(services は検証済みの型を受ける)。
        ("search/services/x.py", "search.criteria"),
        ("search/services/x.py", "search"),
        ("search/criteria/x.py", "search.query"),
        ("search/criteria/x.py", "search.derivation"),
        ("search/criteria/x.py", "search.services"),
        ("search/criteria/x.py", "infrastructure.opensearch"),
        ("search/query/x.py", "search.criteria"),
        ("search/query/x.py", "search.derivation"),
        ("search/query/x.py", "infrastructure.opensearch"),
        ("search/derivation/x.py", "search.query"),
        ("search/derivation/x.py", "search.criteria"),
        ("search/derivation/x.py", "search.schemas"),
        ("search/derivation/x.py", "infrastructure.opensearch"),
        ("search/schemas/x.py", "search.derivation"),
        ("search/schemas/x.py", "search.services"),
        ("search/base/x.py", "search.criteria"),
        ("search/base/x.py", "search.schemas"),
        ("search/base/x.py", "infrastructure.opensearch"),
    ],
)
def test_search_internal_dependencies_run_in_one_direction(importer: str, imported: str) -> None:
    importer_module = module_of(dotted_name_of_file(importer))
    sources = {importer: f"import loreley_api.{imported}"}
    [violation] = violations_of(sources)
    assert violation.startswith(f"{importer}: {importer_module} must not import ")


@pytest.mark.parametrize(
    ("importer", "imported"),
    [
        ("search/app.py", "search.routers"),
        ("search/app.py", "search.base"),
        ("search/dependencies.py", "search.services"),
        ("search/dependencies.py", "infrastructure.opensearch"),
        ("search/openapi_export.py", "search.schemas"),
        ("search/routers/x.py", "search.services"),
        ("search/routers/x.py", "search.schemas"),
        ("search/routers/x.py", "search.criteria"),
        ("search/routers/x.py", "search.base"),
        ("search/services/x.py", "search.query"),
        ("search/services/x.py", "search.derivation"),
        ("search/services/x.py", "search.base"),
        ("search/services/x.py", "infrastructure.opensearch"),
        ("search/criteria/x.py", "search.base"),
        ("search/query/x.py", "search.base"),
        ("search/derivation/x.py", "search.base"),
        ("search/schemas/x.py", "search.base"),
        ("search/base/x.py", "common.results"),
        ("search/derivation/x.py", "common.timestamps"),
        ("search/routers/x.py", "common.http.errors"),
        ("main.py", "search"),
    ],
)
def test_search_allowed_dependencies_have_no_violations(importer: str, imported: str) -> None:
    sources = {
        importer: f"import loreley_api.{imported}",
        "search/__init__.py": "",
        "infrastructure/__init__.py": "",
    }
    assert violations_of(sources) == []


def test_other_modules_must_not_import_the_search_internals() -> None:  # R-S4
    for importer in ("server/app.py", "health/router.py", "common/x.py", "main.py", "config.py"):
        sources = {importer: "from loreley_api.search.routers import create_search_router"}
        [violation] = violations_of(sources)
        assert f"{importer}: " in violation
        assert "must not import search.routers" in violation


def test_config_must_not_import_search() -> None:
    """設定型を持つのは `admin` だけ(SD' 4.1。`search` 専用の設定型は作らない)。"""
    [violation] = violations_of({"config.py": "from loreley_api.search import SearchSettings"})
    assert violation.startswith("config.py: config must not import search")


# R-S4: admin と search は互いに import しない
@pytest.mark.parametrize(
    ("importer", "imported"),
    [
        ("admin/app.py", "search"),
        ("admin/services/x.py", "search.services"),
        ("admin/derivation/x.py", "search.derivation"),
        ("admin/base/x.py", "search.base"),
        ("search/app.py", "admin"),
        ("search/services/x.py", "admin.services"),
        ("search/derivation/x.py", "admin.derivation"),
        ("search/base/x.py", "admin.base"),
    ],
)
def test_admin_and_search_must_not_import_each_other(importer: str, imported: str) -> None:
    sources = {importer: f"import loreley_api.{imported}"}
    [violation] = violations_of(sources)
    importer_module = module_of(dotted_name_of_file(importer))
    imported_module = module_of(imported)
    assert violation.startswith(f"{importer}: {importer_module} must not import {imported_module}")


def test_a_mutual_import_between_admin_and_search_is_two_violations() -> None:
    sources = {
        "admin/app.py": "from loreley_api.search import create_search_app",
        "search/app.py": "from loreley_api.admin import create_admin_app",
        "admin/__init__.py": "",
        "search/__init__.py": "",
    }
    violations = violations_of(sources)
    assert len(violations) == 2
    assert violations[0].startswith("admin/app.py: admin must not import search")
    assert violations[1].startswith("search/app.py: search must not import admin")
    assert find_cycles(sources) == [["admin", "search", "admin"]]


def test_a_cycle_inside_search_is_detected() -> None:
    sources = {
        "search/routers/a.py": "from loreley_api.search.services import y",
        "search/services/b.py": "from loreley_api.search.routers import x",
        "search/routers/__init__.py": "",
        "search/services/__init__.py": "",
    }
    assert find_cycles(sources) == [["search.routers", "search.services", "search.routers"]]


# R-S1: HTTP に依存しない 5 モジュールは、`common.http`・`fastapi`・`starlette` を import しない
@pytest.mark.parametrize("module", sorted(SEARCH_MODULES_WITHOUT_HTTP))
@pytest.mark.parametrize(
    "statement",
    [
        "from loreley_api.common.http import install_common_http",
        "from loreley_api.common.http.errors import ApiError",
        "import loreley_api.common.http.handlers",
        "from loreley_api.common import http",
        "from ...common import http",
    ],
)
def test_the_http_free_search_modules_must_not_import_common_http(
    module: str, statement: str
) -> None:
    path = f"{module.replace('.', '/')}/x.py"
    sources = {path: statement, "common/http/__init__.py": ""}
    [violation] = violations_of(sources)
    assert violation.startswith(f"{path}: {module} must not import common.http ")
    assert "fastapi and starlette" in violation


def test_search_services_must_not_import_common_http() -> None:
    """プランの受け入れ基準: `search.services` → `common.http` は違反になる(R-S1)。"""
    sources = {"search/services/document_search.py": "from loreley_api.common.http import errors"}
    [violation] = violations_of(sources)
    assert violation.startswith(
        "search/services/document_search.py: search.services must not import common.http"
    )


@pytest.mark.parametrize("library", ["fastapi", "starlette"])
@pytest.mark.parametrize("module", sorted(SEARCH_MODULES_WITHOUT_HTTP))
def test_the_http_free_search_modules_must_not_import_the_http_framework(
    module: str, library: str
) -> None:
    path = f"{module.replace('.', '/')}/x.py"
    for statement in (f"import {library}", f"from {library}.responses import JSONResponse"):
        [violation] = violations_of({path: statement})
        assert violation == f"{path}: {module} must not import {library} (HTTP framework)"


@pytest.mark.parametrize(
    "path",
    [
        "search/routers/x.py",
        "search/schemas/x.py",
        "search/app.py",
        "search/dependencies.py",
        "search/openapi_export.py",
    ],
)
def test_the_http_layers_of_search_may_import_the_http_framework(path: str) -> None:
    sources = {
        path: (
            "from fastapi import APIRouter\n"
            "from starlette.requests import Request\n"
            "from loreley_api.common.http.errors import ApiError\n"
        ),
        "common/http/__init__.py": "",
        "common/http/errors.py": "",
    }
    assert violations_of(sources) == []


@pytest.mark.parametrize(
    "statement",
    [
        "from loreley_api.common.results import Ok, Failed",
        "from loreley_api.common import timestamps",
        "import unicodedata",
        "import re",
    ],
)
def test_the_http_free_search_modules_may_import_the_other_common_parts(statement: str) -> None:
    sources = {
        "search/services/x.py": statement,
        "common/http/__init__.py": "",
        "common/results.py": "",
        "common/timestamps.py": "",
    }
    assert violations_of(sources) == []


# --- 認証・認可(`identity`・`auth`・`infrastructure.auth_store`) ---


@pytest.mark.parametrize(
    ("path", "statement"),
    [
        ("identity/x.py", "from loreley_api.infrastructure.auth_store import AuthStore"),
        ("auth/x.py", "from loreley_api.identity import Authenticator"),
        ("admin/routers/x.py", "from loreley_api.identity import UserAdminService"),
        ("admin/services/x.py", "from loreley_api.identity import UserAdminService"),
    ],
)
def test_the_shared_identity_is_reachable_from_the_features(path: str, statement: str) -> None:
    sources = {path: statement, "identity/__init__.py": "", **AUTH_STORE_PACKAGE}

    assert violations_of(sources) == []


@pytest.mark.parametrize(
    ("path", "statement"),
    [
        ("search/services/x.py", "from loreley_api.identity import Authenticator"),
        ("admin/services/x.py", "from loreley_api.infrastructure.auth_store import AuthStore"),
        ("auth/x.py", "from loreley_api.infrastructure.auth_store import AuthStore"),
        ("search/services/x.py", "from loreley_api.infrastructure.auth_store import AuthStore"),
        ("auth/x.py", "from loreley_api.admin import AdminSettings"),
        ("identity/x.py", "from loreley_api.config import ApiConfig"),
        ("identity/x.py", "from loreley_api.common.http.errors import ApiError"),
    ],
)
def test_the_auth_store_and_identity_are_not_reachable_from_elsewhere(
    path: str, statement: str
) -> None:
    sources = {
        path: statement,
        "identity/__init__.py": "",
        "admin/__init__.py": "",
        "common/http/__init__.py": "",
        **AUTH_STORE_PACKAGE,
    }
    [violation] = violations_of(sources)
    assert violation.startswith(f"{path}: ")


@pytest.mark.parametrize("library", ["fastapi", "starlette"])
def test_identity_must_not_import_the_http_framework(library: str) -> None:
    [violation] = violations_of({"identity/x.py": f"import {library}"})

    assert violation == f"identity/x.py: identity must not import {library} (HTTP framework)"


AUTH_STORE_PACKAGE = {"infrastructure/auth_store/__init__.py": ""}
