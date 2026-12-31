"""探索のループ: 手元の列・保存待ち・書き出し・`find_visited`(crawl-state の 4章)。

新規でも再開でも、同じ処理を通る。手順は `open`(列挙を始める)-> `prepare`(起点の登録と件数の
初期値)-> `explore`(探索。チャンクができるたびに返す)-> `remaining_chunks`(残りの文書)。
再開の手順は、`open` と `prepare` の間に入る。

- **対象を確定するのは、子の対象・文書の作成がすべて成功した後**(途中で落ちても子を失わない)。
  落ちたときに調べ直すのは、確定待ちの分まで
- **メモリに残るもの**は、手元の列・保存待ち・書いたキーのキャッシュ(いずれも上限つき)と件数
  だけで、発見した数に比例しない
- 重複と衝突は、規則適用前の `external_id` が同じなら重複、違えば衝突(interface 5.3)
"""

import hashlib
import logging
from collections import OrderedDict, deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timedelta

from loreley_crawler.common.clock import Clock
from loreley_crawler.common.display_text import format_display_text, replace_lone_surrogates
from loreley_crawler.common.log_context import ContextLogger, log_context
from loreley_crawler.connectors.interface import (
    Connector,
    ConnectorInterrupted,
    DocumentRef,
    EnumerationSession,
    EnumerationSkip,
    ErrorScope,
    ExplorationOrder,
    FoundTarget,
    TargetExplored,
    VisitedTarget,
    converting_unexpected_errors,
)
from loreley_crawler.crawl.constants import LOCAL_CHECKS
from loreley_crawler.crawl.failure import CrawlFailure
from loreley_crawler.crawl.run_record import RunRecord, call_store
from loreley_crawler.crawl.settings import CrawlSettings
from loreley_crawler.crawl.tally import RegistrationTally
from loreley_crawler.crawl_state import (
    CrawlStateStore,
    InvalidDocument,
    NewDocument,
    NewTarget,
    PendingDocument,
    PendingTarget,
    RunRef,
    RunTotals,
    TakeOrder,
    TargetSettlement,
    TargetStatus,
    merge_settlements,
)
from loreley_crawler.documents import (
    DocumentsSettings,
    EnumeratedDocument,
    InvalidExternalId,
    admit_document,
    apply_external_id_rules,
    check_exploration_item,
)
from loreley_crawler.jobs import FailureReason, JobContext

logger = ContextLogger(logging.getLogger(__name__))

# 最初の確定待ちから、この時間がたったら書き出す(長い待ちの対象が続くときのため)。
_MAX_SETTLE_DELAY = timedelta(seconds=5)
# 深さ優先の手元の列の上限。捨てたキーは保存してあるので、後で読み直せる。
_MAX_QUEUED_TARGETS = 1_000
# 書いたことを覚えるキーの上限。共通のナビゲーションのリンクを、ページごとに書かないため。
_MAX_REMEMBERED_KEYS = 50_000

_TAKE_ORDERS = {
    ExplorationOrder.OLDEST_FIRST: TakeOrder.OLDEST_FIRST,
    ExplorationOrder.NEWEST_FIRST: TakeOrder.NEWEST_FIRST,
}
# `next` の終わりの目印。`StopIteration` は、内部エラーに変換されないように送出させない。
_END = object()
_MISSING_DOCUMENTS_DETAIL = "保存した未処理の文書を取り出せない(クロール状態の不整合)"

ExplorationEvent = DocumentRef | EnumerationSkip | list[EnumeratedDocument]


