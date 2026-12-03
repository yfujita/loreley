"""OpenSearch へのリクエストの中継(EP-15。B 7.2。C 3.8)。

入口の検証(`method`・`path`・`body` の値。違反はすべて返す)を通った要求だけを、中継の層に
渡す。中継の層は専用の区分 `opensearch_request` の枠のスレッドで実行する(任意の GET/HEAD で
スレッドを長く占有しうるので、既存の `opensearch` の枠と分ける)。OpenSearch が返した 4xx・5xx は
失敗にせず、200 の `status` に入れる。

失敗の写し方(C の AAA-U-14):
- 通信の失敗(`RelayUnavailableError`)は 503 `unavailable`。再試行しない。
- 中継の層のガード違反(`RelayGuardViolationError`)は、入口の検証を通った値では起きない呼び出しの
  不具合なので、503 に写さずそのまま送出する(想定外の例外として 500 `internal_error`)。
"""

from loreley_api.admin.base.codes import Reason
from loreley_api.admin.base.constants import OPENSEARCH_REQUEST_METHODS
from loreley_api.admin.base.errors import FieldViolation, invalid_request, unavailable
from loreley_api.admin.schemas.opensearch import OpenSearchRequestBody, OpenSearchRequestResponse
from loreley_api.common.concurrency import CATEGORY_OPENSEARCH_REQUEST, BlockingRunner
from loreley_api.common.request_path import is_relayable_path
from loreley_api.infrastructure.opensearch import (
    RelayedResponse,
    RelayUnavailableError,
    RequestRelay,
)


class OpenSearchRequestService:
    def __init__(self, *, relay: RequestRelay, runner: BlockingRunner) -> None:
        self._relay = relay
        self._runner = runner

    async def send(self, request: OpenSearchRequestBody) -> OpenSearchRequestResponse:
        violations = _find_violations(request)
        if violations:
            raise invalid_request(violations)

        try:
            relayed = await self._relay_in_thread(request)
        except RelayUnavailableError:
            raise unavailable() from None
        return OpenSearchRequestResponse(
            status=relayed.status,
            content_type=relayed.content_type,
            body=relayed.body,
            truncated=relayed.truncated,
        )

    async def _relay_in_thread(self, request: OpenSearchRequestBody) -> RelayedResponse:
        if request.method == "HEAD":
            return await self._runner.run(
                CATEGORY_OPENSEARCH_REQUEST, self._relay.head, request.path
            )
        # `""` は本文なし(`null` と同じ)。
        return await self._runner.run(
            CATEGORY_OPENSEARCH_REQUEST, self._relay.get, request.path, request.body or None
        )


def _find_violations(request: OpenSearchRequestBody) -> list[FieldViolation]:
    """B 7.2 の検証(項目の順)。HEAD に付けられる本文は、空文字列だけ。"""
    violations: list[FieldViolation] = []
    if request.method not in OPENSEARCH_REQUEST_METHODS:
        violations.append(FieldViolation("method", Reason.UNSUPPORTED))
    if not is_relayable_path(request.path):
        violations.append(FieldViolation("path", Reason.FORMAT))
    if request.method == "HEAD" and request.body:
        violations.append(FieldViolation("body", Reason.EXCLUSIVE))
    return violations
