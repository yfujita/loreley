"""ログの行の識別子(module 4.11。`log_context`・`ContextLogger`)。"""

import logging
import threading

import pytest

from loreley_crawler.common.log_context import ContextLogger, log_context

LOGGER_NAME = "tests.log_context"
logger = ContextLogger(logging.getLogger(LOGGER_NAME))


@pytest.fixture(autouse=True)
def capture_all_levels(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)


def test_a_message_is_unchanged_without_fields(caplog: pytest.LogCaptureFixture) -> None:
    logger.info("plain %s", "value")

    [record] = caplog.records
    assert record.msg == "plain %s"
    assert record.args == ("value",)


def test_fields_are_put_in_front_in_the_order_they_were_set(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with log_context(job_id="J", source_id="S"), log_context(stage="fetch"):
        logger.warning("read: path=%s count=%d", "a", 2)

    assert caplog.messages == ["[job_id=J source_id=S stage=fetch] read: path=a count=2"]


def test_an_inner_context_replaces_a_value_and_restores_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with log_context(job_id="J", stage="enumerate"):
        with log_context(stage="fetch"):
            logger.info("inner")
        logger.info("outer")
    logger.info("after")

    assert caplog.messages == [
        "[job_id=J stage=fetch] inner",
        "[job_id=J stage=enumerate] outer",
        "after",
    ]


def test_the_fields_are_restored_after_an_exception(caplog: pytest.LogCaptureFixture) -> None:
    with log_context(job_id="J"):
        with pytest.raises(RuntimeError), log_context(stage="fetch"):
            raise RuntimeError("failed")
        logger.info("outer")

    assert caplog.messages == ["[job_id=J] outer"]


def test_a_percent_sign_in_a_value_is_not_read_as_a_format(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with log_context(job_id="100%s%d%"):
        logger.info("no arguments")
        logger.info("one=%s", "%s")

    assert caplog.messages == [
        "[job_id=100%s%d%] no arguments",
        "[job_id=100%s%d%] one=%s",
    ]


def test_the_record_points_to_the_caller(caplog: pytest.LogCaptureFixture) -> None:
    with log_context(job_id="J"):
        logger.info("by info")
        logger.log(logging.WARNING, "by log")

    for record in caplog.records:
        assert record.pathname == __file__
        assert record.funcName == "test_the_record_points_to_the_caller"


def test_a_disabled_level_logs_nothing(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger=LOGGER_NAME)

    with log_context(job_id="J"):
        logger.info("hidden")

    assert caplog.records == []


def test_two_threads_do_not_share_fields(caplog: pytest.LogCaptureFixture) -> None:
    both_inside = threading.Barrier(2, timeout=5)

    def log_in_context(job_id: str) -> None:
        with log_context(job_id=job_id):
            both_inside.wait()
            logger.info("from %s", job_id)

    with log_context(job_id="main"):
        threads = [threading.Thread(target=log_in_context, args=(name,)) for name in ("A", "B")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(5)
        other = threading.Thread(target=logger.info, args=("fresh thread",))
        other.start()
        other.join(5)

    assert sorted(caplog.messages) == ["[job_id=A] from A", "[job_id=B] from B", "fresh thread"]
