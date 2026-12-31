"""中断したクロールの再開(crawl-state の 5章・6章・11章)。停止の総当たりは
`test_resume_kill.py`、判定の表は `test_resume_decision.py`。
"""

import copy
import logging
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from loreley_crawler.common.errors import StoreUnavailableError
from loreley_crawler.connectors.interface import ConnectorError, ErrorCategory
from loreley_crawler.crawl.run import INCOMPLETE_EXPLORATION_DETAIL
from loreley_crawler.crawl_state import RunRef, RunStatus, TargetSettlement, TargetStatus
from loreley_crawler.documents import DocumentsSettings
from loreley_crawler.infrastructure.indexer_client import (
    FinishOutcome,
    IndexerRejected,
    LastSeenEntry,
    LastSeenResult,
    LastSeenResults,
)
from loreley_crawler.jobs import LockAlreadyHeld
from tests.crawl.resume_support import SMALL_SETTINGS, ProcessKilled, World
from tests.crawl.support import document_id_of
from tests.fakes.fake_connector import FETCH, FakeConnector, FakeConnectorType
from tests.fakes.fake_indexer_client import FINISH_CRAWL, REPORT_LAST_SEEN, START_CRAWL
from tests.jobs.support import SOURCE_ID
from tests.jobs.test_admission import make_admission

FILES = {name: name.encode() for name in ("a", "b", "c", "d", "e", "f")}
ALL_IDS = {document_id_of(name) for name in FILES}
DAY_SECONDS = 24 * 60 * 60


def new_world(files: dict[str, bytes] = FILES) -> World:
    return World(FakeConnectorType(FakeConnector.of(files)), DocumentsSettings())


def connector_of(world: World) -> FakeConnector:
    connector = world.connector_type.connector
    assert isinstance(connector, FakeConnector)
    return connector


def cancel_at_fetch(world: World, name: str) -> None:
    """次に `name` を取得するときに、今のジョブの取り消しを要求する。"""
    connector_of(world).behavior.before(
        FETCH, lambda: world.jobs.cancel_requests.request(world.last_job_id), key=name
    )


def interrupted_world(files: dict[str, bytes] = FILES, *, at: str = "d") -> World:
    """`at` を取得するところで取り消した、再開できる実行がある状態。"""
    world = new_world(files)
    cancel_at_fetch(world, at)
    world.run_attempt()
    assert world.job_body()["status"] == "cancelled"
    connector_of(world).fetch_calls.clear()
    return world


def fetched_names(world: World) -> list[str]:
    return [ref.external_id for ref, _ in connector_of(world).fetch_calls]


def resume_of(world: World) -> dict[str, Any]:
    return world.job_body()["resume"]


def run_of(world: World) -> Any:
    state, _version = world.state.runs["docs"]
    return state


def delete_a_document_record(world: World) -> None:
    del world.state.documents[min(world.state.documents, key=lambda key: key[1])]


def assert_completed_without_loss(world: World) -> None:
    assert world.job_body()["status"] == "succeeded"
    assert set(world.indexer.index) == ALL_IDS
    assert world.indexer.judgements[-1].verdict == "deleted"
    assert world.indexer.judgements[-1].deleted_ids == ()


def finish_outcomes(world: World) -> list[FinishOutcome]:
    return [
        call.arguments["outcome"]
        for call in world.indexer.calls_of(FINISH_CRAWL)
        if call.arguments["crawl_id"] == world.last_job_id
    ]


# --- 引き継ぎと記録 ---


def test_a_cancelled_crawl_is_resumed_with_only_the_remaining_documents(
    caplog: pytest.LogCaptureFixture,
) -> None:
    world = interrupted_world()
    first_job_id = world.last_job_id
    world.interrupt_for()

    with caplog.at_level(logging.INFO):
        world.run_attempt()

    assert_completed_without_loss(world)
    assert "a" not in fetched_names(world) and "f" in fetched_names(world)
    resume = resume_of(world)
    assert (resume["run_id"], resume["mode"], resume["attempt"]) == (first_job_id, "resumed", 2)
    assert (resume["new_run_reason"], resume["resumed_from_job_id"]) == (None, first_job_id)
    num_registered = resume["inherited_registered_count"]
    assert 0 < num_registered < len(FILES)
    assert resume["inherited_pending_document_count"] > 0
    assert resume["inherited_pending_target_count"] > 0
    assert world.job_body()["registration"]["created_count"] == len(FILES)
    assert f"mode=resumed run_id={first_job_id} resumed_from={first_job_id} attempt=2" in (
        caplog.text
    )
    assert f"inherited from the interrupted crawl: registered={num_registered}" in caplog.text
    assert not world.state.runs  # 完了した実行の記録は消える。


