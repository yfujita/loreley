"""EP-15 の中継の層(`RequestRelay`。Protocol)の偽物(D 7.2)。

`services`・`routers` のテストで、HTTP の層(`OpenSearchRequestRelay` の本物)を持ち込まずに、
台本の応答・例外と呼び出しの記録を使う。HTTP の層(送信のメソッド・本文・ヘッダー・再試行・上限)は、
ローカル HTTP スタブを使う `infrastructure/opensearch/test_request_relay.py` が確かめる。

- 応答の差し替え: `relay.behavior.inject("get", RelayedResponse(404, ...))`。例外は送出する:
  通信の失敗は `inject("get", RelayUnavailableError())`、ガード違反は
  `inject("get", RelayGuardViolationError("path"))`。`key` はパス。差し替えがなければ、200 の
  空の JSON を返す。
- 呼び出しの記録: `relay.requests`(メソッド・パス・本文)。

操作名は `OPERATIONS`(`get`・`head`)だけで、それ以外(打ち間違い)は `ValueError`。Protocol の
メソッドと過不足がないことは `test_fake_request_relay_protocol.py` が確かめる。
"""

from dataclasses import dataclass

from loreley_api.infrastructure.opensearch import RelayedResponse
from tests.fakes.behavior import FakeBehavior

OPERATIONS = frozenset({"get", "head"})
DEFAULT_RESPONSE = RelayedResponse(
    status=200, content_type="application/json; charset=UTF-8", body="{}", truncated=False
)


@dataclass(frozen=True)
class RecordedRelayRequest:
    method: str
    path: str
    body: str | None


class FakeRequestRelay:
    def __init__(self) -> None:
        self.behavior = FakeBehavior(known_operations=OPERATIONS)
        self.requests: list[RecordedRelayRequest] = []

    def get(self, path: str, body: str | None) -> RelayedResponse:
        self.requests.append(RecordedRelayRequest("GET", path, body))
        return self._respond("get", path)

    def head(self, path: str) -> RelayedResponse:
        self.requests.append(RecordedRelayRequest("HEAD", path, None))
        return self._respond("head", path)

    def _respond(self, operation: str, path: str) -> RelayedResponse:
        intercepted = self.behavior.enter(operation, path)
        return DEFAULT_RESPONSE if intercepted is None else intercepted.value
