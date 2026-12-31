"""列挙中のスキップ(architecture 3.3.1・4.2・6.3。テスト観点 #45〜#47・#50)。

Connector が申告した `EnumerationSkip` を数えて列挙を続け、件数・分類・例を警告に残す。連続の件数は
Connector が数えた値を使い、上限に達したら打ち切る。
"""

import logging
from collections.abc import Callable

import pytest

from loreley_crawler.connectors.interface import (
    ConnectorError,
    ConnectorInterrupted,
    DocumentRef,
    EnumerationSkip,
    EnumerationSkipReason,
    ErrorCategory,
)
from loreley_crawler.crawl import CrawlSettings
from loreley_crawler.infrastructure.indexer_client import IndexerRejected
from loreley_crawler.jobs import JobStatus
from tests.crawl.support import CrawlEnv, crawl_env, finish_calls, outcomes, run_full
from tests.fakes.fake_connector import FETCH, NEXT, enumeration_skip, fetched_document
from tests.fakes.fake_indexer_client import REPORT_LAST_SEEN
from tests.fakes.session_stream import Completed
from tests.jobs.support import JOB_ID, SOURCE_ID

RUN_LOGGER = "loreley_crawler.crawl.run"
WARNING_CODE = "enumeration_errors_skipped"


def skips(count: int, prefix: str = "s") -> list[EnumerationSkip]:
    """正常な判定を挟まずに続く `count` 件のスキップ。"""
    return [enumeration_skip(f"{prefix}{n:02d}", consecutive_count=n) for n in range(1, count + 1)]


def doc(name: str) -> DocumentRef:
    return DocumentRef(name, name)


def documents(*names: str) -> dict:
    return {name: fetched_document(b"x") for name in names}


def warning_of(body: dict) -> dict:
    (warning,) = [w for w in body["warnings"] if w["code"] == WARNING_CODE]
    return warning


# --- 継続(#45) ---


def test_the_documents_around_a_skip_are_registered_and_the_job_succeeds() -> None:
    items = [doc("a"), enumeration_skip("private"), doc("b"), Completed()]
    with crawl_env(items=items, documents=documents("a", "b")) as env:
        body = run_full(env)

        assert body["status"] == "succeeded"
        assert body["registration"]["enumerated_count"] == 2
        assert body["registration"]["created_count"] == 2
        assert body["registration"]["skipped_count"] == 0
        assert env.skip_record_ids() == []
        (sent,) = finish_calls(env)
        assert outcomes(env) == ["enumeration_completed"]
        assert (sent["enumerated_count"], sent["skipped_document_ids"]) == (2, [])


# --- 警告(#47) ---


def test_the_warning_has_the_count_the_reasons_by_frequency_and_the_examples() -> None:
    reasons = [
        EnumerationSkipReason.UNPARSABLE,
        EnumerationSkipReason.ACCESS_DENIED,
        EnumerationSkipReason.UNREACHABLE,
        EnumerationSkipReason.UNREACHABLE,
    ]
    items = [enumeration_skip(f"t{i}", reason=reason) for i, reason in enumerate(reasons)]
    with crawl_env(items=[*items, Completed()]) as env:
        body = run_full(env)

        assert body["warnings"] == [
            {
                "code": WARNING_CODE,
                "count": 4,
                "reasons": [
                    {"reason": "unreachable", "count": 2},
                    {"reason": "unparsable", "count": 1},  # 同数は先に現れた順
                    {"reason": "access_denied", "count": 1},
                ],
                "examples": [
                    {"reason": "unparsable", "target": "t0"},
                    {"reason": "access_denied", "target": "t1"},
                    {"reason": "unreachable", "target": "t2"},
                    {"reason": "unreachable", "target": "t3"},
                ],
            }
        ]


def test_the_examples_are_cut_at_twenty_and_the_count_is_not() -> None:
    items = [enumeration_skip(f"t{i:02d}") for i in range(25)]
    with crawl_env(items=[*items, Completed()]) as env:
        warning = warning_of(run_full(env))

        assert warning["count"] == 25
        assert [example["target"] for example in warning["examples"]] == [
            f"t{i:02d}" for i in range(20)
        ]


def test_the_skip_warning_comes_before_the_page_limit_and_secret_url_warnings() -> None:
    completed = Completed(secret_url_excluded_count=1, truncated_at_page_limit=2)
    with crawl_env(
        items=[doc("a"), enumeration_skip("t"), completed], documents=documents("a")
    ) as env:
        body = run_full(env)

        assert [warning["code"] for warning in body["warnings"]] == [
            WARNING_CODE,
            "page_limit_reached",
            "secret_urls_excluded",
        ]


def _request_cancel(env: CrawlEnv) -> None:
    env.jobs.cancel_requests.request(JOB_ID)


def _interrupt_by_cancel(env: CrawlEnv) -> None:
    _request_cancel(env)
    env.connector.behavior.inject(NEXT, ConnectorInterrupted())


def _lose_the_lock(env: CrawlEnv) -> None:
    env.heartbeat.record_loss("lock_taken_over")


def _fail_the_enumeration(env: CrawlEnv) -> None:
    error = ConnectorError.of(ErrorCategory.SOURCE_UNREACHABLE, "届かない")
    env.connector.behavior.inject(NEXT, error)


