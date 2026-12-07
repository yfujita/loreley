"""EP の受け口(SD' 4.3)。ファイルごとのルーターをここで束ねる。

ルーターには `SearchDependencies` ではなく、必要なサービスを渡す。`search.routers` は `search` 直下
(`dependencies.py`)を import できない(R-S3。import すると search → routers → search の循環に
なる)。`app.py` が、`SearchDependencies` からサービスを取り出して渡す。
"""

from fastapi import APIRouter

from loreley_api.search.routers.documents import create_documents_router
from loreley_api.search.routers.sources import create_sources_router
from loreley_api.search.services.document_fetch import DocumentFetchService
from loreley_api.search.services.document_search import DocumentSearchService
from loreley_api.search.services.source_list import SourceListService


def create_search_router(
    *,
    document_search: DocumentSearchService,
    document_fetch: DocumentFetchService,
    source_list: SourceListService,
) -> APIRouter:
    router = APIRouter()
    router.include_router(create_documents_router(document_search, document_fetch))
    router.include_router(create_sources_router(source_list))
    return router
