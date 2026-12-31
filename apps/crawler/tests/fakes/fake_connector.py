"""`Connector`・`ConnectorType` の偽物(テスト用)。列挙・取得・失敗・`close` の記録を制御できる。

- 列挙は台本(`items`)で決める。`DocumentRef`・`EnumerationSkip` を返し、`Completed` で完了し、
  例外の項目は送出する(列挙の失敗)。台本が尽きた後の `explore` は `AssertionError`
  (終端のない台本のテスト用の誤りを、完了と取り違えない)。`open_enumeration` のたびに、同じ台本を
  最初から返す。
- 対象は 1 本の鎖にする(`"0"` → `"1"` → …)。1 つの対象は、次の `DocumentRef` まで(か `Completed`
  まで)の項目を返す。文書ごとに対象が変わるので、共通の処理は文書を 1 件ずつ保存する。
- 打ち切りのある `Completed` は、上限の値を `max_counted_targets` にして、上限に達するまで対象を
  足す。数える対象は、`Completed` とその後の対象だけ。
- 取得は `documents`(`locator` → `FetchedDocument`)で決める。`max_bytes` を超える原本は
  `oversize` にする。一時的な失敗などは `behavior.inject(FETCH, error, key=str(locator))`。
- `FakeBehavior` の操作名: `NEXT`・`FETCH`・`CONNECTOR_CLOSE`・`STREAM_CLOSE`・
  `VALIDATE_CONFIG`・`CREATE`・`CHECK_SOURCE`。
"""

from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, datetime

from loreley_crawler.connectors.interface import (
    Connector,
    ConnectorError,
    ConnectorType,
    DocumentMetadata,
    DocumentRef,
    EnumerationSession,
    EnumerationSkip,
    EnumerationSkipReason,
    ErrorCategory,
    ExplorationOrder,
    FetchedDocument,
    FindVisited,
    FoundTarget,
    TargetExplored,
)
from tests.fakes.behavior import FakeBehavior
from tests.fakes.session_stream import Completed

NEXT = "next"
CHECK_SOURCE = "check_source"
FETCH = "fetch"
CONNECTOR_CLOSE = "connector_close"
STREAM_CLOSE = "stream_close"
VALIDATE_CONFIG = "validate_config"
CREATE = "create"

StreamItem = DocumentRef | EnumerationSkip | Completed | BaseException

FIXED_MODIFIED_AT = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def fetched_document(
    content: bytes, *, title: str = "title", mime_type: str = "text/plain"
) -> FetchedDocument:
    return FetchedDocument(
        content, DocumentMetadata(title, mime_type, FIXED_MODIFIED_AT, path=title, url=None)
    )


def enumeration_skip(
    name: str,
    *,
    reason: EnumerationSkipReason = EnumerationSkipReason.ACCESS_DENIED,
    consecutive_count: int = 1,
) -> EnumerationSkip:
    return EnumerationSkip(reason, f"cannot list: {name}", name, consecutive_count)


class FakeEnumerationSession(EnumerationSession):
    order = ExplorationOrder.OLDEST_FIRST

    def __init__(self, connector: "FakeConnector") -> None:
        self._connector = connector
        self._items = list(connector.items)
        self._completion: Completed | None = None
        self._num_counted = 0
        self._failure: BaseException | None = None
        self.closed = False
        limits = [
            item.truncated_at_page_limit
            for item in self._items
            if isinstance(item, Completed) and item.truncated_at_page_limit is not None
        ]
        self.max_counted_targets = limits[0] if limits else None

    def start_targets(self) -> tuple[str, ...]:
        return ("0",)

    def explore(self, target: str, *, is_retry: bool = False) -> Iterator[object]:
        if self.closed:
            raise RuntimeError("enumeration session is closed")
        if self._failure is not None:
            raise self._failure
        next_target = FoundTarget(str(int(target) + 1))
        while self._completion is None:
            outcome = self._connector.behavior.enter(NEXT)
            item = outcome.value if outcome is not None else self._advance()
            if isinstance(item, BaseException):
                self._failure = item
                raise item
            if isinstance(item, Completed):
                self._completion = item
                break
            yield item
            if isinstance(item, DocumentRef):
                yield next_target
                yield TargetExplored()
                return
        self._num_counted += 1
        is_truncating = self.max_counted_targets is not None
        if is_truncating:
            yield next_target
        # 秘密の URL の件数は、完了の対象で 1 回だけ申告する。
        secret_count = self._completion.secret_url_excluded_count if self._num_counted == 1 else 0
        yield TargetExplored(counted=True, secret_url_excluded_count=secret_count)

    def ensure_source_available(self) -> None:
        self._connector.behavior.enter(CHECK_SOURCE)

    def close(self) -> None:
        self._connector.behavior.enter(STREAM_CLOSE)
        self.closed = True

    def _advance(self) -> StreamItem:
        if not self._items:
            raise AssertionError("the scripted enumeration has no terminal item")
        return self._items.pop(0)


class FakeConnector(Connector):
    def __init__(
        self,
        items: Sequence[StreamItem] = (),
        documents: Mapping[object, FetchedDocument] | None = None,
    ) -> None:
        self.items = tuple(items)
        self.documents = dict(documents or {})
        self.behavior = FakeBehavior()
        self.streams: list[FakeEnumerationSession] = []
        self.fetch_calls: list[tuple[DocumentRef, int]] = []
        self.close_count = 0

    @classmethod
    def of(cls, files: Mapping[str, bytes], *, then: StreamItem | None = None) -> "FakeConnector":
        """名前を `external_id` と `locator` にして辞書の順に列挙し、`then`(既定は完了)で終える。"""
        refs = [DocumentRef(external_id=name, locator=name) for name in files]
        documents = {name: fetched_document(content, title=name) for name, content in files.items()}
        return cls([*refs, Completed() if then is None else then], documents)

    def open_enumeration(self, *, find_visited: FindVisited, resumed: bool) -> EnumerationSession:
        session = FakeEnumerationSession(self)
        self.streams.append(session)
        return session

    def fetch(self, ref: DocumentRef, max_bytes: int) -> FetchedDocument:
        self.fetch_calls.append((ref, max_bytes))
        outcome = self.behavior.enter(FETCH, str(ref.locator))
        if outcome is not None:
            return outcome.value
        fetched = self.documents.get(ref.locator)
        if fetched is None:
            raise ConnectorError.of(ErrorCategory.FETCH_NOT_FOUND, "no such document")
        if len(fetched.content) > max_bytes:
            raise ConnectorError.of(ErrorCategory.OVERSIZE, "too large")
        return fetched

    def close(self) -> None:
        self.behavior.enter(CONNECTOR_CLOSE)
        self.close_count += 1


class FakeConnectorType(ConnectorType):
    def __init__(self, connector: Connector | None = None) -> None:
        self.connector = connector if connector is not None else FakeConnector()
        self.behavior = FakeBehavior()
        self.validated_configs: list[object] = []
        self.created: list[tuple[str, object]] = []
        self.interrupts: list[Callable[[], bool] | None] = []

    def validate_config(self, connector_config: object) -> None:
        self.validated_configs.append(connector_config)
        self.behavior.enter(VALIDATE_CONFIG)

    def create(
        self,
        source_id: str,
        connector_config: object,
        *,
        interrupt: Callable[[], bool] | None = None,
    ) -> Connector:
        self.created.append((source_id, connector_config))
        self.interrupts.append(interrupt)
        self.behavior.enter(CREATE)
        return self.connector
