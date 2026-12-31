"""`OpenSearchCrawlStateStore` 固有の異常と、リクエストの形(crawl-state の 3.4・11章)。

両実装に共通の契約は tests/crawl_state/test_store_contract.py。ここは、実際の `OpenSearch`
クライアントの通信層をメモリ上のエミュレータに差し替えて、部分失敗・応答の喪失・版の競合・
refresh の不完全・欠けた検索結果を作る。
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from opensearchpy import OpenSearch
from opensearchpy.exceptions import ConnectionTimeout, NotFoundError

from loreley_crawler.common.errors import StoreUnavailableError, StoreUnexpectedResponseError
from loreley_crawler.crawl_state import (
    DocumentOutcome,
    DocumentStatus,
    MalformedRun,
    RunStatus,
    StoredRun,
    TakeOrder,
    TargetStatus,
)
from loreley_crawler.infrastructure.opensearch import (
    OpenSearchCrawlStateStore,
    RepositorySettings,
)
from loreley_crawler.infrastructure.opensearch.crawl_state_records import (
    document_record_id,
    run_record_id,
    target_record_id,
)
from tests.crawl_state.support import (
    REF,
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
from tests.fakes import fake_opensearch
from tests.fakes.fake_opensearch import FakeOpenSearchTransport

INDEX = "loreley-crawl-state-test"
BATCH_SIZE = 3
SCHEMA_PATH = Path(__file__).resolve().parents[5] / "infra/opensearch/schema/crawl-state.json"


@dataclass
class Harness:
    store: OpenSearchCrawlStateStore
    transport: FakeOpenSearchTransport
    reopen: Callable[[], OpenSearchCrawlStateStore]


@pytest.fixture
def harness() -> Harness:
    transport = FakeOpenSearchTransport()
    client = OpenSearch(hosts=["http://opensearch.invalid:9200"])
    client.transport = transport
    settings = RepositorySettings(scan_page_size=BATCH_SIZE, bulk_delete_batch_size=BATCH_SIZE)

    def open_store() -> OpenSearchCrawlStateStore:
        return OpenSearchCrawlStateStore(
            client, INDEX, write_batch_size=BATCH_SIZE, settings=settings
        )

    return Harness(store=open_store(), transport=transport, reopen=open_store)


def timeout() -> ConnectionTimeout:
    return ConnectionTimeout("TIMEOUT", "timed out", Exception("x"))


def pending_keys(store: OpenSearchCrawlStateStore) -> list[str]:
    targets = store.take_pending_targets(REF, limit=100, order=TakeOrder.OLDEST_FIRST)
    return [target.key for target in targets]


def bulk_action_counts(transport: FakeOpenSearchTransport) -> list[int]:
    counts = []
    for request in transport.requests_of(fake_opensearch.BULK):
        lines = [json.loads(line) for line in request.body.splitlines() if line]
        counts.append(sum(1 for line in lines if line.keys() <= {"create", "index", "delete"}))
    return counts


# --- Bulk の部分失敗 ---


@pytest.mark.parametrize(
    ("status", "error_type"),
    [
        (429, "es_rejected_execution_exception"),
        (503, "unavailable_shards_exception"),
        (403, "cluster_block_exception"),
    ],
)
def test_a_temporary_item_failure_is_reported_and_the_retry_completes(
    harness: Harness, status: int, error_type: str
) -> None:
    targets = new_targets(["a", "b", "c", "d"])
    harness.transport.fail_bulk_items(
        [target_record_id(REF.run_id, "b")], status=status, error_type=error_type
    )

    with pytest.raises(StoreUnavailableError, match="bulk_incomplete"):
        harness.store.add_targets(REF, targets)

    assert set(harness.store.add_targets(REF, targets)) == {"a", "b", "c", "d"}
    assert pending_keys(harness.store) == ["a", "b", "c", "d"]


def test_a_permanent_item_failure_is_an_unexpected_response(harness: Harness) -> None:
    harness.transport.fail_bulk_items(
        [document_record_id(REF.run_id, "a")], status=400, error_type="mapper_parsing_exception"
    )

    with pytest.raises(StoreUnexpectedResponseError, match="mapper_parsing_exception"):
        harness.store.add_documents(REF, new_documents(["a", "b"]))


def test_a_failed_settlement_keeps_the_target_pending(harness: Harness) -> None:
    harness.store.add_targets(REF, new_targets(["a"]))
    harness.transport.fail_bulk_items([target_record_id(REF.run_id, "a")])

    with pytest.raises(StoreUnavailableError, match="bulk_incomplete"):
        harness.store.settle_targets(REF, [settlement("a")])

    assert pending_keys(harness.store) == ["a"]


def test_writes_are_split_into_the_configured_batch_size(harness: Harness) -> None:
    keys = ["a", "b", "c", "d", "e", "f", "g"]
    harness.store.add_targets(REF, new_targets(keys))
    harness.store.settle_targets(REF, [settlement(key) for key in keys])

    assert bulk_action_counts(harness.transport) == [3, 3, 1, 3, 3, 1]


# --- 応答の喪失の後の再送 ---


def test_adding_documents_again_after_a_lost_response_counts_them_as_added(
    harness: Harness,
) -> None:
    documents = new_documents(["a", "b"])
    harness.transport.lose_response(fake_opensearch.BULK, timeout())

    with pytest.raises(StoreUnavailableError):
        harness.store.add_documents(REF, documents)

    assert harness.store.add_documents(REF, documents).added_count == 2


def test_settling_again_after_a_lost_response_writes_nothing_more(harness: Harness) -> None:
    harness.store.add_targets(REF, new_targets(["a"]))
    harness.store.add_documents(REF, new_documents(["d"]))
    settlements = [settlement("a", counted=True, secret_url_excluded_count=2)]
    harness.transport.lose_response(fake_opensearch.BULK, timeout(), times=1)
    with pytest.raises(StoreUnavailableError):
        harness.store.settle_targets(REF, settlements)
    harness.transport.lose_response(fake_opensearch.BULK, timeout())
    with pytest.raises(StoreUnavailableError):
        harness.store.settle_documents(REF, [registered("d")])
    bulk_requests = len(harness.transport.requests_of(fake_opensearch.BULK))

    harness.store.settle_targets(REF, settlements)
    harness.store.settle_documents(REF, [registered("d")])

    assert len(harness.transport.requests_of(fake_opensearch.BULK)) == bulk_requests
    assert harness.store.summarize(REF).secret_url_excluded_count == 2


def test_saving_the_run_again_after_a_lost_response_succeeds(harness: Harness) -> None:
    harness.transport.lose_response(fake_opensearch.INDEX, timeout())
    with pytest.raises(StoreUnavailableError):
        harness.store.save_run(run_state(), expected=None)

    saved = harness.store.save_run(run_state(), expected=None)

    assert harness.store.load_run("s1") == saved


def test_removing_the_run_again_after_a_lost_response_succeeds(harness: Harness) -> None:
    run = save_new_run(harness.store)
    harness.transport.lose_response(fake_opensearch.DELETE, timeout())
    with pytest.raises(StoreUnavailableError):
        harness.store.remove_run(run)

    harness.store.remove_run(run)

    assert harness.store.load_run("s1") is None


# --- 版の競合 ---


def test_a_conflicting_item_is_read_again_and_written(harness: Harness) -> None:
    harness.store.add_targets(REF, new_targets(["a", "b"]))
    harness.transport.fail_bulk_items(
        [target_record_id(REF.run_id, "a")],
        status=409,
        error_type="version_conflict_engine_exception",
    )

    harness.store.settle_targets(REF, [settlement("a"), settlement("b")])

    assert pending_keys(harness.store) == []
    assert bulk_action_counts(harness.transport)[1:] == [2, 1]


def test_a_conflict_that_does_not_resolve_is_reported_after_three_rounds(
    harness: Harness,
) -> None:
    harness.store.add_targets(REF, new_targets(["a"]))
    harness.transport.fail_bulk_items(
        [target_record_id(REF.run_id, "a")],
        status=409,
        error_type="version_conflict_engine_exception",
        times=None,
    )

    with pytest.raises(StoreUnavailableError, match="conflict"):
        harness.store.settle_targets(REF, [settlement("a")])

    assert bulk_action_counts(harness.transport)[1:] == [1, 1, 1]


def test_a_record_that_conflicts_on_create_but_cannot_be_read_is_an_error(
    harness: Harness,
) -> None:
    harness.transport.fail_bulk_items(
        [target_record_id(REF.run_id, "a")],
        status=409,
        error_type="version_conflict_engine_exception",
    )

    with pytest.raises(StoreUnavailableError):
        harness.store.add_targets(REF, new_targets(["a"]))


# --- 欠けた読み取り ---


def test_an_mget_item_error_is_not_read_as_a_missing_record(harness: Harness) -> None:
    harness.store.add_documents(REF, new_documents(["a"]))
    harness.transport.fail_mget_items([document_record_id(REF.run_id, "a")])

    with pytest.raises(StoreUnavailableError, match="mget_incomplete"):
        harness.store.find_document_statuses(REF, ["a"])
    with pytest.raises(StoreUnavailableError, match="mget_incomplete"):
        harness.store.settle_documents(REF, [registered("a")])


@pytest.mark.parametrize(
    "incomplete",
    [{"timed_out": True}, {"_shards": {"total": 1, "successful": 0, "failed": 1}}],
)
def test_an_incomplete_search_is_an_error(harness: Harness, incomplete: dict[str, Any]) -> None:
    harness.store.add_targets(REF, new_targets(["a"]))
    harness.transport.patch_response(fake_opensearch.SEARCH, incomplete, times=None)

    with pytest.raises(StoreUnavailableError, match="search_incomplete"):
        harness.store.summarize(REF)
    with pytest.raises(StoreUnavailableError, match="search_incomplete"):
        pending_keys(harness.store)


def missing_index_error() -> NotFoundError:
    info = {"error": {"type": "index_not_found_exception"}, "status": 404}
    return NotFoundError(404, "index_not_found_exception", info)


@pytest.mark.parametrize(
    ("operation", "call"),
    [
        (fake_opensearch.GET, lambda store: store.load_run("s1")),
        (fake_opensearch.REFRESH, lambda store: store.summarize(REF)),
        (fake_opensearch.BULK, lambda store: store.add_targets(REF, new_targets(["a"]))),
    ],
)
def test_a_missing_index_makes_the_store_unavailable(
    harness: Harness, operation: str, call: Callable[[OpenSearchCrawlStateStore], object]
) -> None:
    harness.transport.fail_on(operation, missing_index_error())

    with pytest.raises(StoreUnavailableError, match="index_not_found_exception"):
        call(harness.store)


def test_a_run_record_with_values_of_the_wrong_type_is_malformed(harness: Harness) -> None:
    run = save_new_run(harness.store)
    source = harness.transport.source_of(INDEX, run_record_id("s1"))
    assert source is not None and isinstance(run, StoredRun)

    for name, value in [
        ("attempt", "1"),
        ("max_raw_bytes", True),
        ("status", "completed"),
        ("updated_at", "yesterday"),
        ("unresumable_reason", 1),
    ]:
        harness.transport.seed(INDEX, run_record_id("s1"), {**source, name: value})

        assert isinstance(harness.store.load_run("s1"), MalformedRun), name


# --- refresh ---


@pytest.mark.parametrize(
    "shards",
    [{"total": 1, "successful": 0, "failed": 0}, {"total": 1, "successful": 1, "failed": 1}, {}],
)
def test_an_incomplete_refresh_is_an_error_and_is_tried_again(
    harness: Harness, shards: dict[str, int]
) -> None:
    harness.store.add_targets(REF, new_targets(["a"]))
    harness.transport.patch_response(fake_opensearch.REFRESH, {"_shards": shards})

    with pytest.raises(StoreUnavailableError, match="refresh_incomplete"):
        pending_keys(harness.store)

    assert pending_keys(harness.store) == ["a"]
    assert len(harness.transport.requests_of(fake_opensearch.REFRESH)) == 2


def test_a_search_refreshes_only_after_a_write_or_on_a_new_instance(harness: Harness) -> None:
    def refresh_count() -> int:
        return len(harness.transport.requests_of(fake_opensearch.REFRESH))

    pending_keys(harness.store)
    harness.store.summarize(REF)
    assert refresh_count() == 1

    harness.store.add_targets(REF, new_targets(["a"]))
    harness.store.find_target(REF, "a")
    assert refresh_count() == 1
    pending_keys(harness.store)
    harness.store.summarize(REF)
    assert refresh_count() == 2

    pending_keys(harness.reopen())
    assert refresh_count() == 3


@pytest.mark.parametrize(
    ("operation", "write"),
    [
        (fake_opensearch.BULK, lambda store: store.add_targets(REF, new_targets(["b"]))),
        (fake_opensearch.INDEX, lambda store: store.save_run(run_state(), expected=None)),
    ],
)
def test_the_search_after_a_write_that_ended_with_an_error_refreshes_first(
    harness: Harness, operation: str, write: Callable[[OpenSearchCrawlStateStore], object]
) -> None:
    harness.store.add_targets(REF, new_targets(["a"]))
    pending_keys(harness.store)
    harness.transport.lose_response(operation, timeout())
    with pytest.raises(StoreUnavailableError):
        write(harness.store)
    refreshes = len(harness.transport.requests_of(fake_opensearch.REFRESH))

    pending_keys(harness.store)

    assert len(harness.transport.requests_of(fake_opensearch.REFRESH)) == refreshes + 1


# --- 削除 ---


def test_items_are_not_deleted_when_the_run_record_cannot_be_removed(harness: Harness) -> None:
    save_new_run(harness.store)
    harness.store.add_targets(REF, new_targets(["a"]))
    harness.transport.fail_bulk_items([run_record_id("s1")])

    with pytest.raises(StoreUnavailableError, match="bulk_incomplete"):
        harness.store.delete_source("s1", limit=10)

    assert harness.store.load_run("s1") is not None
    assert pending_keys(harness.store) == ["a"]


def test_a_partial_delete_failure_is_reported_and_the_retry_completes(harness: Harness) -> None:
    harness.store.add_targets(REF, new_targets(["a", "b"]))
    harness.transport.fail_bulk_items([target_record_id(REF.run_id, "a")])

    with pytest.raises(StoreUnavailableError, match="bulk_incomplete"):
        harness.store.delete_unreferenced_items(limit=10)

    assert harness.store.delete_unreferenced_items(limit=10) == 1
    assert harness.transport.record_ids(INDEX) == []


def test_nothing_is_deleted_when_the_runs_cannot_be_listed(harness: Harness) -> None:
    save_new_run(harness.store, status=RunStatus.ACTIVE)
    harness.store.add_targets(REF, new_targets(["a"]))
    harness.transport.fail_on(fake_opensearch.CREATE_PIT, timeout())

    with pytest.raises(StoreUnavailableError):
        harness.store.delete_unreferenced_items(limit=10)

    assert len(harness.transport.record_ids(INDEX)) == 2


# --- 索引の定義との整合 ---


def exercise_every_record_shape(store: OpenSearchCrawlStateStore) -> None:
    """保存する項目と、検索・並べ替え・集計に使う項目を、すべて通す。"""
    run = save_new_run(store, status=RunStatus.UNRESUMABLE, unresumable_reason="expired")
    store.save_run(run_state(), expected=run)
    store.add_targets(REF, new_targets(["a"]))
    store.settle_targets(
        REF, [settlement("b", status=TargetStatus.SKIPPED, visited=True, failure="http_500")]
    )
    store.add_documents(REF, [new_document("d", external_id=SURROGATE_TEXT, display_name="n")])
    store.add_invalid_documents(REF, [invalid_document("")])
    store.settle_documents(REF, [registered("d")])
    store.settle_documents(REF, [DocumentOutcome("d", DocumentStatus.SKIPPED)])
    store.list_runs()
    store.take_pending_targets(REF, limit=1, order=TakeOrder.OLDEST_FIRST)
    store.take_pending_documents(REF, limit=1)
    list(store.iterate_document_ids(REF, DocumentStatus.SKIPPED))
    store.list_invalid_documents(REF, limit=1)
    store.return_skipped_to_pending(REF, limit=10)
    store.settle_documents(REF, [registered("d", extract_failed=True)])
    store.summarize(REF)
    store.delete_unreferenced_items(limit=10)
    store.delete_source("s1", limit=10)


def written_field_names(transport: FakeOpenSearchTransport) -> set[str]:
    names: set[str] = set()
    for request in transport.requests_of(fake_opensearch.INDEX):
        names |= set(request.body)
    for request in transport.requests_of(fake_opensearch.BULK):
        lines = [json.loads(line) for line in request.body.splitlines() if line]
        for line in lines:
            if not line.keys() <= {"create", "index", "delete"}:
                names |= set(line)
    return names


def queried_field_names(node: object) -> set[str]:
    """検索の本文で、絞り込み・並べ替え・集計に使う項目名。"""
    names: set[str] = set()
    if isinstance(node, list):
        for item in node:
            names |= queried_field_names(item)
        return names
    if not isinstance(node, dict):
        return names
    for key, value in node.items():
        if key == "sort":
            names |= {name for entry in value for name in entry}
        elif key == "field":
            names.add(value)
        elif key in ("term", "terms") and "field" not in value:
            names |= set(value)
        else:
            names |= queried_field_names(value)
    return names


def test_the_index_definition_accepts_every_written_field_and_can_search_the_queried_ones(
    harness: Harness,
) -> None:
    mappings = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))["mappings"]
    properties = mappings["properties"]

    exercise_every_record_shape(harness.store)

    assert mappings["dynamic"] == "strict"
    assert written_field_names(harness.transport) == set(properties)
    queried = set()
    for request in harness.transport.requests_of(fake_opensearch.SEARCH):
        queried |= queried_field_names(request.body)
    not_searchable = {name for name, spec in properties.items() if spec.get("index") is False}
    assert queried <= set(properties)
    assert not queried & not_searchable


# --- 文書の ID の走査の PIT 期限切れ(crawl-state の 3.4) ---

DOCUMENT_IDS = [f"doc-{number:02d}" for number in range(2 * BATCH_SIZE + 2)]


def save_registered_documents(store: OpenSearchCrawlStateStore) -> None:
    store.add_documents(REF, new_documents(DOCUMENT_IDS))
    store.settle_documents(REF, [registered(document_id) for document_id in DOCUMENT_IDS])


def test_an_expired_point_in_time_continues_after_the_ids_already_returned(
    harness: Harness,
) -> None:
    save_registered_documents(harness.store)
    returned: list[str] = []

    # 呼び出し側がどのページの処理にも、PIT の有効期間より長くかかる。
    for page in harness.store.iterate_document_ids(REF, DocumentStatus.REGISTERED):
        returned.extend(page)
        harness.transport.expire_pits()

    assert returned == DOCUMENT_IDS
    assert harness.transport.open_pit_ids == []


def test_a_point_in_time_that_expires_before_any_page_is_an_error(harness: Harness) -> None:
    save_registered_documents(harness.store)
    body = {"error": {"root_cause": [{"type": "search_context_missing_exception"}]}}
    harness.transport.fail_on(
        fake_opensearch.SEARCH,
        NotFoundError(404, "search_phase_execution_exception", body),
        times=None,
    )

    with pytest.raises(StoreUnavailableError) as raised:
        document_ids_of(harness.store, REF, DocumentStatus.REGISTERED)

    assert raised.value.reason == "pit_expired"
