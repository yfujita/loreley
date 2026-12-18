"""Connector の中断(`interrupt`・`ConnectorInterrupted`)の扱い(architecture 4.7・6.2・6.3)。

`crawl` は `create` に、取り消し・所有権の喪失を知らせる関数を渡す。Connector が中断すると、
`CrawlExecutor` の異常終了の処理 1 か所で確認点に変え、`cancelled`・`failed`(`lock_lost`)・
`failed`(`internal_error`)のいずれかにする。列挙の失敗・取得の失敗としては扱わない。
"""

import pytest

from loreley_crawler.connectors.interface import ConnectorError, ConnectorInterrupted, ErrorCategory
from loreley_crawler.crawl.executor import UNDETECTED_INTERRUPTION_DETAIL
from tests.crawl.support import CrawlEnv, crawl_env, outcomes, run_full
from tests.fakes.fake_connector import CREATE, FETCH, NEXT
from tests.fakes.fake_indexer_client import FINISH_CRAWL
from tests.jobs.support import JOB_ID


def request_cancel(env: CrawlEnv) -> None:
    env.jobs.cancel_requests.request(JOB_ID)


# --- `create` に渡す関数 ---


def test_create_receives_an_interrupt_function_that_is_false_while_nothing_happened() -> None:
    answers: list[bool] = []
    with crawl_env(files={"a": b"1"}) as env:
        env.connector.behavior.before(
            NEXT, lambda: answers.append(env.connector_type.interrupts[0]())
        )

        body = run_full(env)

        assert body["status"] == "succeeded"
        assert answers == [False]
        assert len(env.connector_type.interrupts) == 1


def test_the_interrupt_function_is_true_once_a_cancel_is_requested() -> None:
    answers: list[bool] = []
    with crawl_env(files={"a": b"1"}) as env:

        def ask_after_cancel() -> None:
            request_cancel(env)
            answers.append(env.connector_type.interrupts[0]())

        env.connector.behavior.before(NEXT, ask_after_cancel)

        run_full(env)

        assert answers == [True]


def test_the_interrupt_function_is_true_once_the_ownership_is_lost() -> None:
    answers: list[bool] = []
    with crawl_env(files={"a": b"1"}) as env:

        def ask_after_loss() -> None:
            env.heartbeat.record_loss("lock_taken_over")
            answers.append(env.connector_type.interrupts[0]())

        env.connector.behavior.before(NEXT, ask_after_loss)

        run_full(env)

        assert answers == [True]


def test_the_interrupt_function_ignores_the_maintenance_flag() -> None:
    # メンテナンスフラグは Store 層を読むので含めない(I/O のない確認だけ。architecture 4.6)。
    answers: list[bool] = []
    with crawl_env(files={"a": b"1"}) as env:

        def ask_during_maintenance() -> None:
            env.jobs.seed_maintenance(True)
            answers.append(env.connector_type.interrupts[0]())

        env.connector.behavior.before(NEXT, ask_during_maintenance)

        run_full(env)

        assert answers == [False]


# --- 中断を確認点に変える(`_end_abnormally`) ---


@pytest.mark.parametrize("site", [NEXT, FETCH])
def test_an_interruption_by_a_cancel_ends_the_job_as_cancelled(site: str) -> None:
    with crawl_env(files={"a": b"1"}) as env:
        env.connector.behavior.before(site, lambda: request_cancel(env))
        env.connector.behavior.inject(site, ConnectorInterrupted())

        body = run_full(env)

        assert body["status"] == "cancelled"
        assert "failure_reason" not in body
        assert outcomes(env) == ["cancelled"]
        assert env.connector.close_count == 1
        assert env.jobs.cancel_requests.is_requested(JOB_ID) is False


@pytest.mark.parametrize("site", [NEXT, FETCH])
def test_an_interruption_by_a_lost_ownership_fails_the_job_with_lock_lost(site: str) -> None:
    with crawl_env(files={"a": b"1"}) as env:
        env.connector.behavior.before(site, lambda: env.heartbeat.record_loss("lock_taken_over"))
        env.connector.behavior.inject(site, ConnectorInterrupted())

        body = run_full(env)

        assert body["status"] == "failed"
        assert body["failure_reason"] == "lock_lost"
        assert "lock_taken_over" in body["failure_detail"]
        assert outcomes(env) == ["failed"]


@pytest.mark.parametrize("site", [NEXT, FETCH])
def test_an_interruption_that_no_checkpoint_detects_fails_the_job_with_internal_error(
    site: str,
) -> None:
    with crawl_env(files={"a": b"1"}) as env:
        env.connector.behavior.inject(site, ConnectorInterrupted())

        body = run_full(env)

        assert body["status"] == "failed"
        assert body["failure_reason"] == "internal_error"
        assert body["failure_detail"] == UNDETECTED_INTERRUPTION_DETAIL
        assert outcomes(env) == ["failed"]


def test_an_interruption_in_create_ends_the_job_before_the_start_notice() -> None:
    with crawl_env(files={"a": b"1"}) as env:
        env.connector_type.behavior.before(CREATE, lambda: request_cancel(env))
        env.connector_type.behavior.inject(CREATE, ConnectorInterrupted())

        body = run_full(env)

        assert body["status"] == "cancelled"
        assert env.indexer.calls_of(FINISH_CRAWL) == []  # 開始通知の前なので、終了通知もない
        assert len(env.connector_type.created) == 1  # 再試行しない


# --- 失敗として数えない ---


def test_an_interruption_during_the_fetch_is_not_retried_skipped_or_counted() -> None:
    with crawl_env(files={"skipped": b"1", "interrupted": b"2"}) as env:
        env.connector.behavior.inject(
            FETCH, ConnectorError.of(ErrorCategory.FETCH_NOT_FOUND, "gone"), key="skipped"
        )
        env.connector.behavior.inject(FETCH, ConnectorInterrupted(), key="interrupted")

        with pytest.raises(ConnectorInterrupted):
            env.run()

        assert len(env.connector.fetch_calls) == 2  # `interrupted` を再試行していない
        assert env.sleeps == []
        (skip_record_id,) = env.skip_record_ids()  # スキップ記録は先の 1 件だけ
        record = env.jobs.jobs_repository.body_of(skip_record_id)
        assert record is not None
        assert record["consecutive_skips"] == 1  # 中断が連続スキップの計数を増やさない
        assert env.oversize_record_ids() == []


def test_an_interruption_during_the_enumeration_is_not_turned_into_a_failure_there() -> None:
    with crawl_env(files={"a": b"1"}) as env:
        env.connector.behavior.inject(NEXT, ConnectorInterrupted())

        # `enumeration_failed`(`CrawlFailure`)に変えず、そのまま抜ける(変換は `CrawlExecutor`)。
        with pytest.raises(ConnectorInterrupted):
            env.run()
