"""SEP-01 の `DocumentSearchService`(SD' 4.5・5.1。SC 13.1・13.5)。

偽の Reader の `documents.search` は、本文の `query`・`sort`・`_source.excludes` を読まない
(台本どおりの `ScoredPage` を返す)。クエリの意味と `_source` の絞り込みは `tests/search/query` が
確かめるので、ここでは本文が `build_search_body` と同じ辞書であることと、結果の扱いを確かめる。
"""

import logging

import pytest

from loreley_api.common.concurrency import CATEGORY_SEARCH
from loreley_api.common.results import Failed, Ok
from loreley_api.infrastructure.opensearch import ScoredHit, ScoredPage
from loreley_api.search.base.errors import SearchUnavailableError
from loreley_api.search.base.models import HighlightMarks, SearchHit, SearchPage
from loreley_api.search.dependencies import build_search_dependencies
from loreley_api.search.query.builder import build_search_body
from loreley_api.search.services.document_search import DocumentSearchService
from tests.fakes.in_memory_readers import (
    SEARCH_TIMEOUT,
    SEARCH_UNAVAILABLE,
    STORE_UNAVAILABLE,
    InMemoryReaders,
)
from tests.fakes.inline_runner import InlineRunner
from tests.search.factories import (
    ALL_SOURCES,
    HIGHLIGHT_MARKS,
    SENTINEL,
    make_search_dependencies,
    make_search_readers,
    marked,
    search_criteria,
)
from tests.search.services.log_checks import assert_no_extra_or_exception_info, error_records

pytestmark = pytest.mark.anyio


@pytest.fixture
def service(readers: InMemoryReaders, inline_runner: InlineRunner) -> DocumentSearchService:
    return make_search_dependencies(readers, inline_runner).document_search


def hit(document_id: str, **source: object) -> ScoredHit:
    """読める行(`source_id`・`index_status` がある)。`source` で上書き・追加する。"""
    stored: dict[str, object] = {
        "source_id": "docs",
        "title": f"title of {document_id}",
        "index_status": "indexed",
    }
    stored.update(source)
    return ScoredHit(document_id=document_id, source=stored, score=None, highlight=())


def script_hits(readers: InMemoryReaders, total: int, *hits: ScoredHit) -> None:
    readers.behavior.inject("documents.search", Ok(ScoredPage(total=total, hits=hits)))


# --- 正常系 ---


async def test_a_hit_becomes_a_search_hit_with_the_digest_and_the_score(
    readers: InMemoryReaders, service: DocumentSearchService
) -> None:
    script_hits(
        readers,
        1,
        ScoredHit(
            document_id="doc-1",
            source={
                "source_id": "docs",
                "title": "経費精算",
                "summary": "経費の精算手順",
                "url": "https://wiki.example.com/expense",
                "path": "/finance/expense",
                "index_status": "indexed",
                "source_updated_at": "2026-11-20T10:00:00+09:00",
            },
            score=2.5,
            highlight=("経費の精算", "手順"),
        ),
    )

    page = await service.search(search_criteria(keyword="経費"), ALL_SOURCES)

    assert page == SearchPage(
        items=(
            SearchHit(
                document_id="doc-1",
                source_id="docs",
                title="経費精算",
                digest=("経費の精算", "手順"),
                summary="経費の精算手順",
                url="https://wiki.example.com/expense",
                path="/finance/expense",
                index_status="indexed",
                source_updated_at="2026-11-20T01:00:00.000Z",
                score=2.5,
            ),
        ),
        total=1,
        limit=10,
        offset=0,
    )


async def test_a_hit_without_the_optional_values_has_null_values_and_an_empty_digest(
    readers: InMemoryReaders, service: DocumentSearchService
) -> None:
    script_hits(readers, 1, hit("doc-1", title=None))

    page = await service.search(search_criteria(), ALL_SOURCES)

    assert page.items == (
        SearchHit(
            document_id="doc-1",
            source_id="docs",
            title="",
            digest=(),
            summary=None,
            url=None,
            path=None,
            index_status="indexed",
            source_updated_at=None,
            score=None,
        ),
    )


