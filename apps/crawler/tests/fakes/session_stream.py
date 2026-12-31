"""列挙を、共通の探索のループ(`Exploration`)とメモリのストアで 1 件ずつ進める、テスト用の窓口。

Connector のテストが、探索の順序・件数・スキップを確かめるためのもの。`next()` は文書か飛ばした
対象を返し、完了すれば `Completed` を返し、列挙の失敗は例外を送出する(終端の後の `next()` は、
同じ終端を繰り返す)。
"""

from collections.abc import Iterator
from dataclasses import dataclass

from loreley_crawler.common.retry import Retrier
from loreley_crawler.connectors.interface import (
    Connector,
    ConnectorError,
    DocumentRef,
    EnumerationSkip,
    ErrorCategory,
)
from loreley_crawler.crawl.exploration import Exploration, ExplorationEvent
from loreley_crawler.crawl.run_record import RunRecord
from loreley_crawler.crawl.settings import CrawlSettings
from loreley_crawler.crawl.tally import RegistrationTally
from loreley_crawler.crawl_state import (
    DocumentOutcome,
    DocumentStatus,
    InvalidDocument,
    RegisteredChange,
    RunRef,
)
from loreley_crawler.documents import DocumentsSettings, EnumeratedDocument
from loreley_crawler.jobs import Check
from tests.fakes.clock import FixedClock
from tests.fakes.crawl_state_store import MemoryCrawlStateStore
from tests.jobs.support import NO_WAIT_RETRIER


@dataclass(frozen=True)
class Completed:
    """列挙の完了。打ち切ったときは `truncated_at_page_limit` に上限の値が入る。"""

    secret_url_excluded_count: int = 0
    truncated_at_page_limit: int | None = None


def without_stage(message: str) -> str:
    """探索のループがログに付ける段階の表示を除く(Connector のログの文面だけを確かめるため)。"""
    return message.replace("[stage=enumerate] ", "", 1)


class _UncheckedContext:
    """確認点を持たない `JobContext` の代わり(中断は Connector の `interrupt` で確かめる)。"""

    def check(self, checks: Check) -> None:
        pass

    def retrier(self, checks: Check) -> Retrier:
        return NO_WAIT_RETRIER


@dataclass(frozen=True)
class ExplorationEnv:
    """探索 1 回分と、その書き込み先。"""

    exploration: Exploration
    store: MemoryCrawlStateStore
    ref: RunRef
    clock: FixedClock


def new_exploration(
    connector: Connector,
    *,
    source_id: str = "src-stream",
    settings: CrawlSettings | None = None,
    documents_settings: DocumentsSettings | None = None,
) -> ExplorationEnv:
    context = _UncheckedContext()
    store = MemoryCrawlStateStore()
    clock = FixedClock()
    ref = RunRef(source_id, "job-stream")
    run_record = RunRecord(
        context=context,  # type: ignore[arg-type]
        store=store,
        clock=clock,
        ref=ref,
        enumerated_count=lambda: exploration.enumerated_count,
    )
    exploration = Exploration(
        context=context,  # type: ignore[arg-type]
        connector=connector,
        store=store,
        run_record=run_record,
        tally=RegistrationTally(),
        settings=settings or CrawlSettings(),
        documents_settings=documents_settings or DocumentsSettings(),
        clock=clock,
    )
    return ExplorationEnv(exploration, store, ref, clock)


def settle(env: ExplorationEnv, chunk: list[EnumeratedDocument]) -> None:
    """文書の処理を終えた扱いにする(結果を保存しないと、同じ文書がまた返る)。"""
    env.store.settle_documents(
        env.ref,
        [
            DocumentOutcome(
                document.document_id, DocumentStatus.REGISTERED, RegisteredChange.CREATED
            )
            for document in chunk
        ],
    )


def drain_exploration(
    env: ExplorationEnv,
) -> tuple[list[EnumerationSkip], list[EnumeratedDocument]]:
    """最後まで進め、(返ったスキップ, 処理するために返った文書)を返す。"""
    skips: list[EnumerationSkip] = []
    documents: list[EnumeratedDocument] = []
    for event in env.exploration.explore():
        if isinstance(event, list):
            documents.extend(event)
            settle(env, event)
        elif isinstance(event, EnumerationSkip):
            skips.append(event)
    for chunk in env.exploration.remaining_chunks():
        documents.extend(chunk)
        settle(env, chunk)
    return skips, documents


def explore_to_the_end(
    connector: Connector, *, source_id: str
) -> tuple[list[EnumeratedDocument], list[InvalidDocument]]:
    """共通の処理を最後まで通し、受け付けた文書と識別子エラーの文書を返す。"""
    env = new_exploration(connector, source_id=source_id)
    env.exploration.open(resumed=False)
    env.exploration.prepare()
    _, documents = drain_exploration(env)
    return documents, env.store.list_invalid_documents(env.ref, limit=1_000)


class SessionStream:
    def __init__(self, connector: Connector) -> None:
        # 文書の処理はしないので、チャンクを作らせない。
        env = new_exploration(connector, settings=CrawlSettings(chunk_size=1_000_000))
        self._exploration = env.exploration
        self._terminal: Completed | BaseException | None = None
        self._is_closed = False
        try:
            self._exploration.open(resumed=False)
            self._exploration.prepare()
        except ConnectorError as error:
            raise _original_of(error) from None
        self._events: Iterator[ExplorationEvent] = self._exploration.explore()

    def next(self) -> DocumentRef | EnumerationSkip | Completed:
        if self._is_closed:
            raise RuntimeError("enumeration stream is closed")
        if isinstance(self._terminal, BaseException):
            raise self._terminal
        if self._terminal is not None:
            return self._terminal
        try:
            for event in self._events:
                if not isinstance(event, list):
                    return event
            self._terminal = Completed(
                secret_url_excluded_count=self._exploration.summarize().secret_url_excluded_count,
                truncated_at_page_limit=self._exploration.truncated_at,
            )
        except ConnectorError as error:
            self._terminal = _original_of(error)
            raise self._terminal from None
        except BaseException as error:
            self._terminal = error
            raise
        return self._terminal

    def close(self) -> None:
        self._is_closed = True
        self._exploration.close()


def open_stream(connector: Connector) -> SessionStream:
    return SessionStream(connector)


def _original_of(error: ConnectorError) -> BaseException:
    """共通の処理が内部エラーに変換した例外は、Connector が送出した元の例外に戻す。"""
    original = error.__context__
    is_converted = (
        error.category is ErrorCategory.CONNECTOR_INTERNAL_ERROR
        and original is not None
        and not isinstance(original, ConnectorError)
    )
    return original if is_converted else error
