"""EP-12 `GET /opensearch/cluster`(B 7.1)と EP-15 `POST /opensearch/request`(B 7.2)。

EP-12 にパラメーターはない(絞り込み・並べ替えは画面側)。EP-15 は、OpenSearch へ GET・HEAD だけを
中継する(EP が POST なのは、メソッド・パス・本文を本文で渡すため。書き込みではない)。
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from loreley_api.admin.base.codes import ApiTag, ErrorCode
from loreley_api.admin.routers.request_input import read_body_as, reject_any_query
from loreley_api.admin.schemas.errors import error_responses
from loreley_api.admin.schemas.opensearch import (
    ClusterResponse,
    OpenSearchRequestBody,
    OpenSearchRequestResponse,
)
from loreley_api.admin.schemas.request_bodies import json_request_body
from loreley_api.admin.services.cluster_overview import ClusterOverviewService
from loreley_api.admin.services.opensearch_request import OpenSearchRequestService

read_request_body = read_body_as(OpenSearchRequestBody)


def create_opensearch_router(
    cluster_overview: ClusterOverviewService, opensearch_request: OpenSearchRequestService
) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/opensearch/cluster",
        tags=[ApiTag.OPENSEARCH],
        responses=error_responses(ErrorCode.UNAVAILABLE),
        dependencies=[Depends(reject_any_query)],
    )
    async def get_cluster() -> ClusterResponse:
        return await cluster_overview.get_cluster()

    @router.post(
        "/opensearch/request",
        tags=[ApiTag.OPENSEARCH],
        responses=error_responses(ErrorCode.UNAVAILABLE),
        openapi_extra=json_request_body(OpenSearchRequestBody, required=True),
        dependencies=[Depends(reject_any_query)],
    )
    async def send_opensearch_request(
        body: Annotated[OpenSearchRequestBody, Depends(read_request_body)],
    ) -> OpenSearchRequestResponse:
        return await opensearch_request.send(body)

    return router
