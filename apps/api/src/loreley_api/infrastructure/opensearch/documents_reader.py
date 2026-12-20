"""Search API の文書の読み取り(SR-1・SR-2。SC 3.4・3.5)。検索インデックスのエイリアスだけを読む。

クエリの組み立ては `search` の純粋関数が行い、この Reader は渡された本文を実行・検証し、失敗を
分類するだけ。400 を含む読み取りの失敗は、他の Reader と同じ `Failed` にする(`failure.py` が
`error_type` と操作名だけをログに出す。SC 10.6)。
"""

from collections.abc import Mapping, Sequence

from loreley_api.common.results import Result
from loreley_api.infrastructure.opensearch.failure import guarded_read
from loreley_api.infrastructure.opensearch.ports import ScoredPage, StoredRecord
from loreley_api.infrastructure.opensearch.reading import fetch_documents
from loreley_api.infrastructure.opensearch.readonly_client import ReadOnlyOpenSearch
from loreley_api.infrastructure.opensearch.responses import parse_scored_search


class OpenSearchDocumentsReader:
    def __init__(self, readonly: ReadOnlyOpenSearch, *, search_index_alias: str) -> None:
        self._readonly = readonly
        self._search_index_alias = search_index_alias

    def search(self, body: Mapping[str, object], *, highlight_field: str) -> Result[ScoredPage]:
        return guarded_read(
            "documents.search",
            "search_index",
            lambda: parse_scored_search(
                self._readonly.search(index=self._search_index_alias, body=body),
                highlight_field=highlight_field,
            ),
        )

    def get(self, document_id: str, fields: Sequence[str]) -> Result[StoredRecord | None]:
        results = fetch_documents(
            self._readonly,
            index=self._search_index_alias,
            ids=(document_id,),
            target="search_index",
            operation="documents.get",
            source_includes=fields,
        )
        return results[document_id]
