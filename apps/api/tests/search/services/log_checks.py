"""サービスのログの検査(ERROR の件数・項目・値が出ないこと)。"""

import logging

import pytest

# `LogRecord` が標準で持つ属性。これ以外(`extra` で足された属性)がないことを確かめる。
_STANDARD_ATTRIBUTES = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


def error_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.levelno >= logging.ERROR]


def assert_no_extra_or_exception_info(record: logging.LogRecord) -> None:
    assert vars(record).keys() <= _STANDARD_ATTRIBUTES
    assert record.exc_info is None
    assert record.exc_text is None
    assert record.stack_info is None