async def test_the_page_keeps_the_applied_limit_and_offset_and_the_total(
    readers: InMemoryReaders, service: DocumentSearchService
) -> None:
    script_hits(readers, 123, hit("doc-1"), hit("doc-2"))

    page = await service.search(search_criteria(limit=20, offset=40), ALL_SOURCES)

    assert (page.total, page.limit, page.offset) == (123, 20, 40)


async def test_the_hits_keep_the_order_of_the_reader(
    readers: InMemoryReaders, service: DocumentSearchService
) -> None:
    script_hits(readers, 3, hit("doc-c"), hit("doc-a"), hit("doc-b"))

    page = await service.search(search_criteria(), ALL_SOURCES)

    assert [item.document_id for item in page.items] == ["doc-c", "doc-a", "doc-b"]


async def test_no_hits_is_an_empty_page(
    readers: InMemoryReaders, service: DocumentSearchService
) -> None:
    script_hits(readers, 0)

    page = await service.search(search_criteria(offset=30), ALL_SOURCES)

    assert page == SearchPage(items=(), total=0, limit=10, offset=30)


async def test_an_unknown_index_status_is_returned_as_it_is(
    readers: InMemoryReaders, service: DocumentSearchService, caplog: pytest.LogCaptureFixture
) -> None:
    script_hits(readers, 1, hit("doc-1", index_status="reindexing"))

    with caplog.at_level(logging.DEBUG):
        page = await service.search(search_criteria(), ALL_SOURCES)

    assert [item.index_status for item in page.items] == ["reindexing"]
    assert error_records(caplog) == []


# --- 読み取りの経路 ---


async def test_the_request_body_is_the_one_the_query_builder_makes(
    readers: InMemoryReaders, service: DocumentSearchService
) -> None:
    criteria = search_criteria(
        keyword="経費 精算", source_ids=("docs", "wiki"), limit=25, offset=50
    )

    await service.search(criteria, ALL_SOURCES)

    assert readers.documents.requested_bodies == [
        build_search_body(criteria, HIGHLIGHT_MARKS, ALL_SOURCES)
    ]


async def test_the_search_is_one_read_in_the_search_category(
    readers: InMemoryReaders, service: DocumentSearchService, inline_runner: InlineRunner
) -> None:
    await service.search(search_criteria(), ALL_SOURCES)

    assert inline_runner.categories == [CATEGORY_SEARCH]
    assert len(readers.behavior.calls_of("documents.search")) == 1
    assert len(readers.behavior.calls) == 1


@pytest.mark.parametrize("keyword", [None, "経費"])
async def test_the_fragments_are_read_from_the_field_that_the_body_highlights(
    readers: InMemoryReaders, service: DocumentSearchService, keyword: str | None
) -> None:
    """キーが食い違うと、`digest` が黙って `[]` になる(SAA-P-40)。"""
    await service.search(search_criteria(keyword=keyword), ALL_SOURCES)

    [body] = readers.documents.requested_bodies
    assert list(body["highlight"]["fields"]) == readers.documents.requested_highlight_fields


# --- ハイライトの目印(SC 5.2) ---


