"""クロール状態の掃除(crawl-state の 8章。`CrawlStateCleaner`)。"""

import logging
from datetime import timedelta

import pytest

from loreley_crawler.common.errors import StoreUnavailableError
from loreley_crawler.crawl import CrawlStateCleaner
from loreley_crawler.crawl_state import (
    Compatibility,
    NewDocument,
    RunRef,
    RunState,
    RunStatus,
)
from tests.fakes.clock import DEFAULT_NOW, FixedClock
from tests.fakes.crawl_state_store import MemoryCrawlStateStore

MAX_AGE_SECONDS = 7 * 24 * 60 * 60
NUM_DOCUMENTS = 5


def never_stop() -> bool:
    return False


def make_cleaner(store: MemoryCrawlStateStore, clock: FixedClock) -> CrawlStateCleaner:
    return CrawlStateCleaner(
        store=store, clock=clock, resume_max_age_seconds=MAX_AGE_SECONDS, delete_batch_size=2
    )


def seed_run(
    store: MemoryCrawlStateStore, source_id: str = "docs", run_id: str = "job-1"
) -> RunRef:
    ref = RunRef(source_id, run_id)
    state = RunState(
        ref=ref,
        job_id=run_id,
        attempt=1,
        status=RunStatus.ACTIVE,
        unresumable_reason=None,
        compatibility=Compatibility(1, "file_system", "digest", False, False, 100),
        started_at=DEFAULT_NOW,
        updated_at=DEFAULT_NOW,
        expected_enumerated_count=0,
    )
    store.save_run(state, expected=store.load_run(source_id))
    return ref


def seed_documents(store: MemoryCrawlStateStore, ref: RunRef) -> None:
    store.add_documents(
        ref,
        [NewDocument(f"id-{i}", f"name-{i}", f"name-{i}", None, None, i) for i in range(5)],
    )


def document_refs(store: MemoryCrawlStateStore) -> list[RunRef]:
    return [ref for ref, _ in store.data.documents]


def state_of(store: MemoryCrawlStateStore, source_id: str = "docs") -> RunState:
    state, _version = store.data.runs[source_id]
    assert state is not None
    return state


def test_the_items_of_an_active_run_are_kept() -> None:
    store, clock = MemoryCrawlStateStore(), FixedClock()
    seed_documents(store, seed_run(store))
    clock.advance(seconds=MAX_AGE_SECONDS)

    assert make_cleaner(store, clock)(never_stop) is False

    assert len(document_refs(store)) == NUM_DOCUMENTS
    assert state_of(store).status is RunStatus.ACTIVE


def test_the_items_of_a_removed_or_replaced_run_are_deleted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    store, clock = MemoryCrawlStateStore(), FixedClock()
    seed_documents(store, seed_run(store, "docs", "job-1"))
    current = seed_run(store, "docs", "job-2")  # 置き換え
    seed_documents(store, current)
    finished = seed_run(store, "other", "job-3")
    seed_documents(store, finished)
    finished_run = store.load_run("other")
    store.remove_run(finished_run)  # 完了

    with caplog.at_level(logging.INFO):
        assert make_cleaner(store, clock)(never_stop) is False

    assert set(document_refs(store)) == {current}
    assert "deleted crawl state: items=10 has_leftover=False" in caplog.text


def test_an_expired_run_becomes_unresumable_and_its_items_are_deleted() -> None:
    store, clock = MemoryCrawlStateStore(), FixedClock()
    seed_documents(store, seed_run(store))
    clock.advance(seconds=MAX_AGE_SECONDS + 1)

    make_cleaner(store, clock)(never_stop)

    state = state_of(store)
    assert (state.status, state.unresumable_reason) == (RunStatus.UNRESUMABLE, "expired")
    assert state.updated_at == DEFAULT_NOW
    assert document_refs(store) == []


def test_the_leftover_of_a_time_slice_is_continued_by_the_next_call() -> None:
    store, clock = MemoryCrawlStateStore(), FixedClock()
    ref = seed_run(store)
    seed_documents(store, ref)
    store.remove_run(store.load_run("docs"))
    cleaner = make_cleaner(store, clock)
    # 1 回目の削除の間に、時間の上限を超える。
    store.behavior.before("delete_unreferenced_items", lambda: clock.advance(seconds=11))

    assert cleaner(never_stop) is True
    assert len(document_refs(store)) == NUM_DOCUMENTS - 2

    assert cleaner(never_stop) is False
    assert document_refs(store) == []


def test_a_stop_request_leaves_the_rest() -> None:
    store, clock = MemoryCrawlStateStore(), FixedClock()
    seed_documents(store, seed_run(store))
    store.remove_run(store.load_run("docs"))
    answers = iter([False, True])

    assert make_cleaner(store, clock)(lambda: next(answers)) is True

    assert len(document_refs(store)) == NUM_DOCUMENTS - 2


@pytest.mark.parametrize("operation", ["list_runs", "delete_unreferenced_items"])
def test_a_store_failure_is_logged_and_left_for_the_next_chance(
    operation: str, caplog: pytest.LogCaptureFixture
) -> None:
    store, clock = MemoryCrawlStateStore(), FixedClock()
    store.behavior.inject(operation, StoreUnavailableError("secret detail"))

    with caplog.at_level(logging.WARNING):
        assert make_cleaner(store, clock)(never_stop) is False

    assert "could not clean up the crawl state: error=StoreUnavailableError" in caplog.text
    assert "secret detail" not in caplog.text


def test_the_clock_of_the_expiry_is_the_last_update() -> None:
    store, clock = MemoryCrawlStateStore(), FixedClock()
    seed_run(store)
    clock.advance(seconds=timedelta(days=7).total_seconds())

    make_cleaner(store, clock)(never_stop)

    assert state_of(store).status is RunStatus.ACTIVE
