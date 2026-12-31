"""クロール状態の保存先の抽象(crawl-state の 3.2・3.3)。

実装するもの: `OpenSearchCrawlStateStore`(`infrastructure/opensearch`)と、テスト用のメモリ上の
実装(`tests/fakes/crawl_state_store.py`)。両方が次の契約を満たす(同じ契約テストを通す)。

1. **永続性**: 書き込みが正常に戻ったら、渡した全件が、プロセスが落ちても残る。1 件でも確かめ
   られなければ例外を送出する。その場合も、一部は書かれていることがある。
2. **冪等性**: どの書き込みも、例外の後やプロセスの再起動の後に、同じ引数でもう一度呼んでよい。
   結果は 1 回呼んだときと同じになる。
3. **前の書き込みが見える**: 読み取り(件数を含む)は、それより前に正常に戻った書き込みを
   すべて反映する(別のインスタンスの書き込みを含む)。反映できないときは例外を送出する。
4. **上書きしない**: `add_*` は既存の記録を変えない。確定した対象は、
   `return_skipped_to_pending` 以外では `pending` に戻らない。
5. **欠けた結果を返さない**: 読み取りの一部が失敗したら、残りを返さずに例外を送出する。
6. **例外**: 一時的な異常は `StoreUnavailableError`、直らない異常は
   `StoreUnexpectedResponseError`。内部では再試行しないので、呼び出し側が操作を丸ごと再試行する。
   `save_run`・`remove_run` の版が合わないときは、読み直して、自分が書こうとした内容になって
   いれば成功、そうでなければ `StoreUnavailableError("conflict")`。
7. **呼び出し元**: Job Runner のスレッドだけが、直列に呼ぶ。

`limit` を持つ操作は「最大 `limit` 件」で、実装の都合でそれより少ないことがある。呼び出し側は
0 件になるまで繰り返す。`limit` が 1 未満なら `ValueError`。
"""

from abc import ABC, abstractmethod
from collections.abc import Iterator, Sequence

from loreley_crawler.common.errors import StoreUnexpectedResponseError
from loreley_crawler.crawl_state.models import (
    AddedDocuments,
    DocumentOutcome,
    DocumentStatus,
    InvalidDocument,
    KnownTarget,
    MalformedRun,
    NewDocument,
    NewTarget,
    PendingDocument,
    PendingTarget,
    RunRef,
    RunState,
    RunTotals,
    StoredRun,
    TakeOrder,
    TargetSettlement,
)


class DocumentRecordMissingError(StoreUnexpectedResponseError):
    """状態を書こうとした文書の記録がない。

    ほかの想定外の応答と違い、保存した状態が欠けているので、呼び出し側はその実行を再開できない
    ものにする(crawl-state の 3.2)。そのために型で区別する。
    """

    def __init__(self) -> None:
        super().__init__("document_record_missing")


def require_positive_limit(limit: int) -> None:
    if limit < 1:
        raise ValueError("limit must be at least 1")


class CrawlStateStore(ABC):
    # --- 実行 ---

    @abstractmethod
    def load_run(self, source_id: str) -> StoredRun | MalformedRun | None:
        """ソースの実行の記録を読む。"""

    @abstractmethod
    def list_runs(self) -> list[StoredRun]:
        """全ソースの実行の記録(掃除用)。形式を読めないものは含めない。"""

    @abstractmethod
    def save_run(self, state: RunState, *, expected: StoredRun | MalformedRun | None) -> StoredRun:
        """`expected` が None なら作成し、あればその版のときだけ置き換える。"""

    @abstractmethod
    def remove_run(self, run: StoredRun) -> None:
        """その版のときだけ消す。すでになければ成功。"""

    # --- 探索対象 ---

    @abstractmethod
    def add_targets(self, ref: RunRef, targets: Sequence[NewTarget]) -> dict[str, PendingTarget]:
        """`pending` で作る。同じキーがあれば、状態を問わず何もしない。

        渡したキーのうち、呼び出しの後に `pending` であるものを、キーで引けるように返す(今回
        作ったものと、前からあって未処理のもの)。
        """

    @abstractmethod
    def find_target(self, ref: RunRef, key: str) -> KnownTarget | None: ...

    @abstractmethod
    def settle_targets(self, ref: RunRef, settlements: Sequence[TargetSettlement]) -> None:
        """`pending` なら確定し、記録がなければ確定した状態で作る。

        確定済みの記録を変えるのは、`merge_settlements` が置き換える場合だけ。
        """

    @abstractmethod
    def take_pending_targets(
        self, ref: RunRef, *, limit: int, order: TakeOrder
    ) -> list[PendingTarget]:
        """`pending` の対象を、`order` の順に最大 `limit` 件返す。状態は変えない。"""

    # --- 文書 ---

    @abstractmethod
    def add_documents(self, ref: RunRef, documents: Sequence[NewDocument]) -> AddedDocuments:
        """`pending` で作る。同じ `document_id` は、`external_id` が同じなら重複として無視し、
        違えば `collided` に入れる。

        `added_count` は今回作った件数。応答を失った自分の書き込み(`seq` が同じ)も数えるので、
        同じ引数でもう一度呼んでも同じ値になる。
        """

    @abstractmethod
    def add_invalid_documents(self, ref: RunRef, documents: Sequence[InvalidDocument]) -> None:
        """`invalid` で作る。同じ `external_id` があれば何もしない。"""

    @abstractmethod
    def settle_documents(self, ref: RunRef, outcomes: Sequence[DocumentOutcome]) -> None:
        """状態と登録結果を書く。

        記録がない `document_id` があれば、作らずに `DocumentRecordMissingError`(記録の欠落を
        隠さないため)。
        """

    @abstractmethod
    def take_pending_documents(self, ref: RunRef, *, limit: int) -> list[PendingDocument]:
        """`pending` を `seq` の古い順に最大 `limit` 件返す。状態は変えない。"""

    @abstractmethod
    def find_document_statuses(
        self, ref: RunRef, document_ids: Sequence[str]
    ) -> dict[str, DocumentStatus]:
        """記録のない `document_id` は、結果に入れない。"""

    @abstractmethod
    def iterate_document_ids(self, ref: RunRef, status: DocumentStatus) -> Iterator[list[str]]:
        """その状態の `document_id` を、`seq` の古い順にページで返す。

        `INVALID` の文書は `document_id` を持たないので、指定すると `ValueError`。
        """

    @abstractmethod
    def list_invalid_documents(self, ref: RunRef, *, limit: int) -> list[InvalidDocument]:
        """古い順に最大 `limit` 件。"""

    # --- 再開・集計・削除 ---

    @abstractmethod
    def return_skipped_to_pending(self, ref: RunRef, *, limit: int) -> int:
        """`skipped` の対象と文書を、合わせて最大 `limit` 件 `pending` に戻し、付随する項目を
        初期値に戻す。戻した件数を返す。

        戻したものは `is_retry` が真になり、確定(`settle_*`)するまで保たれる。
        """

    @abstractmethod
    def summarize(self, ref: RunRef) -> RunTotals: ...

    @abstractmethod
    def delete_unreferenced_items(self, *, limit: int) -> int:
        """`active` な実行のものでない対象・文書を、最大 `limit` 件消し、件数を返す。"""

    @abstractmethod
    def delete_source(self, source_id: str, *, limit: int) -> int:
        """先に実行の記録を消し(なければ何もしない)、次にそのソースの対象・文書を最大 `limit` 件
        消す。消した対象・文書の件数を返す。
        """
