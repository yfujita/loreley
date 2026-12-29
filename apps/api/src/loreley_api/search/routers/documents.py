"""SEP-01 `GET /documents`(検索)・SEP-02 `GET /documents/{document_id}`(取得)。

業務判断をしない。入力の表記を検査し(`request_input`)、サービスを呼んで、ドメインの型を応答の
DTO に詰め替えるだけ。失敗の写像は `api_errors`。
"""

from fastapi import APIRouter

from loreley_api.search.base.models import DocumentContent, SearchHit, SearchPage
from loreley_api.search.routers.api_errors import (
    ErrorCode,
    domain_errors_as_api_errors,
    error_responses,
)
from loreley_api.search.routers.request_input import (
    FetchCriteriaRequest,
    SearchCriteriaRequest,
    SourceAccessOfPrincipal,
)
from loreley_api.search.schemas.documents import (
    DocumentContentResponse,
    DocumentSearchItem,
    DocumentSearchResponse,
)
from loreley_api.search.services.document_fetch import DocumentFetchService
from loreley_api.search.services.document_search import DocumentSearchService

TAG = "documents"


def _to_search_item(hit: SearchHit) -> DocumentSearchItem:
    return DocumentSearchItem(
        document_id=hit.document_id,
        source_id=hit.source_id,
        title=hit.title,
        digest=list(hit.digest),
        summary=hit.summary,
        url=hit.url,
        path=hit.path,
        index_status=hit.index_status,
        source_updated_at=hit.source_updated_at,
        score=hit.score,
    )


def _to_search_response(page: SearchPage) -> DocumentSearchResponse:
    return DocumentSearchResponse(
        items=[_to_search_item(hit) for hit in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


def _to_content_response(content: DocumentContent) -> DocumentContentResponse:
    return DocumentContentResponse(
        document_id=content.document_id,
        source_id=content.source_id,
        title=content.title,
        url=content.url,
        path=content.path,
        index_status=content.index_status,
        content=content.content,
        offset=content.offset,
        length=content.length,
        total_length=content.total_length,
        next_offset=content.next_offset,
        truncated=content.truncated,
    )


def create_documents_router(
    document_search: DocumentSearchService, document_fetch: DocumentFetchService
) -> APIRouter:
    router = APIRouter()

    # 関数名が `operationId` になる(`app.py` の `generate_unique_id_function`)。Admin の
    # `list_documents` と重ならない名前にする(型生成で衝突しないため。SD' 4.3)。
    @router.get(
        "/documents",
        tags=[TAG],
        responses=error_responses(ErrorCode.UNAVAILABLE),
    )
    async def search_documents(
        criteria: SearchCriteriaRequest, access: SourceAccessOfPrincipal
    ) -> DocumentSearchResponse:
        with domain_errors_as_api_errors():
            page = await document_search.search(criteria, access)
        return _to_search_response(page)

    @router.get(
        "/documents/{document_id}",
        tags=[TAG],
        responses=error_responses(ErrorCode.DOCUMENT_NOT_FOUND, ErrorCode.UNAVAILABLE),
    )
    async def fetch_document(
        criteria: FetchCriteriaRequest, access: SourceAccessOfPrincipal
    ) -> DocumentContentResponse:
        with domain_errors_as_api_errors():
            content = await document_fetch.fetch(criteria, access)
        return _to_content_response(content)

    return router
