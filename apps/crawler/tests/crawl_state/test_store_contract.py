"""`CrawlStateStore` の契約テスト。同じテストを、2 つの実装に流す(crawl-state の 3.2・3.3・11章)。

- `in_memory`: `MemoryCrawlStateStore`(tests/fakes)
- `opensearch`: `OpenSearchCrawlStateStore`。通信層だけをメモリ上のエミュレータに差し替えた、
  実際の `OpenSearch` クライアントで動かす(検索は refresh するまで書き込みが見えない)

まとめ書き・ページの境目を通すため、どちらも 1 回の件数を小さくする。OpenSearch 固有の異常は
tests/infrastructure/opensearch/test_crawl_state_store.py。
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

import pytest
from opensearchpy import OpenSearch

from loreley_crawler.common.errors import StoreUnavailableError, StoreUnexpectedResponseError
from loreley_crawler.crawl_state import (
    AddedDocuments,
    CrawlStateStore,
    DocumentOutcome,
    DocumentRecordMissingError,
    DocumentStatus,
    KnownTarget,
    MalformedRun,
    PendingDocument,
    RegisteredChange,
    RunStatus,
    RunTotals,
    StoredRun,
    TakeOrder,
    TargetStatus,
)
from loreley_crawler.infrastructure.opensearch import (
    OpenSearchCrawlStateStore,
    RepositorySettings,
)
from tests.crawl_state.support import (
    OTHER_RUN,
    OTHER_SOURCE,
    REF,
    STARTED_AT,
    SURROGATE_TEXT,
    document_ids_of,
    invalid_document,
    new_document,
    new_documents,
    new_targets,
    registered,
    run_state,
    save_new_run,
    settlement,
)
from tests.fakes.crawl_state_store import MemoryCrawlStateStore
from tests.fakes.fake_opensearch import FakeOpenSearchTransport

INDEX = "loreley-crawl-state-test"
BATCH_SIZE = 3


@dataclass
class Harness:
    store: CrawlStateStore
    # 同じ記録を読み書きする別のインスタンス(プロセスを作り直した後)。
    reopen: Callable[[], CrawlStateStore]
    corrupt_run: Callable[[str], None]


def make_memory_harness() -> Harness:
    store = MemoryCrawlStateStore(page_size=BATCH_SIZE)
    return Harness(store=store, reopen=store.reopen, corrupt_run=store.corrupt_run)


def make_opensearch_harness() -> Harness:
    transport = FakeOpenSearchTransport()
    client = OpenSearch(hosts=["http://opensearch.invalid:9200"])
    client.transport = transport
    settings = RepositorySettings(scan_page_size=BATCH_SIZE, bulk_delete_batch_size=BATCH_SIZE)

    def open_store() -> CrawlStateStore:
        return OpenSearchCrawlStateStore(
            client, INDEX, write_batch_size=BATCH_SIZE, settings=settings
        )

    def corrupt_run(source_id: str) -> None:
        transport.seed(INDEX, f"run-{source_id}", {"record_type": "run", "source_id": source_id})

    return Harness(store=open_store(), reopen=open_store, corrupt_run=corrupt_run)


@pytest.fixture(params=["in_memory", "opensearch"])
def harness(request: pytest.FixtureRequest) -> Harness:
    return make_memory_harness() if request.param == "in_memory" else make_opensearch_harness()


@pytest.fixture
def store(harness: Harness) -> CrawlStateStore:
    return harness.store


def pending_keys(
    store: CrawlStateStore, *, limit: int, order: TakeOrder = TakeOrder.OLDEST_FIRST
) -> list[str]:
    return [t.key for t in store.take_pending_targets(REF, limit=limit, order=order)]


# --- 実行 ---


def test_a_source_without_a_run_record_has_no_run(store: CrawlStateStore) -> None:
    assert store.load_run("s1") is None
    assert store.list_runs() == []


def test_a_saved_run_is_loaded_with_the_same_values(store: CrawlStateStore) -> None:
    state = run_state(unresumable_reason="expired", status=RunStatus.UNRESUMABLE)

    saved = store.save_run(state, expected=None)

    assert saved.state == state
    assert store.load_run("s1") == saved
    assert store.list_runs() == [saved]


def test_the_times_of_a_run_keep_millisecond_precision_in_utc(store: CrawlStateStore) -> None:
    local_time = datetime(2026, 12, 31, 10, 2, 3, 456789, tzinfo=timezone(timedelta(hours=9)))

    store.save_run(run_state(updated_at=local_time), expected=None)

    loaded = store.load_run("s1")
    assert isinstance(loaded, StoredRun)
    assert loaded.state.updated_at == STARTED_AT
    assert loaded.state.started_at == STARTED_AT


def test_saving_over_the_read_version_replaces_the_run(store: CrawlStateStore) -> None:
    first = save_new_run(store)

    second = store.save_run(run_state(job_id="job-2", attempt=2), expected=first)

    assert store.load_run("s1") == second
    assert second.state.job_id == "job-2"


def test_saving_over_a_stale_version_with_other_content_is_a_conflict(
    store: CrawlStateStore,
) -> None:
    first = save_new_run(store)
    second = store.save_run(run_state(attempt=2), expected=first)

    with pytest.raises(StoreUnavailableError, match="conflict"):
        store.save_run(run_state(attempt=3), expected=first)
    with pytest.raises(StoreUnavailableError, match="conflict"):
        store.save_run(run_state(attempt=3), expected=None)

    assert store.load_run("s1") == second


def test_saving_the_same_run_again_succeeds(store: CrawlStateStore) -> None:
    first = store.save_run(run_state(), expected=None)
    assert store.save_run(run_state(), expected=None) == first

    second = store.save_run(run_state(attempt=2), expected=first)
    assert store.save_run(run_state(attempt=2), expected=first) == second


def test_a_run_record_that_cannot_be_read_is_reported_and_can_be_replaced(
    harness: Harness,
) -> None:
    store = harness.store
    save_new_run(store)
    save_new_run(store, OTHER_SOURCE)
    harness.corrupt_run("s1")

    malformed = store.load_run("s1")

    assert isinstance(malformed, MalformedRun)
    assert [run.state.ref for run in store.list_runs()] == [OTHER_SOURCE]
    saved = store.save_run(run_state(OTHER_RUN), expected=malformed)
    assert store.load_run("s1") == saved


def test_a_removed_run_is_gone_and_removing_it_again_succeeds(store: CrawlStateStore) -> None:
    run = save_new_run(store)

    store.remove_run(run)
    store.remove_run(run)

    assert store.load_run("s1") is None
    assert store.list_runs() == []


def test_a_run_changed_since_it_was_read_is_not_removed(store: CrawlStateStore) -> None:
    first = save_new_run(store)
    second = store.save_run(run_state(attempt=2), expected=first)

    with pytest.raises(StoreUnavailableError, match="conflict"):
        store.remove_run(first)

    assert store.load_run("s1") == second


# --- 探索対象 ---


def test_added_targets_are_pending_and_adding_them_again_gives_the_same_result(
    store: CrawlStateStore,
) -> None:
    targets = new_targets(["a", "b", "c", "d", "a"])

    assert set(store.add_targets(REF, targets)) == {"a", "b", "c", "d"}
    assert set(store.add_targets(REF, targets)) == {"a", "b", "c", "d"}
    assert pending_keys(store, limit=10, order=TakeOrder.OLDEST_FIRST) == [
        "a",
        "b",
        "c",
        "d",
    ]


def test_adding_a_settled_target_does_not_return_it_to_pending(store: CrawlStateStore) -> None:
    store.add_targets(REF, new_targets(["a", "b"]))
    store.settle_targets(REF, [settlement("a")])

    assert set(store.add_targets(REF, new_targets(["a", "b", "c"], first_seq=10))) == {"b", "c"}

    assert store.find_target(REF, "a") == KnownTarget(TargetStatus.DONE, False, None)
    assert pending_keys(store, limit=10, order=TakeOrder.OLDEST_FIRST) == ["b", "c"]


def test_a_target_that_was_never_added_is_not_found(store: CrawlStateStore) -> None:
    store.add_targets(REF, new_targets(["a"]))

    assert store.find_target(REF, "b") is None
    assert store.find_target(OTHER_RUN, "a") is None


def test_keys_with_lone_surrogates_are_returned_unchanged(store: CrawlStateStore) -> None:
    store.add_targets(REF, new_targets([SURROGATE_TEXT]))

    assert pending_keys(store, limit=1, order=TakeOrder.OLDEST_FIRST) == [SURROGATE_TEXT]
    assert store.find_target(REF, SURROGATE_TEXT) is not None


@pytest.mark.parametrize(
    ("order", "expected"),
    [
        (TakeOrder.OLDEST_FIRST, ["a", "b", "c", "d"]),
        (TakeOrder.NEWEST_FIRST, ["e", "d", "c", "b"]),
    ],
)
def test_pending_targets_are_taken_in_the_order_of_seq_up_to_the_limit(
    store: CrawlStateStore, order: TakeOrder, expected: list[str]
) -> None:
    store.add_targets(REF, new_targets(["a", "b", "c", "d", "e"]))

    assert pending_keys(store, limit=4, order=order) == expected
    # 取り出しは状態を変えない。
    assert pending_keys(store, limit=4, order=order) == expected


def test_settling_records_the_outcome_of_a_pending_or_unknown_target(
    store: CrawlStateStore,
) -> None:
    store.add_targets(REF, new_targets(["a"]))
    settlements = [
        settlement("a", status=TargetStatus.SKIPPED, visited=True, failure="http_500"),
        settlement("b", seq=2, visited=True, counted=True, secret_url_excluded_count=2),
    ]

    store.settle_targets(REF, settlements)
    store.settle_targets(REF, settlements)

    assert store.find_target(REF, "a") == KnownTarget(TargetStatus.SKIPPED, True, "http_500")
    assert store.find_target(REF, "b") == KnownTarget(TargetStatus.DONE, True, None)
    totals = store.summarize(REF)
    assert (totals.pending_targets, totals.counted_targets) == (0, 1)
    assert (totals.secret_url_excluded_count, totals.max_seq) == (2, 2)


def test_a_settled_target_is_not_changed_by_another_settlement(store: CrawlStateStore) -> None:
    store.settle_targets(REF, [settlement("visited", visited=True)])
    store.settle_targets(REF, [settlement("unvisited", seq=2)])

    store.settle_targets(
        REF,
        [
            settlement("visited", status=TargetStatus.SKIPPED, visited=True, counted=True),
            settlement("unvisited", status=TargetStatus.SKIPPED, counted=True),
        ],
    )

    assert store.find_target(REF, "visited") == KnownTarget(TargetStatus.DONE, True, None)
    assert store.find_target(REF, "unvisited") == KnownTarget(TargetStatus.DONE, False, None)
    assert store.summarize(REF).counted_targets == 0


def test_a_visit_replaces_a_settlement_made_without_a_response(store: CrawlStateStore) -> None:
    store.settle_targets(
        REF,
        [
            settlement(
                "a",
                seq=1,
                status=TargetStatus.SKIPPED,
                failure="connection",
                counted=True,
                secret_url_excluded_count=1,
            )
        ],
    )
    visit = settlement("a", seq=9, visited=True, secret_url_excluded_count=2)

    store.settle_targets(REF, [visit])
    store.settle_targets(REF, [visit])

    assert store.find_target(REF, "a") == KnownTarget(TargetStatus.DONE, True, None)
    totals = store.summarize(REF)
    assert (totals.counted_targets, totals.secret_url_excluded_count) == (1, 3)
    assert totals.max_seq == 1


def test_two_settlements_of_one_key_in_a_call_follow_the_same_rule(
    store: CrawlStateStore,
) -> None:
    store.settle_targets(
        REF,
        [
            settlement("a", status=TargetStatus.SKIPPED, counted=True),
            settlement("a", visited=True),
            settlement("a", status=TargetStatus.SKIPPED, visited=True),
        ],
    )

    assert store.find_target(REF, "a") == KnownTarget(TargetStatus.DONE, True, None)
    assert store.summarize(REF).counted_targets == 1


# --- 文書 ---


def test_added_documents_are_pending_with_all_their_values(store: CrawlStateStore) -> None:
    plain = new_document("d1", seq=2, size_hint=None)
    surrogate = new_document("d2", seq=1, external_id=SURROGATE_TEXT, display_name="表示名")

    added = store.add_documents(REF, [plain, surrogate])

    assert added == AddedDocuments(added_count=2, collided=None)
    assert store.take_pending_documents(REF, limit=10) == [
        PendingDocument(**vars(surrogate)),
        PendingDocument(**vars(plain)),
    ]


def test_adding_the_same_documents_again_counts_the_same(store: CrawlStateStore) -> None:
    documents = new_documents(["a", "b", "c", "d"])

    assert store.add_documents(REF, documents).added_count == 4
    assert store.add_documents(REF, documents).added_count == 4
    assert store.summarize(REF).pending_documents == 4


def test_a_document_found_again_later_is_a_duplicate_and_is_not_reset(
    store: CrawlStateStore,
) -> None:
    store.add_documents(REF, [new_document("a", seq=1)])
    store.settle_documents(REF, [registered("a")])

    added = store.add_documents(REF, [new_document("a", seq=5)])

    assert added == AddedDocuments(added_count=0, collided=None)
    assert store.find_document_statuses(REF, ["a"]) == {"a": DocumentStatus.REGISTERED}
    assert store.summarize(REF).max_seq == 1


def test_a_different_external_id_for_the_same_document_id_is_a_collision(
    store: CrawlStateStore,
) -> None:
    store.add_documents(REF, [new_document("a", seq=1, external_id="first")])
    colliding = new_document("a", seq=2, external_id="second")

    added = store.add_documents(REF, [new_document("b", seq=3), colliding])

    assert added == AddedDocuments(added_count=1, collided=colliding)
    [first, _] = store.take_pending_documents(REF, limit=10)
    assert first.external_id == "first"


def test_duplicates_and_collisions_within_one_call_follow_the_same_rule(
    store: CrawlStateStore,
) -> None:
    colliding = new_document("a", seq=3, external_id="other")

    added = store.add_documents(
        REF, [new_document("a", seq=1), new_document("a", seq=2), colliding]
    )

    assert added == AddedDocuments(added_count=1, collided=colliding)


def test_invalid_documents_are_kept_apart_from_the_enumerated_ones(
    store: CrawlStateStore,
) -> None:
    documents = [
        invalid_document(SURROGATE_TEXT, seq=2),
        invalid_document("", seq=1),
        invalid_document("/c", seq=3),
    ]

    store.add_invalid_documents(REF, documents)
    store.add_invalid_documents(REF, [invalid_document("", seq=9)])

    assert store.list_invalid_documents(REF, limit=2) == [documents[1], documents[0]]
    totals = store.summarize(REF)
    assert (totals.invalid, totals.enumerated, totals.max_seq) == (3, 0, 3)
    assert store.take_pending_documents(REF, limit=10) == []


def test_pending_documents_are_taken_oldest_first_up_to_the_limit(
    store: CrawlStateStore,
) -> None:
    store.add_documents(REF, new_documents(["e", "d", "c", "b", "a"]))

    taken = store.take_pending_documents(REF, limit=4)

    assert [document.document_id for document in taken] == ["e", "d", "c", "b"]
    assert store.take_pending_documents(REF, limit=4) == taken


def test_settling_documents_records_the_status_and_the_registration_result(
    store: CrawlStateStore,
) -> None:
    store.add_documents(REF, new_documents(["a", "b", "c", "d", "e", "f"]))
    outcomes = [
        registered("a", RegisteredChange.CREATED),
        registered("b", RegisteredChange.UPDATED, extract_failed=True),
        registered("c", RegisteredChange.UNCHANGED),
        DocumentOutcome("d", DocumentStatus.OVERSIZE),
        DocumentOutcome("e", DocumentStatus.SKIPPED),
    ]

    store.settle_documents(REF, outcomes)
    store.settle_documents(REF, outcomes)

    assert store.summarize(REF) == RunTotals(
        pending_targets=0,
        pending_retry_targets=0,
        counted_targets=0,
        secret_url_excluded_count=0,
        pending_documents=1,
        created=1,
        updated=1,
        unchanged=1,
        extract_failed=1,
        skipped=1,
        oversize=1,
        invalid=0,
        max_seq=6,
    )
    assert store.summarize(REF).enumerated == 6
    assert store.find_document_statuses(REF, ["a", "d", "e", "f", "unknown"]) == {
        "a": DocumentStatus.REGISTERED,
        "d": DocumentStatus.OVERSIZE,
        "e": DocumentStatus.SKIPPED,
        "f": DocumentStatus.PENDING,
    }


def test_a_document_can_be_returned_to_pending(store: CrawlStateStore) -> None:
    store.add_documents(REF, new_documents(["a"]))
    store.settle_documents(REF, [registered("a", extract_failed=True)])

    store.settle_documents(REF, [DocumentOutcome("a", DocumentStatus.PENDING)])

    totals = store.summarize(REF)
    assert (totals.pending_documents, totals.created, totals.extract_failed) == (1, 0, 0)
    assert [d.document_id for d in store.take_pending_documents(REF, limit=10)] == ["a"]


def test_settling_an_unrecorded_document_fails_without_creating_it(
    store: CrawlStateStore,
) -> None:
    store.add_documents(REF, new_documents(["a"]))

    with pytest.raises(DocumentRecordMissingError) as raised:
        store.settle_documents(REF, [registered("missing")])

    assert isinstance(raised.value, StoreUnexpectedResponseError)
    assert store.find_document_statuses(REF, ["missing"]) == {}
    assert store.summarize(REF).enumerated == 1


def test_document_ids_of_a_status_are_iterated_in_pages_oldest_first(
    store: CrawlStateStore,
) -> None:
    document_ids = ["g", "f", "e", "d", "c", "b", "a"]
    store.add_documents(REF, new_documents(document_ids))
    store.add_documents(OTHER_RUN, new_documents(["x"]))

    pages = list(store.iterate_document_ids(REF, DocumentStatus.PENDING))

    assert [len(page) for page in pages] == [3, 3, 1]
    assert [document_id for page in pages for document_id in page] == document_ids
    assert list(store.iterate_document_ids(REF, DocumentStatus.REGISTERED)) == []


def test_writes_during_the_iteration_do_not_change_the_iterated_ids(
    store: CrawlStateStore,
) -> None:
    store.add_documents(REF, new_documents(["a", "b", "c", "d", "e"]))
    iterated: list[str] = []

    for page in store.iterate_document_ids(REF, DocumentStatus.PENDING):
        iterated += page
        store.settle_documents(REF, [registered(document_id) for document_id in page])

    assert iterated == ["a", "b", "c", "d", "e"]
    assert document_ids_of(store, REF, DocumentStatus.PENDING) == []


def test_invalid_documents_have_no_ids_to_iterate(store: CrawlStateStore) -> None:
    with pytest.raises(ValueError):
        list(store.iterate_document_ids(REF, DocumentStatus.INVALID))


@pytest.mark.parametrize(
    "call",
    [
        lambda store: store.take_pending_targets(REF, limit=0, order=TakeOrder.OLDEST_FIRST),
        lambda store: store.take_pending_documents(REF, limit=0),
        lambda store: store.list_invalid_documents(REF, limit=0),
        lambda store: store.return_skipped_to_pending(REF, limit=0),
        lambda store: store.delete_unreferenced_items(limit=0),
        lambda store: store.delete_source("s1", limit=0),
    ],
)
def test_a_limit_below_one_is_rejected(
    store: CrawlStateStore, call: Callable[[CrawlStateStore], object]
) -> None:
    with pytest.raises(ValueError):
        call(store)


# --- 再開・集計 ---


def test_skipped_targets_and_documents_return_to_pending_in_limited_steps(
    store: CrawlStateStore,
) -> None:
    store.settle_targets(
        REF,
        [
            settlement(
                "skipped",
                status=TargetStatus.SKIPPED,
                visited=True,
                failure="http_500",
                counted=True,
                secret_url_excluded_count=1,
            ),
            settlement("done", seq=2, visited=True, counted=True),
            settlement("also-skipped", seq=3, status=TargetStatus.SKIPPED),
        ],
    )
    store.add_documents(REF, new_documents(["a", "b", "c"], first_seq=4))
    store.settle_documents(
        REF,
        [
            DocumentOutcome("a", DocumentStatus.SKIPPED),
            registered("b"),
            DocumentOutcome("c", DocumentStatus.SKIPPED),
        ],
    )

    steps = []
    while (returned := store.return_skipped_to_pending(REF, limit=3)) > 0:
        steps.append(returned)

    assert steps == [3, 1]
    assert store.find_target(REF, "skipped") == KnownTarget(TargetStatus.PENDING, False, None)
    assert pending_keys(store, limit=10, order=TakeOrder.OLDEST_FIRST) == [
        "skipped",
        "also-skipped",
    ]
    totals = store.summarize(REF)
    assert (totals.counted_targets, totals.secret_url_excluded_count) == (1, 0)
    assert (totals.pending_documents, totals.skipped, totals.created) == (2, 0, 1)


def test_returned_items_are_marked_as_retries_until_they_are_settled_again(
    store: CrawlStateStore,
) -> None:
    store.add_targets(REF, new_targets(["skipped", "fresh"]))
    store.settle_targets(REF, [settlement("skipped", status=TargetStatus.SKIPPED)])
    store.add_documents(REF, new_documents(["a", "b"], first_seq=3))
    store.settle_documents(REF, [DocumentOutcome("a", DocumentStatus.SKIPPED)])
    store.return_skipped_to_pending(REF, limit=10)

    def marks() -> tuple[dict[str, bool], dict[str, bool]]:
        targets = store.take_pending_targets(REF, limit=10, order=TakeOrder.OLDEST_FIRST)
        documents = store.take_pending_documents(REF, limit=10)
        return (
            {target.key: target.is_retry for target in targets},
            {document.document_id: document.is_retry for document in documents},
        )

    expected = ({"skipped": True, "fresh": False}, {"a": True, "b": False})
    assert marks() == expected
    # 件数に入るのは、戻した対象だけ(`fresh` と文書は数えない)。
    assert store.summarize(REF).pending_retry_targets == 1
    added = store.add_targets(REF, new_targets(["skipped", "fresh", "new"], first_seq=10))
    assert {key: target.is_retry for key, target in added.items()} == {
        "skipped": True,
        "fresh": False,
        "new": False,
    }
    # 追加し直しても、次の戻しがあっても、印は変わらない。
    store.add_documents(REF, new_documents(["a"], first_seq=20))
    assert store.return_skipped_to_pending(REF, limit=10) == 0
    assert marks()[1] == expected[1]

    store.settle_targets(REF, [settlement("skipped")])
    store.settle_documents(REF, [DocumentOutcome("a", DocumentStatus.PENDING)])
    assert marks() == ({"fresh": False, "new": False}, {"a": False, "b": False})
    assert store.summarize(REF).pending_retry_targets == 0


def test_the_totals_of_a_run_without_records_are_all_zero(store: CrawlStateStore) -> None:
    store.add_targets(OTHER_RUN, new_targets(["a"]))
    store.add_documents(OTHER_RUN, new_documents(["a"]))
    save_new_run(store)

    assert store.summarize(REF) == RunTotals(*[0] * 13)


# --- 前の書き込みが見える ---


def test_a_new_instance_sees_the_writes_of_the_previous_one(harness: Harness) -> None:
    store = harness.store
    run = save_new_run(store)
    store.add_targets(REF, new_targets(["a", "b"]))
    store.settle_targets(REF, [settlement("a")])
    store.add_documents(REF, new_documents(["d"], first_seq=3))

    reopened = harness.reopen()

    assert reopened.list_runs() == [run]
    totals = reopened.summarize(REF)
    assert (totals.pending_targets, totals.pending_documents, totals.max_seq) == (1, 1, 3)
    assert pending_keys(reopened, limit=10) == ["b"]
    assert document_ids_of(harness.reopen(), REF, DocumentStatus.PENDING) == ["d"]


def test_each_read_reflects_the_writes_made_just_before_it(store: CrawlStateStore) -> None:
    store.add_targets(REF, new_targets(["a"]))
    assert store.summarize(REF).pending_targets == 1

    store.add_targets(REF, new_targets(["b"], first_seq=2))
    assert store.summarize(REF).pending_targets == 2

    store.settle_targets(REF, [settlement("a")])
    assert pending_keys(store, limit=10, order=TakeOrder.OLDEST_FIRST) == ["b"]


# --- 削除 ---


def add_items(store: CrawlStateStore, *refs: object) -> None:
    for ref in refs:
        store.add_targets(ref, new_targets(["t1", "t2"]))
        store.add_documents(ref, new_documents(["d1"], first_seq=3))
        store.add_invalid_documents(ref, [invalid_document("", seq=4)])


def item_count(store: CrawlStateStore, ref: object) -> int:
    totals = store.summarize(ref)
    return totals.pending_targets + totals.pending_documents + totals.invalid


def delete_all(delete: Callable[[], int]) -> int:
    total = 0
    while (deleted := delete()) > 0:
        total += deleted
    return total


def test_only_the_items_of_active_runs_are_kept_by_the_cleanup(store: CrawlStateStore) -> None:
    replaced = OTHER_RUN
    unresumable = OTHER_SOURCE
    without_run = replace(OTHER_SOURCE, source_id="s3", run_id="run-d")
    save_new_run(store, REF)
    save_new_run(store, unresumable, status=RunStatus.UNRESUMABLE, unresumable_reason="expired")
    add_items(store, REF, replaced, unresumable, without_run)

    deleted = delete_all(lambda: store.delete_unreferenced_items(limit=5))

    assert deleted == 12
    assert item_count(store, REF) == 4
    assert [item_count(store, ref) for ref in (replaced, unresumable, without_run)] == [0, 0, 0]
    # 再開できない実行の記録は、理由を示すために残す。
    assert len(store.list_runs()) == 2


def test_deleting_a_source_removes_the_run_record_first(harness: Harness) -> None:
    store = harness.store
    save_new_run(store, REF)
    other = save_new_run(store, OTHER_SOURCE)
    add_items(store, REF, OTHER_RUN, OTHER_SOURCE)

    first_step = store.delete_source("s1", limit=3)

    assert first_step == 3
    assert store.load_run("s1") is None
    rest = delete_all(lambda: harness.reopen().delete_source("s1", limit=3))
    assert first_step + rest == 8
    assert item_count(store, REF) == item_count(store, OTHER_RUN) == 0
    assert item_count(store, OTHER_SOURCE) == 4
    assert store.list_runs() == [other]


def test_deleting_a_source_without_records_does_nothing(store: CrawlStateStore) -> None:
    assert store.delete_source("s1", limit=10) == 0
    assert store.delete_unreferenced_items(limit=10) == 0
