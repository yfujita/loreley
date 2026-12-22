import io
import logging

import pytest

from loreley_mcp.logging_setup import RESTRICTED_LOGGER_NAMES, configure_logging

pytestmark = pytest.mark.usefixtures("restore_logging")


def test_the_restricted_loggers() -> None:
    assert set(RESTRICTED_LOGGER_NAMES) == {
        "httpx2",
        "httpcore2",
        "uvicorn.access",
        "mcp",
        "sse_starlette",
    }


@pytest.mark.parametrize("name", RESTRICTED_LOGGER_NAMES)
def test_a_restricted_logger_is_held_at_error_even_with_debug(name: str) -> None:
    stream = io.StringIO()
    configure_logging(level="DEBUG", stream=stream)

    logger = logging.getLogger(f"{name}.child")
    logger.warning("SENTINEL-WARNING")
    logger.error("POSITIVE-CONTROL")

    assert "SENTINEL" not in stream.getvalue()
    assert "POSITIVE-CONTROL" in stream.getvalue()


def test_other_loggers_follow_the_level() -> None:
    stream = io.StringIO()
    configure_logging(level="WARNING", stream=stream)

    logging.getLogger("app").info("hidden")
    logging.getLogger("app").warning("shown")

    assert stream.getvalue().rstrip("\n").endswith(" WARNING app shown")
    assert "hidden" not in stream.getvalue()