class Exploration:
    def __init__(
        self,
        *,
        context: JobContext,
        connector: Connector,
        store: CrawlStateStore,
        run_record: RunRecord,
        tally: RegistrationTally,
        settings: CrawlSettings,
        documents_settings: DocumentsSettings,
        clock: Clock,
    ) -> None:
        self._context = context
        self._connector = connector
        self._store = store
        self._run_record = run_record
        self._tally = tally
        self._settings = settings
        self._documents_settings = documents_settings
        self._clock = clock
        self._session: EnumerationSession | None = None

        self._enumerated_count = 0
        self._pending_documents = 0
        self._counted_targets = 0
        self._next_seq = 1
        self._last_taken_seq = 0
        # 前の試行から引き継いだ記録の `seq` の上限。
        self._inherited_max_seq = 0
        self._is_truncated = False

        self._queue = _TargetQueue()
        self._written_keys = _WrittenKeys()
        self._new_targets: dict[str, NewTarget] = {}
        self._new_documents: dict[str, NewDocument] = {}
        self._invalid_documents: dict[str, InvalidDocument] = {}
        self._settlements: dict[str, TargetSettlement] = {}
        self._first_settlement_at: datetime | None = None
        self._exploring: str | None = None
        self._find_failure: Exception | None = None

    @property
    def _ref(self) -> RunRef:
        # 再開では、列挙を開いた後で、引き継ぐ実行のものに変わる。
        return self._run_record.ref

    @property
    def enumerated_count(self) -> int:
        """列挙した文書の数。`document_id` の重複を除く(`enumerated_count`。architecture 7.5)。"""
        return self._enumerated_count

    @property
    def truncated_at(self) -> int | None:
        """処理量の上限で打ち切ったときの、上限の値。打ち切らなければ None。"""
        return self._require_session().max_counted_targets if self._is_truncated else None

    def open(self, *, resumed: bool) -> None:
        """列挙を始める。未処理の対象がなくても呼ぶ(FS はこの中でマウント外れを確かめる)。"""
        with self._calling_connector():
            session = self._connector.open_enumeration(
                find_visited=self._find_visited, resumed=resumed
            )
            _check_session(session)
        self._session = session

    def prepare(self) -> RunTotals:
        """起点を登録し、保存した状態から件数と連番の初期値を取る(crawl-state の 4.1)。"""
        session = self._require_session()
        with self._calling_connector():
            start_keys = list(session.start_targets())
            if not all(isinstance(key, str) for key in start_keys):
                raise TypeError("start_targets must return strings")
        # 起点は毎回登録する。実行の記録を作った直後に落ちると、対象が 0 件のまま残るため。
        targets = [NewTarget(key, seq) for seq, key in enumerate(start_keys, 1)]
        if targets:
            self._call_store(lambda: self._store.add_targets(self._ref, targets))
        for key in start_keys:
            self._written_keys.add(key)
        totals = self.summarize()
        self._enumerated_count = totals.enumerated
        self._pending_documents = totals.pending_documents
        self._counted_targets = totals.counted_targets
        self._next_seq = max(totals.max_seq, len(targets)) + 1
        self._inherited_max_seq = totals.max_seq
        self._tally.carry_over(totals)
        self._check_enumeration_limit()
        return totals

    def explore(self) -> Iterator[ExplorationEvent]:
        """探索を進め、見つけた文書・スキップ・処理するチャンクを順に返す。

        呼び出し側は、スキップを受け取った時点で判定し、チャンクは次の要素を求める前に処理し終えて
        結果を保存する。
        """
        session = self._require_session()
        while True:
            if not self._queue:
                self._flush()
                self._refill()
                if not self._queue:
                    break
            # ちょうど上限の件数で尽きたときは打ち切りにしないので、対象があるときだけ判定する。
            limit = session.max_counted_targets
            if limit is not None and self._counted_targets >= limit:
                self._is_truncated = True
                break
            yield from self._explore_target(self._queue.pop())
            if self._is_settlement_due():
                self._flush()
            if self._pending_documents + len(self._new_documents) >= self._settings.chunk_size:
                self._flush()
                while self._pending_documents >= self._settings.chunk_size:
                    yield self._take_chunk()
        self._flush()
        with self._calling_connector():
            session.finish_exploration(truncated=self._is_truncated)

    def remaining_chunks(self) -> Iterator[list[EnumeratedDocument]]:
        """探索の後に残った文書を、なくなるまでチャンクにして返す。

        呼び出し側は、返した文書の結果を保存してから、次を求める。
        """
        while chunk := self._take_chunk():
            yield chunk

    def save_before_skip_limit_failure(self) -> None:
        """連続スキップの上限で失敗する前に、調べ中の対象(スキップあり)までを書く。

        書かないと、再開が同じ対象を数え直して、同じ場所で失敗し続ける(crawl-state の 6.3)。調べ中の
        対象は、見つけ残しがあっても、再開で未処理に戻して丸ごと調べ直すので、確定してよい。
        失敗しても、元の失敗を上書きしない。
        """
        if self._exploring is not None:
            self._add_settlements_of(self._exploring, TargetExplored(), has_skip=True)
        try:
            self._flush()
        except Exception as error:
            logger.warning(
                "could not save the exploration before failing: error=%s", type(error).__name__
            )

    def ensure_source_available(self) -> None:
        """データソースに届くことを Connector に確かめさせる。失敗は `ConnectorError`。"""
        session = self._require_session()
        with self._calling_connector():
            session.ensure_source_available()

    def summarize(self) -> RunTotals:
        return self._call_store(lambda: self._store.summarize(self._ref))

    def close(self) -> None:
        """列挙を閉じる(`Connector` は `fetch` に使い続けられる)。"""
        if self._session is not None:
            self._session.close()

    # --- 対象を調べる ---

    def _explore_target(self, target: PendingTarget) -> Iterator[DocumentRef | EnumerationSkip]:
        key = target.key
        self._exploring = key
        has_skip = False
        explored = TargetExplored()
        for item in self._items_of(target):
            match item:
                case TargetExplored():
                    explored = item
                case FoundTarget():
                    self._add_found_target(item.key)
                case DocumentRef():
                    self._add_document(item)
                    yield item
                case EnumerationSkip():
                    has_skip = True
                    yield item
            # 対象が大きくてもメモリに溜めないように、作成だけを先に書く。
            num_creations = (
                len(self._new_targets) + len(self._new_documents) + len(self._invalid_documents)
            )
            if num_creations >= self._settings.crawl_state_write_batch_size:
                self._write_creations()
        self._add_settlements_of(key, explored, has_skip=has_skip)
        # 深さ優先は次に子を調べるので、子の対象だけを先に書いて列に入れる。
        if self._require_session().order is ExplorationOrder.NEWEST_FIRST:
            self._write_targets()
        self._exploring = None

    def _items_of(
        self, target: PendingTarget
    ) -> Iterator[FoundTarget | DocumentRef | EnumerationSkip | TargetExplored]:
        """`explore` の戻り値を、形を確かめながら 1 件ずつ返す。"""
        session = self._require_session()
        with self._calling_connector():
            items = iter(session.explore(target.key, is_retry=target.is_retry))
        is_explored = False
        while True:
            self._context.check(LOCAL_CHECKS)
            with self._calling_connector():
                item = next(items, _END)
                if item is not _END:
                    if is_explored:
                        raise TypeError("explore returned a value after TargetExplored")
                    check_exploration_item(item)
                elif not is_explored:
                    raise TypeError("explore ended without TargetExplored")
            if item is _END:
                return
            is_explored = isinstance(item, TargetExplored)
            yield item

    @contextmanager
    def _calling_connector(self) -> Iterator[None]:
        """Connector を呼ぶ区間。失敗は `ConnectorError`(想定外の例外は内部エラー)にする。

        `find_visited` の中で起きた例外は、Connector に変換されないように `ConnectorInterrupted`
        にして通しているので、戻ってきたら元の例外を送出し直す。
        """
        try:
            with log_context(stage="enumerate"), converting_unexpected_errors(ErrorScope.SOURCE):
                yield
        finally:
            failure, self._find_failure = self._find_failure, None
            if failure is not None:
                raise failure

    def _find_visited(self, key: str) -> VisitedTarget | None:
        try:
            settlement = self._settlements.get(key)
            if settlement is not None and settlement.visited:
                return VisitedTarget(key, settlement.failure)
            known = self._call_store(lambda: self._store.find_target(self._ref, key))
        except Exception as error:
            self._find_failure = error
            raise ConnectorInterrupted from None
        if known is None or not known.visited:
            return None
        return VisitedTarget(key, known.failure)

    # --- 保存待ち ---

    def _add_found_target(self, key: str) -> None:
        if key in self._new_targets or key in self._written_keys:
            return
        self._new_targets[key] = NewTarget(key, self._take_seq())

    def _add_document(self, ref: DocumentRef) -> None:
        admitted = admit_document(
            ref, source_id=self._ref.source_id, settings=self._documents_settings
        )
        if isinstance(admitted, InvalidExternalId):
            # 識別子エラー: 登録も `last-seen` もしない。スキップの計数にも入れない
            # (architecture 6.3)。
            self._tally.record_invalid_id()
            self._invalid_documents.setdefault(
                ref.external_id,
                InvalidDocument(
                    external_id=ref.external_id,
                    display_external_id=replace_lone_surrogates(admitted.display_external_id),
                    error_message=replace_lone_surrogates(admitted.error.message),
                    seq=self._take_seq(),
                ),
            )
            return
        buffered = self._new_documents.get(admitted.document_id)
        if buffered is None:
            display_name = ref.display_name
            self._new_documents[admitted.document_id] = NewDocument(
                document_id=admitted.document_id,
                external_id=ref.external_id,
                locator=ref.locator,
                size_hint=ref.size_hint,
                display_name=(
                    None if display_name is None else replace_lone_surrogates(display_name)
                ),
                seq=self._take_seq(),
            )
        elif buffered.external_id != ref.external_id:
            raise self._collision(ref.external_id, admitted.document_id)

    def _add_settlements_of(self, key: str, explored: TargetExplored, *, has_skip: bool) -> None:
        # スキップした対象は、この探索で確定するキーをすべて `skipped` にする(再開時に同じ条件で
        # 調べ直すため)。
        status = TargetStatus.SKIPPED if has_skip else TargetStatus.DONE
        visited_by_key = {visited.key: visited for visited in explored.visited}
        own = visited_by_key.pop(key, None)
        self._add_settlement(
            TargetSettlement(
                key=key,
                seq=self._take_seq(),
                status=status,
                visited=own is not None,
                failure=None if own is None else own.failure,
                counted=explored.counted,
                secret_url_excluded_count=explored.secret_url_excluded_count,
            )
        )
        for visited in visited_by_key.values():
            self._add_settlement(
                TargetSettlement(
                    key=visited.key,
                    seq=self._take_seq(),
                    status=status,
                    visited=True,
                    failure=visited.failure,
                    counted=False,
                    secret_url_excluded_count=0,
                )
            )
            # 別の対象の転送先として処理済みになったキーは、調べない。
            self._queue.discard(visited.key)
        if explored.counted:
            self._counted_targets += 1

    def _add_settlement(self, incoming: TargetSettlement) -> None:
        current = self._settlements.get(incoming.key)
        self._settlements[incoming.key] = (
            incoming if current is None else merge_settlements(current, incoming)
        )
        if self._first_settlement_at is None:
            self._first_settlement_at = self._clock.now()

    def _is_settlement_due(self) -> bool:
        if len(self._settlements) >= self._settings.crawl_state_settle_targets:
            return True
        first_at = self._first_settlement_at
        return first_at is not None and self._clock.now() - first_at >= _MAX_SETTLE_DELAY

    def _flush(self) -> None:
        """作成 -> 確定 -> 件数の更新の順に書き出す。途中で失敗したら、対象を確定しない。"""
        self._write_creations()
        if self._settlements:
            settlements = list(self._settlements.values())
            self._call_store(lambda: self._store.settle_targets(self._ref, settlements))
            for settlement in settlements:
                self._written_keys.add(settlement.key)
            self._settlements.clear()
            self._first_settlement_at = None
        self._run_record.update_if_stale()

    def _write_creations(self) -> None:
        self._write_targets()
        self._write_documents()
        if self._invalid_documents:
            invalid = list(self._invalid_documents.values())
            self._call_store(lambda: self._store.add_invalid_documents(self._ref, invalid))
            self._invalid_documents.clear()

    def _write_targets(self) -> None:
        if not self._new_targets:
            return
        targets = list(self._new_targets.values())
        pending = self._call_store(lambda: self._store.add_targets(self._ref, targets))
        for target in targets:
            self._written_keys.add(target.key)
        self._new_targets.clear()
        if self._require_session().order is not ExplorationOrder.NEWEST_FIRST:
            return
        # 確定済みの子は返らないので、調べ直した親の配下を、もう一度たどらない。
        self._queue.push_newest(
            pending[target.key]
            for target in targets
            if target.key in pending
            and target.key != self._exploring
            and target.key not in self._settlements
        )

    def _write_documents(self) -> None:
        if not self._new_documents:
            return
        documents = list(self._new_documents.values())
        added = self._call_store(lambda: self._store.add_documents(self._ref, documents))
        self._new_documents.clear()
        self._enumerated_count += added.added_count
        self._pending_documents += added.added_count
        self._check_enumeration_limit()
        if added.collided is not None:
            raise self._collision(added.collided.external_id, added.collided.document_id)

    # --- 列と文書 ---

    def _refill(self) -> None:
        session = self._require_session()
        order = _TAKE_ORDERS[session.order]
        limit = self._settings.crawl_state_target_page_size
        targets = self._call_store(
            lambda: self._store.take_pending_targets(self._ref, limit=limit, order=order)
        )
        self._queue.refill(targets)

    def _take_chunk(self) -> list[EnumeratedDocument]:
        limit = self._settings.chunk_size
        documents = self._call_store(
            lambda: self._store.take_pending_documents(self._ref, limit=limit)
        )
        if documents:
            # 返した文書の結果が保存されていないと、同じ文書を取り出し続けて終わらない。
            if documents[0].seq <= self._last_taken_seq:
                raise RuntimeError("the outcomes of the taken documents were not saved")
            self._last_taken_seq = documents[-1].seq
        elif self._pending_documents > 0:
            # 件数が減らないまま取り出し続けないように、記録の欠落は失敗にする。
            raise CrawlFailure(FailureReason.INTERNAL_ERROR, _MISSING_DOCUMENTS_DETAIL)
        self._pending_documents -= len(documents)
        return [
            # 引き継いだ大きさは、中断の間の更新で古くなりうるので、取得で判定し直す。
            _to_enumerated(document, keeps_size_hint=document.seq > self._inherited_max_seq)
            for document in documents
        ]

    # --- 共通 ---

    def _check_enumeration_limit(self) -> None:
        limit = self._documents_settings.max_enumerated_documents
        if self._enumerated_count > limit:
            raise CrawlFailure(
                FailureReason.ENUMERATION_TOO_LARGE,
                f"列挙した文書数が上限 {limit} 件を超えた",
                unresumable_reason="enumeration_too_large",
            )

    def _collision(self, raw_external_id: str, document_id: str) -> CrawlFailure:
        # `failure_detail` には、後に検出された 1 件の切り詰めた external_id と、共有する
        # document_id を載せる(architecture CA-P-45)。
        display = format_display_text(
            raw_external_id, max_chars=self._documents_settings.display_max_chars
        )
        return CrawlFailure(
            FailureReason.EXTERNAL_ID_COLLISION,
            f"external_id が衝突している: `{display}` (document_id={document_id})",
            unresumable_reason="external_id_collision",
        )

    def _take_seq(self) -> int:
        seq = self._next_seq
        self._next_seq += 1
        return seq

    def _call_store[T](self, operation: Callable[[], T]) -> T:
        return call_store(self._context, operation)

    def _require_session(self) -> EnumerationSession:
        if self._session is None:
            raise RuntimeError("the enumeration has not started")
        return self._session


