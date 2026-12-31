"""処理対象のログ(module 4.5・4.11): 行の識別子と、`crawl` が出す WARN。"""

import logging
from dataclasses import replace

import pytest

from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.connectors.interface import (
    ConnectorError,
    DocumentRef,
    ErrorCategory,
    ErrorScope,
)
from loreley_crawler.crawl import CrawlSettings
from loreley_crawler.documents import DocumentsSettings
from loreley_crawler.infrastructure.indexer_client import IndexerUnavailable
from loreley_crawler.jobs import loggable_id
from tests.crawl.support import CrawlEnv, crawl_env, document_id_of, run_full
from tests.fakes.fake_connector import (
    CONNECTOR_CLOSE,
    CREATE,
    FETCH,
    NEXT,
    VALIDATE_CONFIG,
    fetched_document,
)
from tests.fakes.fake_indexer_client import FINISH_CRAWL, GET_CRAWL_STATUS
from tests.fakes.session_stream import Completed
from tests.jobs.support import JOB_ID, SOURCE_ID
from tests.unicode_samples import GA_NFC, GA_NFD

PROBE_LOGGER = "tests.crawl.probe"
FETCH_STAGE_LOGGER = "loreley_crawler.crawl.fetch_stage"
START_LOGGER = "loreley_crawler.crawl.start"

JOB_PREFIX = f"[job_id={JOB_ID} source_id={SOURCE_ID}] "
FETCH_PREFIX = f"[job_id={JOB_ID} source_id={SOURCE_ID} stage=fetch] "

probe = ContextLogger(logging.getLogger(PROBE_LOGGER))


def messages_of(
    caplog: pytest.LogCaptureFixture, logger_name: str, level: int = logging.WARNING
) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == logger_name and record.levelno == level
    ]


def fetch_error(category: ErrorCategory, message: str = "failure") -> ConnectorError:
    if category is ErrorCategory.CONNECTOR_INTERNAL_ERROR:
        return ConnectorError.of(category, message, scope=ErrorScope.DOCUMENT)
    return ConnectorError.of(category, message)


def listed(name: str, display_name: str | None, *, size_hint: int | None = None) -> DocumentRef:
    return DocumentRef(name, name, size_hint=size_hint, display_name=display_name)


def one_document_env(ref: DocumentRef, **options):
    return crawl_env(
        items=[ref, Completed()], documents={ref.locator: fetched_document(b"x")}, **options
    )


# --- 識別子の文脈 ---


