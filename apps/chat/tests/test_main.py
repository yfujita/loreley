import tomllib
from pathlib import Path

import pytest

from loreley_chat import __version__, main
from tests.support import API_KEY, chat_config, llm_settings


def test_the_server_is_started_with_the_configured_address(
    monkeypatch: pytest.MonkeyPatch, restore_logging: None
) -> None:
    started: dict[str, object] = {}
    configured: dict[str, object] = {}
    monkeypatch.setattr(main, "load_config", lambda: chat_config(llm_settings()))
    monkeypatch.setattr(main, "configure_logging", lambda **options: configured.update(options))
    monkeypatch.setattr(main.uvicorn, "run", lambda app, **options: started.update(options))

    main.main()

    assert (started["host"], started["port"]) == ("127.0.0.1", 8004)
    assert started["timeout_graceful_shutdown"] == 10
    assert started["access_log"] is False
    assert configured == {"level": "INFO", "secret": API_KEY}


def test_the_version_matches_pyproject() -> None:
    pyproject = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())

    assert pyproject["project"]["version"] == __version__
