"""Connector の抽象(interface 3.2)。

呼び出しの規則:
- 同じ `Connector` への呼び出し(`close` を含む)は、Job Runner のスレッドだけが直列に行う
  (module R9)。並行呼び出しへの対応は要らない。
- Connector は内部でリトライしない(CI-P-5。列挙中の HTTP 取得と OS の呼び出しは例外。3.1)。
  失敗は `ConnectorError` で表す。`create` の `interrupt` が真を返したための中断は
  `ConnectorInterrupted` で表す(失敗ではない)。
"""

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator, Sequence

from loreley_crawler.connectors.interface.models import (
    DocumentRef,
    EnumerationSkip,
    ExplorationOrder,
    FetchedDocument,
    FoundTarget,
    TargetExplored,
    VisitedTarget,
)

# そのキーが「応答を見て処理済み」なら返す。
FindVisited = Callable[[str], VisitedTarget | None]


class EnumerationSession(ABC):
    """1 つのジョブの列挙。対象を 1 つずつ調べる(interface 3.2・3.3)。

    対象の待ち行列、発見済み・処理済みの管理、処理量の計数、完了の判定は `crawl` が行う。連続
    スキップの件数、リトライの残り、ログ用の件数は、このセッションが持つ(保存しないので、再開
    すると初期値から始まる)。再開で調べ直す対象(前にスキップしたもの)の中のスキップは、連続の
    件数に数えない(成功した後の調べ直しが続くと、失敗だけが並ぶため)。
    """

    order: ExplorationOrder
    # 処理量の上限(Web の `max_pages`)。上限を持たない Connector(FS)は None。
    max_counted_targets: int | None

    @abstractmethod
    def start_targets(self) -> Sequence[str]:
        """起点のキー(設定の順)。"""

    @abstractmethod
    def explore(
        self, target: str, *, is_retry: bool = False
    ) -> Iterator[FoundTarget | DocumentRef | EnumerationSkip | TargetExplored]:
        """`target` を調べ、見つけたものを順に返して、`TargetExplored` で終える。

        `is_retry` は、前にスキップした対象の調べ直しなら真。その中の `EnumerationSkip` は
        `is_retry` を真にし、連続の件数を増やしも 0 に戻しもしない。データソースから正常に読めた
        ときは、通常どおり 0 に戻す。

        - 起点の失敗と続けられない失敗は `ConnectorError`。例外の後、このセッションは使えない
        - 起点以外の対象を判定できないときは、`EnumerationSkip` を返して続ける(3.3 の 2b)
        - `TargetExplored` を返してよいのは、その対象から見つかるものをすべて返したか、返せ
          なかったものを `EnumerationSkip` で申告したときだけ
        - 同じ対象を何度でも調べられる。発見済みの判定はしない
        - 見つけたものを全件ためずに返す
        """

    @abstractmethod
    def ensure_source_available(self) -> None:
        """データソース全体に今も届くことを確かめる。届かなければ `ConnectorError`。

        `crawl` が再開したクロールで呼ぶ(`explore` の戻り値を受け取っている途中のこともある)。
        再試行の失敗は連続の件数に数えないので、ソース全体の停止をここで見つける。
        """

    def finish_exploration(self, *, truncated: bool) -> None:  # noqa: B027
        """`crawl` が探索を終えたことの通知。`truncated` は処理量の上限で打ち切ったこと。

        終わりの件数をログに出す Connector のためのもの(完了と打ち切りは `crawl` が判断するので、
        Connector からは分からない)。
        """

    @abstractmethod
    def close(self) -> None:
        """途中の `explore` も打ち切る。`Connector` は `fetch` に使い続けられる。"""


class Connector(ABC):
    """データソースの列挙と取得。`ConnectorType.create` が作る。"""

    @abstractmethod
    def open_enumeration(self, *, find_visited: FindVisited, resumed: bool) -> EnumerationSession:
        """列挙を始める。1 つのジョブで 1 回、最初の `explore`・`fetch` より前に呼ぶ。

        `find_visited` は `explore` の中からだけ呼ぶ。`ConnectorInterrupted` を送出することがあり、
        Connector は捕まえずに通す。`resumed` は、中断したクロールの続きなら真。始める前の確認は
        この中で終える(失敗は `ConnectorError`)。
        """

    @abstractmethod
    def fetch(self, ref: DocumentRef, max_bytes: int) -> FetchedDocument:
        """文書の原本とメタデータを得る。何度でも呼べる(呼ぶたびに読み直す)。

        原本が `max_bytes` を超えるときは、全体を読み込まずに `oversize` を送出する。
        """

    @abstractmethod
    def close(self) -> None:
        """保持している接続・ハンドルなどを解放する。"""


class ConnectorType(ABC):
    """`connector_type` ごとに 1 つ。設定の検証と `Connector` の生成。"""

    @abstractmethod
    def validate_config(self, connector_config: object) -> None:
        """設定の構文・型・値域・項目間の整合を確認する。I/O をしない。

        違反は `config_invalid` の `ConnectorError`。`connector_config` は JSON から得た値で、
        オブジェクトとは限らない(型の違反も検出すること)。
        """

    @abstractmethod
    def create(
        self,
        source_id: str,
        connector_config: object,
        *,
        interrupt: Callable[[], bool] | None = None,
    ) -> Connector:
        """`Connector` を作る。接続を伴う確認(FS ではルートの確認)の失敗は `ConnectorError`。

        `interrupt` は、取り消しが要求された、または所有権を失ったときに真を返す関数(interface
        3.2。Job Runner のスレッドからだけ呼ぶ)。1 回の操作が長く戻らない Connector が、待ちの
        途中で呼び、真なら `ConnectorInterrupted` を送出する。使わない Connector は無視してよい。
        """
