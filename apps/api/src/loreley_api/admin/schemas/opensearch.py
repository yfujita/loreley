"""EP-12・EP-15 の DTO(B 7.1・7.2)。"""

from typing import Annotated

from pydantic import Field

from loreley_api.admin.base.constants import OPENSEARCH_REQUEST_METHODS
from loreley_api.admin.schemas.common import RequestModel, ResponseModel


class ClusterSummary(ResponseModel):
    name: str
    status: str
    node_count: int
    active_shards: int
    relocating_shards: int
    initializing_shards: int
    unassigned_shards: int


class NodeEntry(ResponseModel):
    name: str


class IndexEntry(ResponseModel):
    name: str
    # `shards` にあって `indices` にないインデックスは `null`(補った行)。
    status: str | None
    # 取得できない(クローズ済みなど)は `null`。0 件と区別する。
    document_count: int | None


class ShardEntry(ResponseModel):
    index: str
    shard: int
    role: str
    state: str
    node: str | None


class ClusterResponse(ResponseModel):
    fetched_at: str
    cluster: ClusterSummary
    nodes: list[NodeEntry]
    indices: list[IndexEntry]
    shards: list[ShardEntry]
    truncated: bool
    total_indices: int


class OpenSearchRequestBody(RequestModel):
    """EP-15 の本文。ここで検証するのは形(型・必須・未知の項目)だけ。

    `method` の値・`path` の形式・`HEAD` と `body` の排他は、違反をまとめて返すために
    `services` が検証する(B 2.12 の順序。型違いは `type`、値の違反は `unsupported` などになる)。
    """

    # `Literal` にしない(型違いと値の違反を、`type` と `unsupported` に分けるため)。生成する型が
    # 値を絞れるよう、OpenAPI にだけ列挙を足す。
    method: Annotated[str, Field(json_schema_extra={"enum": list(OPENSEARCH_REQUEST_METHODS)})]
    path: str
    # 省略・`null`・`""` は本文なし。
    body: str | None = None


class OpenSearchRequestResponse(ResponseModel):
    """EP-15 の応答。OpenSearch の 4xx・5xx も、中継の失敗にせず `status` に入れて返す。"""

    status: int
    content_type: str | None
    body: str
    truncated: bool
