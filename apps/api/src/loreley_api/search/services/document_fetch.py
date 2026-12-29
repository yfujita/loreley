"""SEP-02 取得(SC 6。SD' 4.5・5.2)。"""

from loreley_api.common.access import SourceAccess
from loreley_api.common.concurrency import CATEGORY_SEARCH, BlockingRunner
from loreley_api.common.results import Failed
from loreley_api.infrastructure.opensearch import DocumentsReader
from loreley_api.search.base.errors import DocumentNotFoundError, SearchUnavailableError
from loreley_api.search.base.models import DocumentContent, FetchCriteria
from loreley_api.search.base.visibility import is_visible
from loreley_api.search.derivation.document_view import read_document_content
from loreley_api.search.query.fields import FETCH_SOURCE_INCLUDES
from loreley_api.search.services.unreadable_log import log_unreadable_document


class DocumentFetchService:
    def __init__(self, *, documents: DocumentsReader, runner: BlockingRunner) -> None:
        self._documents = documents
        self._runner = runner

    async def fetch(self, criteria: FetchCriteria, access: SourceAccess) -> DocumentContent:
        result = await self._runner.run(
            CATEGORY_SEARCH, self._documents.get, criteria.document_id, FETCH_SOURCE_INCLUDES
        )
        if isinstance(result, Failed):
            raise SearchUnavailableError()
        # 存在しない・削除済み(S 2.5)と、閲覧範囲の外を区別しない(存在を知らせない)。
        if result.value is None or not is_visible(result.value.source.get("source_id"), access):
            raise DocumentNotFoundError()

        content = read_document_content(
            criteria.document_id,
            result.value.source,
            offset=criteria.offset,
            max_length=criteria.max_length,
        )
        if isinstance(content, DocumentContent):
            return content
        # 一覧と違い除外する行がないので、形の異常として 503 にする(S 4.2)。
        log_unreadable_document("rejected", content)
        raise SearchUnavailableError()
