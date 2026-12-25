import logging
from collections.abc import Iterator

import pytest

from loreley_chat.logging_setup import RESTRICTED_LOGGER_NAMES


@pytest.fixture
def restore_logging() -> Iterator[None]:
    """`configure_logging` が変えるロガーの状態を、テストの後に戻す。"""
    loggers = [logging.getLogger()] + [logging.getLogger(n) for n in RESTRICTED_LOGGER_NAMES]
    states = [(logger, logger.level, logger.handlers[:]) for logger in loggers]
    yield
    for logger, level, handlers in states:
        logger.setLevel(level)
        logger.handlers[:] = handlers