@pytest.mark.parametrize(
    ("end_the_job", "status"),
    [
        (_request_cancel, "cancelled"),
        (_interrupt_by_cancel, "cancelled"),
        (_lose_the_lock, "failed"),
        (_fail_the_enumeration, "failed"),
    ],
    ids=["cancelled", "interrupted", "lock-lost", "enumeration-failure"],
)
def test_the_skips_stay_in_the_warning_when_the_job_ends_before_completing(
    end_the_job: Callable[[CrawlEnv], None], status: str
) -> None:
    with crawl_env(items=[enumeration_skip("t"), doc("a"), Completed()]) as env:
        # フックは 1 回の呼び出しに 1 つずつ使うので、2 つ目が 2 件目の読み取りで起きる。
        env.connector.behavior.before(NEXT, lambda: None)
        env.connector.behavior.before(NEXT, lambda: end_the_job(env))

        body = run_full(env)

        assert body["status"] == status
        assert warning_of(body)["count"] == 1


def test_the_skips_stay_in_the_warning_when_a_later_request_fails() -> None:
    items = [enumeration_skip("t"), doc("a"), Completed()]
    with crawl_env(items=items, settings=CrawlSettings(chunk_size=1)) as env:
        env.indexer.behavior.inject(REPORT_LAST_SEEN, IndexerRejected(400, "x"))

        body = run_full(env)

        assert body["status"] == "failed"
        assert warning_of(body)["count"] == 1


def test_skips_without_any_document_also_warn_about_zero_enumeration() -> None:
    with crawl_env(items=[enumeration_skip("t"), Completed()]) as env:
        env.jobs.seed_job(
            "job-20261112T000000Z-00000001",
            status=JobStatus.SUCCEEDED,
            registration={"enumerated_count": 3, "partial": False},
        )

        body = run_full(env)

        assert [warning["code"] for warning in body["warnings"]] == [
            WARNING_CODE,
            "enumerated_zero_after_nonzero",
        ]


# --- ログ ---


def test_each_skip_is_warned_once_with_the_reason_the_count_and_the_target(
    caplog: pytest.LogCaptureFixture,
) -> None:
    items = [
        enumeration_skip("docs/a"),
        enumeration_skip("docs/b", reason=EnumerationSkipReason.UNREACHABLE, consecutive_count=2),
        Completed(),
    ]
    with crawl_env(items=items) as env:
        run_full(env)

    prefix = f"[job_id={JOB_ID} source_id={SOURCE_ID} stage=enumerate] skipped an enumeration "
    assert [
        record.getMessage()
        for record in caplog.records
        if record.name == RUN_LOGGER and record.levelno == logging.WARNING
    ] == [
        f"{prefix}target: reason=access_denied consecutive=1 target=docs/a "
        "detail=cannot list: docs/a",
        f"{prefix}target: reason=unreachable consecutive=2 target=docs/b "
        "detail=cannot list: docs/b",
    ]


def test_unformatted_text_of_a_connector_cannot_forge_a_log_line_or_break_the_record(
    caplog: pytest.LogCaptureFixture,
) -> None:
    name = "a\nforged" + chr(0xDC80)
    with crawl_env(items=[enumeration_skip(name), Completed()]) as env:
        body = run_full(env)

        assert warning_of(body)["examples"][0]["target"] == "a\\nforged\ufffd"

    (message,) = [r.getMessage() for r in caplog.records if r.name == RUN_LOGGER]
    assert "\n" not in message
    assert "target=a\\nforged\ufffd detail=cannot list: a\\nforged\ufffd" in message


# --- 連続の上限(#46) ---


def test_nineteen_skips_twice_with_a_document_between_do_not_abort() -> None:
    items = [*skips(19), doc("a"), *skips(19, "t"), Completed()]
    with crawl_env(items=items, documents=documents("a")) as env:
        body = run_full(env)

        assert body["status"] == "succeeded"
        assert warning_of(body)["count"] == 38


def test_twenty_consecutive_skips_fail_the_job_without_registering_the_chunk_in_progress() -> None:
    items = [doc("a"), doc("b"), doc("c"), *skips(20), doc("d"), Completed()]
    with crawl_env(
        items=items, documents=documents("a", "b", "c"), settings=CrawlSettings(chunk_size=2)
    ) as env:
        body = run_full(env)

        assert body["status"] == "failed"
        assert body["failure_reason"] == "enumeration_failed"
        assert body["failure_detail"] == (
            "enumeration_incomplete: 列挙中のエラーが 20 件続いた(直近: cannot list: s20)"
        )
        # 1 つ目のチャンク(a・b)だけを処理する。
        assert [ref.locator for ref, _max_bytes in env.connector.fetch_calls] == ["a", "b"]
        assert len(env.indexer.calls_of(REPORT_LAST_SEEN)) == 1
        assert outcomes(env) == ["failed"]
        assert warning_of(body)["count"] == 20
        assert len(env.connector.behavior.calls_of(NEXT)) == 23  # 上限の後は読み進めない
        assert env.skip_record_ids() == []


def test_the_limit_is_the_consecutive_skip_limit_setting() -> None:
    with crawl_env(
        items=[*skips(3), Completed()], settings=CrawlSettings(consecutive_skip_limit=3)
    ) as env:
        assert run_full(env)["failure_reason"] == "enumeration_failed"


def test_enumeration_skips_and_fetch_skips_are_counted_separately() -> None:
    items = [doc("a"), doc("b"), *skips(2), doc("c"), Completed()]
    settings = CrawlSettings(consecutive_skip_limit=3, chunk_size=2)
    with crawl_env(items=items, documents=documents("c"), settings=settings) as env:
        body = run_full(env)

        assert body["status"] == "succeeded"
        assert body["registration"]["skipped_count"] == 2
        assert [ref.locator for ref, _max_bytes in env.connector.fetch_calls] == ["a", "b", "c"]
        assert len(env.connector.behavior.calls_of(FETCH)) == 3
