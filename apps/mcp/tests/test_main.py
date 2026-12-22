from typing import Any

import pytest
import uvicorn

from loreley_mcp.access_log import AccessLogMiddleware
from loreley_mcp.config import ConfigError
from loreley_mcp.main import main

pytestmark = pytest.mark.usefixtures("restore_logging")


@pytest.fixture
def uvicorn_runs(monkeypatch: pytest.MonkeyPatch) -> list[tuple[object, dict[str, Any]]]:
    runs: list[tuple[object, dict[str, Any]]] = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: runs.append((app, options)))
    return runs


def test_main_starts_uvicorn_with_the_access_log_layer_outermost(
    monkeypatch: pytest.MonkeyPatch, uvicorn_runs: list[tuple[object, dict[str, Any]]]
) -> None:
    monkeypatch.setenv("LORELEY_MCP_SEARCH_API_URL", "http://api:8080")
    monkeypatch.delenv("LORELEY_MCP_HOST", raising=False)
    monkeypatch.delenv("LORELEY_MCP_PORT", raising=False)

    main()

    [(app, options)] = uvicorn_runs
    assert isinstance(app, AccessLogMiddleware)
    assert options == {
        "host": "127.0.0.1",
        "port": 8003,
        "log_config": None,
        "access_log": False,
        "timeout_graceful_shutdown": 10,
    }


def test_main_does_not_start_with_an_invalid_setting(
    monkeypatch: pytest.MonkeyPatch, uvicorn_runs: list[tuple[object, dict[str, Any]]]
) -> None:
    monkeypatch.setenv("LORELEY_MCP_SEARCH_API_URL", "ftp://api")

    with pytest.raises(ConfigError):
        main()

    assert uvicorn_runs == []
