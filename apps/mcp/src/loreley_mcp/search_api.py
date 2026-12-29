"""Search API のクライアント(固定の GET 3 本)と、応答の型、失敗の分類(MA 4.2・5.2)。

`api` には Admin API も同居するので、任意のパス・メソッド・URL を受ける関数は作らない。
認証・認可は Search API が行う。呼び出し元の利用者のトークンは、要求ごとに引数で受ける。
"""

import re
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from enum import StrEnum
from urllib.parse import quote

import httpx2
from pydantic import BaseModel, ValidationError

API_PREFIX = "/api/search/v1"
DOCUMENT_ID_PATTERN = re.compile(r"[0-9a-f]{64}")
# これより大きい要求は `api` が JSON でないエラーや切断で返しうるので、送らない(M 2.1)。
MAX_PATH_AND_QUERY_BYTES = 16 * 1024
CONNECT_TIMEOUT_SECONDS = 3.0
READ_TIMEOUT_SECONDS = 35.0


# 応答の型は、MCP が返す項目だけを宣言する(未知の項目は読み捨てる。M 4.2)。
# クラスの docstring は Tool の outputSchema に載ってクライアントに渡るので、書かない。
class SearchItem(BaseModel):
    document_id: str
    source_id: str
    title: str
    digest: list[str]
    summary: str | None


class SearchPage(BaseModel):
    items: list[SearchItem]
    total: int
    limit: int
    offset: int


class DocumentContent(BaseModel):
    document_id: str
    source_id: str
    title: str
    url: str | None
    path: str | None
    index_status: str
    content: str | None
    offset: int
    length: int
    total_length: int | None
    next_offset: int | None
    truncated: bool


class LastCrawl(BaseModel):
    status: str | None
    started_at: str | None
    finished_at: str | None


class SourceItem(BaseModel):
    source_id: str
    connector_type: str
    description: str | None
    status: str
    document_count: int
    last_crawl: LastCrawl | None
    last_completed_at: str | None


class SourceList(BaseModel):
    items: list[SourceItem]


class FieldError(BaseModel):
    field: str
    reason: str


class _ErrorDetails(BaseModel):
    errors: list[FieldError]


class _ErrorBody(BaseModel):
    code: str
    details: _ErrorDetails | None = None


class _ErrorResponse(BaseModel):
    error: _ErrorBody


class FailureKind(StrEnum):
    INVALID_REQUEST = "invalid_request"
    NOT_FOUND = "not_found"
    UNAUTHENTICATED = "unauthenticated"
    UNAVAILABLE = "unavailable"
    REQUEST_TOO_LONG = "request_too_long"
    UNEXPECTED = "unexpected"


class SearchApiError(Exception):
    """分類つきの失敗。原因の例外があるときは `__cause__` に持つ(ログ用)。"""

    def __init__(
        self,
        kind: FailureKind,
        *,
        status: int | None = None,
        field_errors: tuple[FieldError, ...] = (),
    ) -> None:
        super().__init__(f"search api request failed: kind={kind} status={status}")
        self.kind = kind
        self.status = status
        self.field_errors = field_errors


class SearchApiClient:
    def __init__(self, http: httpx2.AsyncClient) -> None:
        self._http = http

    async def search_documents(
        self,
        token: str,
        *,
        query: str,
        source_ids: Sequence[str] | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> SearchPage:
        params: list[tuple[str, str | int]] = [("q", query)]
        params += [("source_ids", source_id) for source_id in source_ids or ()]
        if limit is not None:
            params.append(("limit", limit))
        if offset is not None:
            params.append(("offset", offset))
        return await self._get(token, f"{API_PREFIX}/documents", params, SearchPage)

    async def fetch_document(
        self,
        token: str,
        document_id: str,
        *,
        offset: int | None = None,
        max_length: int | None = None,
    ) -> DocumentContent:
        # パスに入る唯一の入力。`/api/admin/` へ抜けないよう、呼び出し元の検査に頼らない。
        if DOCUMENT_ID_PATTERN.fullmatch(document_id) is None:
            raise ValueError("document_id must be 64 lowercase hexadecimal characters")
        params: list[tuple[str, str | int]] = []
        if offset is not None:
            params.append(("offset", offset))
        if max_length is not None:
            params.append(("max_length", max_length))
        path = f"{API_PREFIX}/documents/{quote(document_id, safe='')}"
        return await self._get(token, path, params, DocumentContent)

    async def list_sources(self, token: str) -> SourceList:
        return await self._get(token, f"{API_PREFIX}/sources", [], SourceList)

    async def _get[ResponseT: BaseModel](
        self,
        token: str,
        path: str,
        params: list[tuple[str, str | int]],
        response_type: type[ResponseT],
    ) -> ResponseT:
        try:
            # 空の `params` を渡すと末尾に `?` が付くので、ないときは `None` にする。
            # クライアントは全利用者で共有するので、既定のヘッダーには入れず、要求ごとに付ける。
            request = self._http.build_request(
                "GET",
                path,
                params=params or None,
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx2.InvalidURL as error:
            # パスは固定でクエリは符号化されるので、ここに来るのは長さの超過(64 KiB)だけ。
            raise SearchApiError(FailureKind.REQUEST_TOO_LONG) from error
        if len(request.url.raw_path) > MAX_PATH_AND_QUERY_BYTES:
            raise SearchApiError(FailureKind.REQUEST_TOO_LONG)

        try:
            response = await self._http.send(request)
        except httpx2.TransportError as error:
            raise SearchApiError(FailureKind.UNAVAILABLE) from error
        except httpx2.RequestError as error:
            raise SearchApiError(FailureKind.UNEXPECTED) from error

        if response.status_code != 200:
            raise _failure_of(response)
        try:
            return response_type.model_validate_json(response.content)
        except ValidationError as error:
            raise SearchApiError(FailureKind.UNEXPECTED, status=response.status_code) from error


def _failure_of(response: httpx2.Response) -> SearchApiError:
    status = response.status_code
    if status == 503:
        return SearchApiError(FailureKind.UNAVAILABLE, status=status)
    if status in (401, 403):
        return SearchApiError(FailureKind.UNAUTHENTICATED, status=status)

    unexpected = SearchApiError(FailureKind.UNEXPECTED, status=status)
    if status not in (400, 404):
        return unexpected
    try:
        body = _ErrorResponse.model_validate_json(response.content).error
    except ValidationError as error:
        unexpected.__cause__ = error
        return unexpected

    # `code` まで見る: 経路の誤りなどの 400・404 を、入力の誤りや文書の削除と伝えないため。
    if status == 400 and body.code == "invalid_request":
        field_errors = tuple(body.details.errors) if body.details else ()
        return SearchApiError(FailureKind.INVALID_REQUEST, status=status, field_errors=field_errors)
    if status == 404 and body.code == "document_not_found":
        return SearchApiError(FailureKind.NOT_FOUND, status=status)
    return unexpected


@asynccontextmanager
async def create_search_api_client(
    base_url: str, *, transport: httpx2.AsyncBaseTransport | None = None
) -> AsyncIterator[SearchApiClient]:
    """プロセスで 1 つ作り、終了時に接続を閉じる。`transport` はテストの差し替え用。"""
    async with httpx2.AsyncClient(
        base_url=base_url,
        timeout=httpx2.Timeout(READ_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS),
        follow_redirects=False,
        # 環境変数のプロキシを経由させない(MA 5.2)。
        trust_env=False,
        transport=transport,
    ) as http:
        yield SearchApiClient(http)
