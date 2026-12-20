"""`InMemoryReaders.documents`(DocumentsReader の偽物)の振る舞い。サービスのテストが前提にする。"""

from loreley_api.common.results import Ok
from loreley_api.infrastructure.opensearch import ScoredHit, ScoredPage, StoredRecord
from tests.fakes.in_memory_readers import SEARCH_UNAVAILABLE, InMemoryReaders

HIGHLIGHT_FIELD = "content.kuromoji"


def test_search_returns_the_refreshed_documents_in_id_order_without_the_content() -> None:
    readers = InMemoryReaders()
    readers.put_document("d2", source_id="s", title="second", content="body2")
    readers.put_document("d1", source_id="s", title="first", content="body1")
    readers.refresh_search()
    readers.put_document("d3", source_id="s", title="after refresh")  # 検索には見えない

    result = readers.documents.search({"from": 0, "size": 10}, highlight_field=HIGHLIGHT_FIELD)

    assert result == Ok(
        ScoredPage(
            total=2,
            hits=(
                ScoredHit("d1", {"source_id": "s", "title": "first"}, score=None, highlight=()),
                ScoredHit("d2", {"source_id": "s", "title": "second"}, score=None, highlight=()),
            ),
        )
    )


def test_search_cuts_the_window_given_by_from_and_size_and_keeps_the_total() -> None:
    readers = InMemoryReaders()
    for number in range(5):
        readers.put_document(f"d{number}", source_id="s")
    readers.refresh_search()

    result = readers.documents.search({"from": 1, "size": 2}, highlight_field=HIGHLIGHT_FIELD)

    assert isinstance(result, Ok)
    assert result.value.total == 5
    assert [hit.document_id for hit in result.value.hits] == ["d1", "d2"]


def test_search_records_the_bodies_and_can_be_scripted() -> None:
    readers = InMemoryReaders()
    body = {"query": {"match_all": {}}, "size": 1}
    readers.behavior.inject("documents.search", SEARCH_UNAVAILABLE)

    assert readers.documents.search(body, highlight_field=HIGHLIGHT_FIELD) == SEARCH_UNAVAILABLE
    assert readers.documents.requested_bodies == [body]
    assert len(readers.behavior.calls_of("documents.search")) == 1


def test_get_reads_the_latest_state_with_only_the_requested_fields() -> None:
    readers = InMemoryReaders()
    readers.put_document("d1", source_id="s", title="t", content="body")  # `refresh_search()` なし

    assert readers.documents.get("d1", ["title"]) == Ok(StoredRecord("d1", {"title": "t"}))
    assert readers.documents.get("missing", ["title"]) == Ok(None)


def test_get_can_fail_for_one_document() -> None:
    readers = InMemoryReaders()
    readers.put_document("d1", source_id="s")
    readers.fail_document("documents.get", "d1", SEARCH_UNAVAILABLE)

    assert readers.documents.get("d1", ["title"]) == SEARCH_UNAVAILABLE
