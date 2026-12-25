import logging
from collections.abc import Iterator

import pytest

from loreley_mcp.config import McpConfig
from loreley_mcp.logging_setup import RESTRICTED_LOGGER_NAMES


@pytest.fixture
def config() -> McpConfig:
    return McpConfig(
        host="127.0.0.1",
        port=8003,
        log_level="INFO",
        search_api_url="http://search-api.invalid:8080",
        allowed_origins=(),
        allowed_hosts=(),
    )


@pytest.fixture
def restore_logging() -> Iterator[None]:
    """`configure_logging` が変えるロガーの状態を、テストの後に戻す。"""
    loggers = [logging.getLogger()] + [logging.getLogger(n) for n in RESTRICTED_LOGGER_NAMES]
    states = [(logger, logger.level, logger.handlers[:]) for logger in loggers]
    yield
    for logger, level, handlers in states:
        logger.setLevel(level)
        logger.handlers[:] = handlers