def test_the_connector_logs_carry_the_job_the_source_and_the_stage(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    caplog.set_level(logging.INFO, logger=PROBE_LOGGER)
    with crawl_env(files={"a": b"x"}) as env:
        behavior = env.connector.behavior
        open_enumeration = env.connector.open_enumeration

        def log_and_open(**arguments):
            probe.info("enumerate")
            return open_enumeration(**arguments)

        monkeypatch.setattr(env.connector, "open_enumeration", log_and_open)
        env.connector_type.behavior.before(CREATE, lambda: probe.info("create"))
        behavior.before(NEXT, lambda: probe.info("next"))
        behavior.before(FETCH, lambda: probe.info("fetch"))
        behavior.before(CONNECTOR_CLOSE, lambda: probe.info("close"))

        run_full(env)
        probe.info("after the job")

    assert messages_of(caplog, PROBE_LOGGER, logging.INFO) == [
        f"{JOB_PREFIX}create",
        f"[job_id={JOB_ID} source_id={SOURCE_ID} stage=enumerate] enumerate",
        f"[job_id={JOB_ID} source_id={SOURCE_ID} stage=enumerate] next",
        f"{FETCH_PREFIX}fetch",
        f"{JOB_PREFIX}close",
        "after the job",
    ]


def test_the_connector_close_after_a_failure_carries_the_job(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger=PROBE_LOGGER)
    with crawl_env(items=[fetch_error(ErrorCategory.ENUMERATION_INCOMPLETE)]) as env:
        env.connector.behavior.before(CONNECTOR_CLOSE, lambda: probe.info("close"))

        env.run()

    assert messages_of(caplog, PROBE_LOGGER, logging.INFO) == [f"{JOB_PREFIX}close"]


def test_a_long_source_id_with_a_newline_is_truncated_to_one_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    source_id = "src\nforged" + "x" * 300
    with crawl_env() as env:
        env.record = replace(env.record, fields={**env.record.fields, "source_id": source_id})

        env.run()

    shown = loggable_id(source_id)
    assert len(shown) == 200
    [started] = [message for message in caplog.messages if "crawl started" in message]
    assert started.startswith(f"[job_id={JOB_ID} source_id={shown}] crawl started")
    assert not any("\n" in message for message in caplog.messages)


def unexpected_error_while_polling(env: CrawlEnv) -> None:
    env.indexer.behavior.inject(GET_CRAWL_STATUS, RuntimeError("unexpected"))


def finish_notice_cannot_be_sent(env: CrawlEnv) -> None:
    env.connector.behavior.inject(NEXT, RuntimeError("broken"))
    env.indexer.behavior.inject(FINISH_CRAWL, IndexerUnavailable("timeout"), times=None)


def connector_cannot_be_closed(env: CrawlEnv) -> None:
    env.connector.behavior.inject(CONNECTOR_CLOSE, RuntimeError("cannot close"))


@pytest.mark.parametrize(
    ("scenario", "text"),
    [
        (unexpected_error_while_polling, "crawl ended with an unexpected error: error="),
        (finish_notice_cannot_be_sent, "could not send the failed finish notice: error="),
        (connector_cannot_be_closed, "failed to close connector: error="),
    ],
)
def test_a_failure_log_without_a_job_id_in_its_text_carries_the_job(
    scenario, text: str, caplog: pytest.LogCaptureFixture
) -> None:
    with crawl_env(files={"a": b"x"}) as env:
        scenario(env)

        run_full(env)

    [message] = [message for message in caplog.messages if text in message]
    assert message.startswith(f"{JOB_PREFIX}{text}")


# --- 取得の WARN ---


@pytest.mark.parametrize(
    ("category", "attempts"),
    [
        (ErrorCategory.FETCH_NOT_FOUND, 1),
        (ErrorCategory.FETCH_PERMISSION_DENIED, 1),
        (ErrorCategory.FETCH_TRANSIENT, 3),
        (ErrorCategory.CONNECTOR_INTERNAL_ERROR, 3),
    ],
)
def test_a_skipped_document_is_warned_once_with_the_target(
    category: ErrorCategory, attempts: int, caplog: pytest.LogCaptureFixture
) -> None:
    with one_document_env(listed("a", "shown/a")) as env:
        env.connector.behavior.inject(FETCH, fetch_error(category, "読めない: a"), times=None)

        env.run()

    assert messages_of(caplog, FETCH_STAGE_LOGGER) == [
        f"{FETCH_PREFIX}skipped a document: document_id={document_id_of('a')} "
        f"reason={category.value} attempts={attempts} target=shown/a detail=読めない: a"
    ]


def test_a_document_fetched_by_a_retry_is_not_warned(caplog: pytest.LogCaptureFixture) -> None:
    with one_document_env(listed("a", "shown/a")) as env:
        env.connector.behavior.inject(FETCH, fetch_error(ErrorCategory.FETCH_TRANSIENT), times=2)

        env.run()

    assert messages_of(caplog, FETCH_STAGE_LOGGER) == []


@pytest.mark.parametrize(
    ("size_hint", "injected"),
    [(10**12, None), (None, fetch_error(ErrorCategory.OVERSIZE))],
    ids=["size-hint", "fetch"],
)
def test_an_oversized_document_is_warned_once_with_the_target(
    size_hint: int | None, injected: ConnectorError | None, caplog: pytest.LogCaptureFixture
) -> None:
    with one_document_env(listed("a", "big.pdf", size_hint=size_hint)) as env:
        if injected is not None:
            env.connector.behavior.inject(FETCH, injected)

        env.run()

    assert messages_of(caplog, FETCH_STAGE_LOGGER) == [
        f"{FETCH_PREFIX}document not registered because it is oversized: "
        f"document_id={document_id_of('a')} target=big.pdf"
    ]


def test_an_unexpected_fetch_exception_is_warned_without_its_message(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with one_document_env(listed("a", "shown/a")) as env:
        env.connector.behavior.inject(FETCH, RuntimeError("SENTINEL_EXCEPTION_MESSAGE"), times=None)

        env.run()

    [message] = messages_of(caplog, FETCH_STAGE_LOGGER)
    assert message.endswith("target=shown/a detail=想定外の例外: RuntimeError")
    assert "SENTINEL_EXCEPTION_MESSAGE" not in caplog.text


def test_a_document_without_a_display_name_has_a_dash_as_the_target(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with one_document_env(listed("external-SECRET", None)) as env:
        env.connector.behavior.inject(FETCH, fetch_error(ErrorCategory.FETCH_NOT_FOUND))

        env.run()

    [message] = messages_of(caplog, FETCH_STAGE_LOGGER)
    assert " target=- detail=failure" in message
    assert "external-SECRET" not in caplog.text


def test_the_target_and_the_detail_cannot_add_a_line(caplog: pytest.LogCaptureFixture) -> None:
    with one_document_env(listed("a", "a\nWARNING forged")) as env:
        env.connector.behavior.inject(
            FETCH, fetch_error(ErrorCategory.FETCH_NOT_FOUND, "x\r\n" + "y" * 600)
        )

        env.run()

    [message] = messages_of(caplog, FETCH_STAGE_LOGGER)
    assert "\n" not in message
    assert "\r" not in message
    assert "target=a\\nWARNING forged detail=x\\r\\n" in message
    assert len(message.split("detail=")[1]) == 512


def test_the_document_reaching_the_consecutive_skip_limit_is_warned_too(
    caplog: pytest.LogCaptureFixture,
) -> None:
    items = [listed(name, name) for name in "abc"]
    settings = CrawlSettings(consecutive_skip_limit=2)
    with crawl_env(items=[*items, Completed()], settings=settings) as env:
        env.run()

        assert env.job_body()["failure_reason"] == "skip_limit_exceeded"

    targets = [
        message.split("target=")[1].split(" ")[0]
        for message in messages_of(caplog, FETCH_STAGE_LOGGER)
    ]
    assert targets == ["a", "b"]


@pytest.mark.parametrize(
    "category", [ErrorCategory.SOURCE_UNREACHABLE, ErrorCategory.ENUMERATION_INCOMPLETE]
)
def test_a_category_that_a_fetch_must_not_return_is_not_warned_as_a_skip(
    category: ErrorCategory, caplog: pytest.LogCaptureFixture
) -> None:
    with one_document_env(listed("a", "shown/a")) as env:
        env.connector.behavior.inject(FETCH, fetch_error(category))

        env.run()

        assert env.job_body()["failure_reason"] == "internal_error"

    assert messages_of(caplog, FETCH_STAGE_LOGGER) == []


# --- 列挙の失敗は、`crawl` が重ねて WARN しない ---


@pytest.mark.parametrize(
    ("items", "documents_settings", "failure_reason"),
    [
        (
            [fetch_error(ErrorCategory.ENUMERATION_INCOMPLETE)],
            DocumentsSettings(),
            "enumeration_failed",
        ),
        ([RuntimeError("broken")], DocumentsSettings(), "enumeration_failed"),
        (
            [DocumentRef(GA_NFC, "1"), DocumentRef(GA_NFD, "2"), Completed()],
            DocumentsSettings(),
            "external_id_collision",
        ),
        (
            [DocumentRef("a", "a"), DocumentRef("b", "b"), Completed()],
            DocumentsSettings(max_enumerated_documents=1),
            "enumeration_too_large",
        ),
    ],
    ids=["connector-error", "unexpected-exception", "collision", "too-large"],
)
def test_a_failed_enumeration_is_not_warned_again_by_crawl(
    items: list,
    documents_settings: DocumentsSettings,
    failure_reason: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with crawl_env(items=items, documents_settings=documents_settings) as env:
        assert run_full(env)["failure_reason"] == failure_reason

    assert [
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("loreley_crawler.crawl.") and record.levelno == logging.WARNING
    ] == []


# --- ソースを開けないときの WARN ---


@pytest.mark.parametrize(
    "category", [ErrorCategory.SOURCE_UNREACHABLE, ErrorCategory.SOURCE_NOT_FOUND]
)
def test_a_source_that_cannot_be_opened_is_warned_once_with_the_category_only(
    category: ErrorCategory, caplog: pytest.LogCaptureFixture
) -> None:
    with crawl_env() as env:
        error = ConnectorError.of(category, "ルートに到達できない: `/SENTINEL_ROOT`")
        env.connector_type.behavior.inject(CREATE, error, times=None)

        env.run()

    assert messages_of(caplog, START_LOGGER) == [
        f"{JOB_PREFIX}could not open the source: reason={category.value}"
    ]
    assert "SENTINEL_ROOT" not in caplog.text


def test_a_source_opened_by_a_retry_is_not_warned(caplog: pytest.LogCaptureFixture) -> None:
    with crawl_env() as env:
        error = ConnectorError.of(ErrorCategory.SOURCE_UNREACHABLE, "届かない")
        env.connector_type.behavior.inject(CREATE, error, times=1)

        env.run()

    assert messages_of(caplog, START_LOGGER) == []


def test_an_invalid_config_is_not_warned_as_a_source_that_cannot_be_opened(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with crawl_env() as env:
        error = ConnectorError.of(ErrorCategory.CONFIG_INVALID, "root がない")
        env.connector_type.behavior.inject(VALIDATE_CONFIG, error)

        env.run()

        assert env.job_body()["failure_reason"] == "config_invalid"

    assert messages_of(caplog, START_LOGGER) == []
