"""SEP-01 検索(SC 4.1。SD' 4.5・5.1)。"""

from collections.abc import Callable
from functools import partial

from loreley_api.common.concurrency import CATEGORY_SEARCH, BlockingRunner
from loreley_api.common.results import Failed
from loreley_api.infrastructure.opensearch import DocumentsReader
from loreley_api.search.base.errors import SearchUnavailableError
from loreley_api.search.base.models import (
    HighlightMarks,
    SearchCriteria,
    SearchHit,
    SearchPage,
)
from loreley_api.search.derivation.document_view import read_search_hit
from loreley_api.search.query.builder import build_search_body
from loreley_api.search.query.highlight import HIGHLIGHT_FIELD
from loreley_api.search.services.unreadable_log import log_unreadable_document


class DocumentSearchService:
    def __init__(
        self,
        *,
        documents: DocumentsReader,
        runner: BlockingRunner,
        new_marks: Callable[[], HighlightMarks],
    ) -> None:
        self._documents = documents
        self._runner = runner
        self._new_marks = new_marks

    async def search(self, criteria: SearchCriteria) -> SearchPage:
        """契約で非 null の項目が読めないヒットは、その行だけ除く。`total` は除外前のまま。

        次のページの `offset` は `offset + limit`、続きがあるのは
        `offset + limit < min(total, 10,000)`(S 2.6)。そのため `limit`・`offset` を結果に持つ。
        """
        # 目印は検索 1 回につき 1 回だけ作り、本文と `digest` に同じ値を渡す(違うと `digest` に
        # 目印が残る)。インスタンスには持たない(同時の要求の間で共有しない)。
        marks = self._new_marks()
        body = build_search_body(criteria, marks)
        search = partial(self._documents.search, highlight_field=HIGHLIGHT_FIELD)
        result = await self._runner.run(CATEGORY_SEARCH, search, body)
        if isinstance(result, Failed):
            raise SearchUnavailableError()

        items: list[SearchHit] = []
        for hit in result.value.hits:
            row = read_search_hit(
                hit.document_id,
                hit.source,
                highlight=hit.highlight,
                marks=marks,
                score=hit.score,
            )
            if isinstance(row, SearchHit):
                items.append(row)
            else:
                log_unreadable_document("excluded", row)
        return SearchPage(
            items=tuple(items),
            total=result.value.total,
            limit=criteria.limit,
            offset=criteria.offset,
        )