async def test_the_marks_are_made_once_per_search_and_given_to_both_the_body_and_the_digest(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    made: list[HighlightMarks] = []

    def new_marks() -> HighlightMarks:
        marks = HighlightMarks(start=f"<{len(made)}>", end=f"</{len(made)}>")
        made.append(marks)
        return marks

    service = build_search_dependencies(
        inline_runner,  # type: ignore[arg-type]
        make_search_readers(readers),
        new_marks=new_marks,
    ).document_search
    # 台本の断片には、サービスが作った目印(1 回目)を埋める。
    script_hits(
        readers,
        1,
        ScoredHit(
            document_id="doc-1",
            source={"source_id": "docs", "index_status": "indexed"},
            score=1.0,
            highlight=("前<0>当たり</0>後",),
        ),
    )

    page = await service.search(search_criteria(keyword="当たり"), ALL_SOURCES)

    assert len(made) == 1
    [body] = readers.documents.requested_bodies
    assert body["highlight"]["pre_tags"] == [made[0].start]
    assert body["highlight"]["post_tags"] == [made[0].end]
    # 本文に渡した目印と同じ目印で除かれたので、`digest` に目印が残らない。
    assert page.items[0].digest == ("前当たり後",)


async def test_each_search_makes_new_marks_and_does_not_keep_them(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    numbers = iter(range(10))
    service = build_search_dependencies(
        inline_runner,  # type: ignore[arg-type]
        make_search_readers(readers),
        new_marks=lambda: HighlightMarks(start=f"<{next(numbers)}>", end="</>"),
    ).document_search

    await service.search(search_criteria(), ALL_SOURCES)
    await service.search(search_criteria(), ALL_SOURCES)

    first, second = readers.documents.requested_bodies
    assert first["highlight"]["pre_tags"] == ["<0>"]
    assert second["highlight"]["pre_tags"] == ["<1>"]


async def test_the_marks_are_removed_from_a_long_fragment_and_the_hit_stays_in_the_digest(
    readers: InMemoryReaders, service: DocumentSearchService
) -> None:
    fragment = marked("あ" * 1_000, "当たり", "い" * 1_000)
    script_hits(
        readers,
        1,
        ScoredHit(
            document_id="doc-1",
            source={"source_id": "docs", "index_status": "indexed"},
            score=1.0,
            highlight=(fragment,),
        ),
    )

    page = await service.search(search_criteria(keyword="当たり"), ALL_SOURCES)

    [digest] = page.items[0].digest
    assert len(digest) == 300
    assert "当たり" in digest
    assert HIGHLIGHT_MARKS.start not in digest
    assert HIGHLIGHT_MARKS.end not in digest


async def test_the_marks_are_not_in_the_logs_when_a_row_is_dropped(
    readers: InMemoryReaders, service: DocumentSearchService, caplog: pytest.LogCaptureFixture
) -> None:
    script_hits(
        readers,
        1,
        ScoredHit(
            document_id="doc-1",
            source={"index_status": "indexed"},
            score=1.0,
            highlight=(marked("前", SENTINEL, "後"),),
        ),
    )

    with caplog.at_level(logging.DEBUG):
        await service.search(search_criteria(keyword="x"), ALL_SOURCES)

    assert HIGHLIGHT_MARKS.start not in caplog.text
    assert HIGHLIGHT_MARKS.end not in caplog.text
    assert SENTINEL not in caplog.text


# --- 失敗 ---


@pytest.mark.parametrize("failed", [SEARCH_UNAVAILABLE, SEARCH_TIMEOUT, STORE_UNAVAILABLE])
async def test_a_failed_read_is_a_search_unavailable_error(
    readers: InMemoryReaders, service: DocumentSearchService, failed: Failed
) -> None:
    readers.behavior.inject("documents.search", failed)

    with pytest.raises(SearchUnavailableError):
        await service.search(search_criteria(), ALL_SOURCES)


async def test_a_failure_does_not_put_the_query_into_the_error_or_the_logs(
    readers: InMemoryReaders, service: DocumentSearchService, caplog: pytest.LogCaptureFixture
) -> None:
    readers.behavior.inject("documents.search", SEARCH_UNAVAILABLE)

    with caplog.at_level(logging.DEBUG), pytest.raises(SearchUnavailableError) as raised:
        await service.search(
            search_criteria(keyword=SENTINEL, source_ids=(f"{SENTINEL}-source",), offset=7),
            ALL_SOURCES,
        )

    assert str(raised.value) == "the data store is unavailable"
    assert raised.value.__cause__ is None
    assert SENTINEL not in caplog.text


# --- 契約で非 null の項目が読めない行 ---


async def test_a_hit_without_source_id_or_index_status_is_dropped_and_the_total_stays(
    readers: InMemoryReaders, service: DocumentSearchService, caplog: pytest.LogCaptureFixture
) -> None:
    script_hits(
        readers,
        57,
        hit("doc-1"),
        hit("doc-2", source_id=None),
        hit("doc-3", index_status=None),
        hit("doc-4", source_id=42),
        hit("doc-5", index_status=["indexed"]),
        hit("doc-6"),
    )

    with caplog.at_level(logging.DEBUG):
        page = await service.search(search_criteria(limit=10, offset=0), ALL_SOURCES)

    assert [item.document_id for item in page.items] == ["doc-1", "doc-6"]
    # 除外前のヒット数のまま。`items` は `limit` 未満になりうる(S 2.6)。
    assert (page.total, page.limit, page.offset) == (57, 10, 0)
    assert len(error_records(caplog)) == 4


async def test_each_dropped_hit_has_an_error_log_with_the_ids_and_the_field_names_only(
    readers: InMemoryReaders, service: DocumentSearchService, caplog: pytest.LogCaptureFixture
) -> None:
    script_hits(
        readers,
        3,
        hit("doc-no-source", source_id=None),
        hit("doc-no-status", index_status=None, source_id="wiki"),
        hit("doc-neither", source_id=None, index_status=None),
    )

    with caplog.at_level(logging.DEBUG):
        await service.search(search_criteria(), ALL_SOURCES)

    records = error_records(caplog)
    assert [record.getMessage() for record in records] == [
        "search document has unreadable fields: outcome=excluded"
        " document_id=doc-no-source source_id=- fields=source_id",
        "search document has unreadable fields: outcome=excluded"
        " document_id=doc-no-status source_id=wiki fields=index_status",
        "search document has unreadable fields: outcome=excluded"
        " document_id=doc-neither source_id=- fields=source_id,index_status",
    ]
    for record in records:
        assert_no_extra_or_exception_info(record)


async def test_the_error_log_has_neither_the_query_nor_the_unreadable_values_nor_the_text(
    readers: InMemoryReaders, service: DocumentSearchService, caplog: pytest.LogCaptureFixture
) -> None:
    script_hits(
        readers,
        1,
        ScoredHit(
            document_id="doc-1",
            source={
                "source_id": {"nested": SENTINEL},
                "index_status": SENTINEL,
                "title": f"title {SENTINEL}",
                "summary": f"summary {SENTINEL}",
                "url": f"https://example.com/{SENTINEL}",
            },
            score=1.0,
            highlight=(f"digest {SENTINEL}",),
        ),
    )

    with caplog.at_level(logging.DEBUG):
        page = await service.search(
            search_criteria(keyword=SENTINEL, source_ids=(SENTINEL,)), ALL_SOURCES
        )

    # `index_status` は文字列なので未知の値として返る。除外されるのは `source_id` が読めない行。
    assert page.items == ()
    assert len(error_records(caplog)) == 1
    assert SENTINEL not in caplog.text


async def test_an_unreadable_row_is_dropped_without_failing_the_other_rows(
    readers: InMemoryReaders, service: DocumentSearchService, caplog: pytest.LogCaptureFixture
) -> None:
    script_hits(readers, 2, hit("doc-bad", source_id=None), hit("doc-good"))

    with caplog.at_level(logging.DEBUG):
        page = await service.search(search_criteria(), ALL_SOURCES)

    assert [item.document_id for item in page.items] == ["doc-good"]


async def test_a_page_of_only_unreadable_rows_is_an_empty_list_with_the_total(
    readers: InMemoryReaders, service: DocumentSearchService
) -> None:
    script_hits(readers, 2, hit("doc-1", source_id=None), hit("doc-2", index_status=None))

    page = await service.search(search_criteria(), ALL_SOURCES)

    assert page.items == ()
    assert page.total == 2
