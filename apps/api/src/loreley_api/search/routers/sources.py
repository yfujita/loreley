"""SEP-03 `GET /sources`(データソース一覧)。

業務判断をしない。サービスが返すドメインの型を応答の DTO に詰め替えるだけ。クエリは 1 つも
受け付けない(未知のパラメータは 400)。
"""

from fastapi import APIRouter, Depends

from loreley_api.search.base.models import LastCrawl, SourceSummary
from loreley_api.search.routers.api_errors import (
    ErrorCode,
    domain_errors_as_api_errors,
    error_responses,
)
from loreley_api.search.routers.request_input import SourceAccessOfPrincipal, reject_any_query
from loreley_api.search.schemas.sources import (
    SearchLastCrawl,
    SearchSourceItem,
    SearchSourceListResponse,
)
from loreley_api.search.services.source_list import SourceListService

TAG = "sources"


def _to_last_crawl(last_crawl: LastCrawl | None) -> SearchLastCrawl | None:
    if last_crawl is None:
        return None
    return SearchLastCrawl(
        status=last_crawl.status,
        started_at=last_crawl.started_at,
        finished_at=last_crawl.finished_at,
    )


def _to_source_item(summary: SourceSummary) -> SearchSourceItem:
    return SearchSourceItem(
        source_id=summary.source_id,
        connector_type=summary.connector_type,
        description=summary.description,
        status=summary.status,
        document_count=summary.document_count,
        last_crawl=_to_last_crawl(summary.last_crawl),
        last_completed_at=summary.last_completed_at,
    )


def create_sources_router(source_list: SourceListService) -> APIRouter:
    router = APIRouter()

    # 関数名が `operationId` になる。Admin の `list_sources` と重ならない名前にする(SD' 4.3)。
    @router.get(
        "/sources",
        tags=[TAG],
        responses=error_responses(ErrorCode.UNAVAILABLE),
        dependencies=[Depends(reject_any_query)],
    )
    async def list_search_sources(access: SourceAccessOfPrincipal) -> SearchSourceListResponse:
        with domain_errors_as_api_errors():
            summaries = await source_list.list_sources(access)
        return SearchSourceListResponse(items=[_to_source_item(summary) for summary in summaries])

    return router