@pytest.mark.parametrize(("resume", "reason"), [(False, None), (True, "no_saved_state")])
def test_a_new_crawl_records_why_it_is_new(
    resume: bool, reason: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    world = new_world()

    with caplog.at_level(logging.INFO):
        world.run_attempt(resume=resume)

    assert resume_of(world) == {
        "run_id": world.last_job_id,
        "mode": "new",
        "new_run_reason": reason,
        "resumed_from_job_id": None,
        "attempt": 1,
        "inherited_registered_count": None,
        "inherited_pending_document_count": None,
        "inherited_pending_target_count": None,
    }
    assert f"mode=new run_id={world.last_job_id} reason={reason or '-'}" in caplog.text


def test_without_the_request_an_interrupted_crawl_is_replaced() -> None:
    world = interrupted_world()

    world.run_attempt(resume=False)

    assert_completed_without_loss(world)
    assert sorted(fetched_names(world)) == sorted(FILES)
    assert resume_of(world)["mode"] == "new"


def test_a_third_job_takes_over_from_the_second() -> None:
    world = interrupted_world(at="c")
    first_job_id = world.last_job_id
    cancel_at_fetch(world, "e")
    world.run_attempt()
    second_job_id = world.last_job_id

    world.run_attempt()

    resume = resume_of(world)
    assert (resume["run_id"], resume["resumed_from_job_id"], resume["attempt"]) == (
        first_job_id,
        second_job_id,
        3,
    )
    assert_completed_without_loss(world)


def test_a_successful_run_whose_record_could_not_be_removed_is_not_resumed() -> None:
    world = new_world()
    world.run_attempt(
        prepare=lambda store, _context: store.behavior.inject(
            "remove_run", StoreUnavailableError("down"), times=None
        )
    )
    assert world.job_body()["status"] == "succeeded"
    assert "docs" in world.state.runs
    connector_of(world).fetch_calls.clear()

    world.run_attempt()

    assert resume_of(world)["new_run_reason"] == "no_saved_state"
    assert sorted(fetched_names(world)) == sorted(FILES)


# --- 再開できないもの ---


def test_a_changed_source_setting_starts_a_new_crawl() -> None:
    world = interrupted_world()
    world.connector_config = {"root": "/other"}
    world.seed_source()

    world.run_attempt()

    assert resume_of(world)["new_run_reason"] == "source_config_changed"
    assert_completed_without_loss(world)


def test_a_changed_option_starts_a_new_crawl() -> None:
    world = interrupted_world()

    world.run_attempt(force_delete=True)

    assert resume_of(world)["new_run_reason"] == "options_changed"


def test_an_old_interrupted_crawl_is_not_resumed() -> None:
    world = interrupted_world()
    world.interrupt_for(8 * DAY_SECONDS)

    world.run_attempt()

    assert resume_of(world)["new_run_reason"] == "expired"
    assert_completed_without_loss(world)


def test_a_record_lost_during_the_interruption_starts_a_new_crawl() -> None:
    world = interrupted_world()
    delete_a_document_record(world)

    world.run_attempt()

    assert resume_of(world)["new_run_reason"] == "previous_run_not_resumable"
    assert_completed_without_loss(world)


def test_a_failed_start_notice_keeps_the_interrupted_crawl() -> None:
    world = interrupted_world()
    first_job_id = world.last_job_id
    runs = copy.deepcopy(world.state.runs)
    world.indexer.behavior.inject(START_CRAWL, IndexerRejected(400, "rejected"))

    world.run_attempt()

    assert world.job_body()["status"] == "failed"
    assert world.state.runs == runs
    world.run_attempt()
    assert resume_of(world)["resumed_from_job_id"] == first_job_id
    assert_completed_without_loss(world)


def test_a_root_that_cannot_be_opened_changes_nothing() -> None:
    world = interrupted_world()
    runs = copy.deepcopy(world.state.runs)
    connector = connector_of(world)
    open_enumeration = connector.open_enumeration

    def fail_to_open(**_arguments: Any) -> Any:
        raise ConnectorError.of(ErrorCategory.SOURCE_UNREACHABLE, "the root is empty")

    connector.open_enumeration = fail_to_open  # type: ignore[method-assign]
    world.run_attempt()

    assert world.job_body()["failure_reason"] == "enumeration_failed"
    assert world.state.runs == runs
    assert world.indexer.calls_of(REPORT_LAST_SEEN)[-1].arguments["crawl_id"] != world.last_job_id
    connector.open_enumeration = open_enumeration  # type: ignore[method-assign]
    world.run_attempt()
    assert_completed_without_loss(world)


def test_a_resumed_job_that_fails_before_counting_keeps_the_expected_count() -> None:
    world = interrupted_world()
    num_expected = run_of(world).expected_enumerated_count
    assert num_expected > 0
    world.indexer.behavior.inject(REPORT_LAST_SEEN, IndexerRejected(409, "crawl_not_started"))

    world.run_attempt()

    assert world.job_body()["status"] == "failed"
    assert run_of(world).expected_enumerated_count == num_expected
    world.run_attempt()
    assert_completed_without_loss(world)


# --- 再開の途中の中断 ---


def cancel_at_last_seen(world: World) -> None:
    world.indexer.behavior.before(
        REPORT_LAST_SEEN, lambda: world.jobs.cancel_requests.request(world.last_job_id)
    )


def enable_maintenance_at_last_seen(world: World) -> None:
    world.indexer.behavior.before(REPORT_LAST_SEEN, lambda: world.jobs.seed_maintenance(True))


def lose_the_lock_at_last_seen(world: World) -> None:
    entry = LastSeenEntry(document_id_of("a"), LastSeenResult.LOCK_NOT_OWNED)
    world.indexer.behavior.inject(REPORT_LAST_SEEN, LastSeenResults(entries=(entry,)))


@pytest.mark.parametrize(
    ("interrupt", "status", "failure_reason"),
    [
        (cancel_at_last_seen, "cancelled", None),
        (enable_maintenance_at_last_seen, "failed", "maintenance"),
        (lose_the_lock_at_last_seen, "failed", "lock_lost"),
    ],
)
def test_a_stop_while_resending_last_seen_deletes_nothing(
    interrupt: Callable[[World], None], status: str, failure_reason: str | None
) -> None:
    world = interrupted_world()
    world.interrupt_for()
    interrupt(world)
    num_indexed = len(world.indexer.index)

    world.run_attempt()

    job = world.job_body()
    assert (job["status"], job.get("failure_reason")) == (status, failure_reason)
    assert world.indexer.judgements == []
    assert len(world.indexer.index) == num_indexed
    assert run_of(world).status.value == "active"
    world.jobs.seed_maintenance(False)
    world.interrupt_for()
    world.run_attempt()
    assert_completed_without_loss(world)


def test_a_registered_document_missing_from_the_index_is_registered_again() -> None:
    world = interrupted_world()
    del world.indexer.index[document_id_of("a")]

    world.run_attempt()

    assert "a" in fetched_names(world)
    assert_completed_without_loss(world)


# --- 記録の欠落(6.4) ---


def assert_failed_without_finish_notice(world: World) -> None:
    job = world.job_body()
    assert (job["status"], job["failure_reason"]) == ("failed", "internal_error")
    assert finish_outcomes(world) != [FinishOutcome.ENUMERATION_COMPLETED]
    assert world.indexer.judgements == []


def assert_next_crawl_is_new(world: World) -> None:
    world.run_attempt()
    assert resume_of(world)["new_run_reason"] == "previous_run_not_resumable"
    assert_completed_without_loss(world)


def lose_a_record_during_the_crawl(world: World) -> None:
    connector_of(world).behavior.before(FETCH, lambda: delete_a_document_record(world), key="f")


def test_a_record_lost_during_the_crawl_fails_it_without_a_finish_notice() -> None:
    world = new_world()
    lose_a_record_during_the_crawl(world)

    world.run_attempt()

    assert_failed_without_finish_notice(world)
    assert run_of(world).unresumable_reason == "state_count_mismatch"
    assert_next_crawl_is_new(world)


def on_saving_the_run_as_unresumable(action: Callable[[Any], None]) -> Callable[..., None]:
    def prepare(store: Any, _context: object) -> None:
        save_run = store.save_run

        def act_then_save(state: Any, *, expected: Any) -> Any:
            if state.status is RunStatus.UNRESUMABLE:
                action(store)
            return save_run(state, expected=expected)

        store.save_run = act_then_save

    return prepare


def kill(_store: Any) -> None:
    raise ProcessKilled


def break_saving(store: Any) -> None:
    store.behavior.inject("save_run", StoreUnavailableError("down"), times=None)


@pytest.mark.parametrize("action", [kill, break_saving])
def test_the_loss_is_found_again_even_if_it_could_not_be_recorded(
    action: Callable[[Any], None],
) -> None:
    world = new_world()
    lose_a_record_during_the_crawl(world)

    world.run_attempt(prepare=on_saving_the_run_as_unresumable(action))

    assert run_of(world).status.value == "active"
    assert world.indexer.judgements == []
    assert_next_crawl_is_new(world)


def test_no_finish_notice_when_the_expected_count_cannot_be_saved() -> None:
    world = new_world()

    def prepare(store: Any, _context: object) -> None:
        store.behavior.before("save_run", lambda: None)
        store.behavior.before("save_run", lambda: break_saving(store))

    world.run_attempt(prepare=prepare)

    job = world.job_body()
    assert (job["status"], job["failure_reason"]) == ("failed", "store_unavailable")
    assert world.indexer.judgements == []


def test_a_record_lost_while_resending_last_seen_fails_the_preparation() -> None:
    world = interrupted_world()
    world.indexer.behavior.before(REPORT_LAST_SEEN, lambda: delete_a_document_record(world))

    world.run_attempt()

    assert_failed_without_finish_notice(world)
    assert run_of(world).unresumable_reason == "state_count_mismatch"
    assert fetched_names(world) == []
    assert_next_crawl_is_new(world)


def test_a_record_lost_before_its_outcome_is_saved_is_a_count_mismatch() -> None:
    world = new_world()

    def prepare(store: Any, _context: object) -> None:
        store.behavior.before("settle_documents", world.state.documents.clear)

    world.run_attempt(prepare=prepare)

    assert_failed_without_finish_notice(world)
    assert run_of(world).unresumable_reason == "state_count_mismatch"


def leave_a_document_pending(world: World) -> None:
    key = min(world.state.documents, key=lambda key: key[1])
    left = copy.deepcopy(world.state.documents[key])
    world.state.documents[(key[0], "left-behind")] = type(left)(left.document)


def leave_a_target_pending(world: World) -> None:
    ref = RunRef(SOURCE_ID, world.last_job_id)
    world.state.targets[(ref, "left-behind")] = TargetSettlement(
        key="left-behind",
        seq=1_000,
        status=TargetStatus.PENDING,
        visited=False,
        failure=None,
        counted=False,
        secret_url_excluded_count=0,
    )


@pytest.mark.parametrize("leave_one_pending", [leave_a_document_pending, leave_a_target_pending])
def test_what_is_left_unprocessed_at_the_end_is_not_reported_as_complete(
    leave_one_pending: Callable[[World], None],
) -> None:
    world = new_world()

    def prepare(store: Any, _context: object) -> None:
        store.behavior.before("summarize", lambda: None)  # 起点の登録の後
        store.behavior.before("summarize", lambda: None)  # 認証値を除いた URL の件数
        store.behavior.before("summarize", lambda: leave_one_pending(world))  # 完了の判定

    world.run_attempt(prepare=prepare)

    assert_failed_without_finish_notice(world)
    assert world.job_body()["failure_detail"] == INCOMPLETE_EXPLORATION_DETAIL
    assert finish_outcomes(world) == [FinishOutcome.FAILED]
    assert run_of(world).status.value == "active"


# --- 実行の記録を消す時点と、時間で書くもの ---


def test_the_run_record_is_kept_until_the_finish_notice_is_accepted() -> None:
    world = new_world()
    had_record: list[bool] = []
    world.indexer.behavior.before(
        FINISH_CRAWL, lambda: had_record.append(SOURCE_ID in world.state.runs)
    )
    world.indexer.behavior.inject(FINISH_CRAWL, IndexerRejected(409, "rejected"))

    world.run_attempt()

    assert had_record == [True]
    assert world.job_body()["failure_reason"] == "finish_notice_failed"
    world.run_attempt()
    assert resume_of(world)["mode"] == "resumed"
    assert_completed_without_loss(world)


def test_the_count_and_the_last_update_are_written_while_the_crawl_runs() -> None:
    world = new_world()
    behavior = connector_of(world).behavior
    observed: list[tuple[bool, int]] = []

    def observe() -> None:
        run = run_of(world)
        observed.append((run.updated_at == world.jobs.clock.now(), run.expected_enumerated_count))

    behavior.before(FETCH, lambda: world.jobs.clock.advance(seconds=61), key="c")
    behavior.before(FETCH, observe, key="e")

    world.run_attempt()

    [(is_updated, expected_count)] = observed
    assert is_updated and expected_count >= 4


def test_resuming_extends_the_resumable_period() -> None:
    world = interrupted_world()
    world.interrupt_for(6 * DAY_SECONDS)

    def stop_after_taking_over(store: Any, _context: object) -> None:
        def kill_process() -> None:
            raise ProcessKilled

        store.behavior.before("return_skipped_to_pending", kill_process)

    assert not world.run_attempt(prepare=stop_after_taking_over)
    world.interrupt_for(6 * DAY_SECONDS)
    world.run_attempt()

    assert resume_of(world)["mode"] == "resumed"
    assert_completed_without_loss(world)


def test_document_outcomes_are_written_after_a_while_without_filling_the_batch() -> None:
    world = new_world()
    world.settings = replace(SMALL_SETTINGS, chunk_size=10, crawl_state_settle_documents=100)
    behavior = connector_of(world).behavior
    num_saved: list[int] = []
    behavior.before(FETCH, lambda: world.jobs.clock.advance(seconds=6), key="c")
    behavior.before(
        FETCH,
        lambda: num_saved.append(
            sum(d.status.value == "registered" for d in world.state.documents.values())
        ),
        key="e",
    )

    world.run_attempt()

    assert num_saved == [3]


# --- 受付と、再開の準備の確認 ---


def test_a_resume_is_not_accepted_while_a_job_holds_the_source() -> None:
    world = interrupted_world()
    world.jobs.seed_lock("job-20261113T000000Z-99999999")
    runs = copy.deepcopy(world.state.runs)
    job_ids = world.jobs.job_ids()

    result = make_admission(world.jobs).accept_manual_crawl(SOURCE_ID, resume_if_available=True)

    assert isinstance(result, LockAlreadyHeld)
    assert world.jobs.job_ids() == job_ids
    assert world.state.runs == runs


def test_a_resume_checks_the_document_limit_before_processing() -> None:
    # すべて列挙した後で中断する(再開では文書が増えないので、準備の確認だけが上限を見つける)。
    world = new_world()
    world.settings = replace(SMALL_SETTINGS, chunk_size=10)
    cancel_at_fetch(world, "d")
    world.run_attempt()
    connector_of(world).fetch_calls.clear()
    world.documents_settings = DocumentsSettings(max_enumerated_documents=2)

    world.run_attempt()

    assert world.job_body()["failure_reason"] == "enumeration_too_large"
    assert fetched_names(world) == []
    assert run_of(world).unresumable_reason == "enumeration_too_large"


def test_a_document_skipped_before_the_interruption_is_registered_by_the_resume() -> None:
    world = new_world()
    connector_of(world).behavior.inject(
        FETCH, ConnectorError.of(ErrorCategory.FETCH_PERMISSION_DENIED, "denied"), key="a"
    )
    cancel_at_fetch(world, "d")
    world.run_attempt()
    assert document_id_of("a") not in world.indexer.index

    world.run_attempt()

    assert_completed_without_loss(world)
    assert world.job_body()["registration"]["skipped_count"] == 0
    assert world.document_record_ids() == []
