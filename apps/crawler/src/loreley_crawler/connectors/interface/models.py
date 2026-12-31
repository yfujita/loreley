"""Connector が返す値(interface 3.2・4章)。いずれも変更できない。

対象のキー(`str`)は、1 つの実行の中で探索の対象を一意に表し、プロセスをまたいで同じ対象を指す
(Web は正規化した URL、FS は `root` からの相対パスで、`root` は空文字列)。キーと `locator` は
保存して後で使うので、再起動で変わる値(ファイルディスクリプタ、inode、一覧の位置など)にしない。
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


@dataclass(frozen=True)
class DocumentRef:
    """列挙が返す 1 件分の参照。

    - `external_id`: 規則適用前の値(interface 5.1)。規則の適用は `documents` が行う
    - `locator`: Connector が `fetch` で文書を再解決するための値。本体は中身を見ない。保存して
      後で使うので、文字列にする
    - `size_hint`: 取得前に分かる原本のバイト数(任意)
    - `display_name`: ログに出してよい対象の表示形(任意)。Connector が秘密を伏せて整形した値を
      入れる。同一性の判定・取得・記録には使わない
    """

    external_id: str
    locator: str
    size_hint: int | None = None
    display_name: str | None = None


@dataclass(frozen=True)
class DocumentMetadata:
    """文書のメタデータ(interface 4章)。`size`・`content_hash` は共通処理が導出するので持たない。"""

    title: str
    mime_type: str
    source_updated_at: datetime | None
    path: str | None = None
    url: str | None = None

    def __post_init__(self) -> None:
        # `None` はデータソースが更新日時を示さないこと(interface 4章)。値があるときだけ検査する。
        if self.source_updated_at is None:
            return
        # オフセットなしの日時は、Indexer がバッチ全体を 400 にする(K59)。
        if self.source_updated_at.utcoffset() is None:
            raise ValueError("source_updated_at must include a timezone offset")


@dataclass(frozen=True)
class FetchedDocument:
    """取得の結果。`content` は原本の全体(MVP は参照ではなく原本そのものを渡す)。"""

    content: bytes
    metadata: DocumentMetadata


class EnumerationSkipReason(StrEnum):
    """列挙できずに飛ばした理由(interface 3.2)。どの観測がどれになるかは各 Connector が決める。"""

    ACCESS_DENIED = "access_denied"
    UNREACHABLE = "unreachable"
    NOT_FOUND = "not_found"
    REDIRECT_REFUSED = "redirect_refused"
    ROBOTS_UNAVAILABLE = "robots_unavailable"
    CONNECTION_NOT_ALLOWED = "connection_not_allowed"
    UNPARSABLE = "unparsable"
    OTHER = "other"


@dataclass(frozen=True)
class EnumerationSkip:
    """列挙できずに飛ばした対象 1 件(interface 3.2・3.3 の 2b・10)。列挙の終端ではない。

    - `message`: 理由の説明文。ログと `failure_detail` に出してよい文字列
    - `display_name`: 対象の表示形。作り方は `DocumentRef.display_name` と同じ
    - `consecutive_count`: この対象を含む、連続してスキップした件数(1 以上)。データソースから
      正常に読めたら Connector が数え直す(データソースに触れない判定では戻さない)。上限との
      比較は `crawl` がするので、Connector は上限を知らずに申告を続ける
    - `is_retry`: 再試行の対象(`explore` の `is_retry`)の中のスキップ。連続の件数に数えないので
      (増やしも 0 に戻しもしない)、`consecutive_count` は直前までの値(0 以上)
    """

    reason: EnumerationSkipReason
    message: str
    display_name: str
    consecutive_count: int
    is_retry: bool = False


class ExplorationOrder(StrEnum):
    """`crawl` が探索の対象を取り出す順。"""

    OLDEST_FIRST = "oldest_first"  # 見つけた順(幅優先)
    NEWEST_FIRST = "newest_first"  # 新しく見つけた方から(深さ優先)


@dataclass(frozen=True)
class FoundTarget:
    """`explore` が返す、次に調べる対象。発見済みかどうかは `crawl` が判定する。"""

    key: str


@dataclass(frozen=True)
class VisitedTarget:
    """応答を見て処理済みになった対象(Web の転送の途中と最終の URL)。

    `failure` は、応答を見てスキップと決めた理由。Connector だけが解釈する ASCII の文字列。
    """

    key: str
    failure: str | None = None


@dataclass(frozen=True)
class TargetExplored:
    """1 つの対象を調べ終えた目印。`explore` の最後に必ず 1 つ返す。

    これを返さずに終わった探索は、終わったとみなさない(interface 3.3 の 1)。
    """

    # この探索で応答を見て処理済みにしたキー。対象自身を含めてよい。
    visited: tuple[VisitedTarget, ...] = ()
    # 処理量の上限(`max_counted_targets`)に数える。
    counted: bool = False
    # 認証値を含みうるため範囲外にした URL のうち、この探索で新しく数えた件数(interface 3.3 の
    # 8)。観測のためだけで、列挙の成否・削除を変えない。
    secret_url_excluded_count: int = 0