class _TargetQueue:
    """次に調べる対象の手元の列。先頭から取り出し、同じキーは 1 つだけ持つ。"""

    def __init__(self) -> None:
        self._keys: deque[str] = deque()
        self._targets: dict[str, PendingTarget] = {}

    def __len__(self) -> int:
        return len(self._keys)

    def refill(self, targets: Sequence[PendingTarget]) -> None:
        """取り出す順に並んだ対象を、空の列に入れる。"""
        for target in targets:
            self._keys.append(target.key)
            self._targets[target.key] = target

    def push_newest(self, targets: Iterable[PendingTarget]) -> None:
        """見つけた順に並んだ対象を、後に見つけたものから取り出すように入れる。"""
        for target in targets:
            if target.key in self._targets:
                continue
            self._keys.appendleft(target.key)
            self._targets[target.key] = target
        while len(self._keys) > _MAX_QUEUED_TARGETS:
            del self._targets[self._keys.pop()]

    def pop(self) -> PendingTarget:
        return self._targets.pop(self._keys.popleft())

    def discard(self, key: str) -> None:
        if key not in self._targets:
            return
        self._keys.remove(key)
        del self._targets[key]


class _WrittenKeys:
    """書いたことを確かめたキー。上限を超えたら古いものから忘れる。

    忘れても、もう一度書こうとするだけで、ストアが無視する。キーそのものではなく、短いハッシュを
    持つ。
    """

    def __init__(self) -> None:
        self._digests: OrderedDict[bytes, None] = OrderedDict()

    def __contains__(self, key: str) -> bool:
        return _digest_of(key) in self._digests

    def add(self, key: str) -> None:
        self._digests[_digest_of(key)] = None
        if len(self._digests) > _MAX_REMEMBERED_KEYS:
            self._digests.popitem(last=False)


def _digest_of(key: str) -> bytes:
    # FS のキーは孤立サロゲートを含みうる。
    return hashlib.sha256(key.encode("utf-8", "surrogatepass")).digest()[:16]


def _to_enumerated(document: PendingDocument, *, keeps_size_hint: bool) -> EnumeratedDocument:
    ref = DocumentRef(
        external_id=document.external_id,
        locator=document.locator,
        size_hint=document.size_hint if keeps_size_hint else None,
        display_name=document.display_name,
    )
    return EnumeratedDocument(
        document.document_id,
        apply_external_id_rules(document.external_id),
        ref,
        is_retry=document.is_retry,
    )


def _check_session(session: object) -> None:
    if not isinstance(session, EnumerationSession):
        raise TypeError("open_enumeration must return an EnumerationSession")
    if not isinstance(session.order, ExplorationOrder):
        raise TypeError("order of an EnumerationSession must be an ExplorationOrder")
    limit = session.max_counted_targets
    if limit is not None and (type(limit) is not int or limit < 1):
        raise TypeError("max_counted_targets must be None or a positive int")
