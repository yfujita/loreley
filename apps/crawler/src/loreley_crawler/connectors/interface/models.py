"""Connector が返す値(interface 3.2・4章)。いずれも変更できない。"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


@dataclass(frozen=True)
class DocumentRef:
    """列挙が返す 1 件分の参照。

    - `external_id`: 規則適用前の値(interface 5.1)。規則の適用は `documents` が行う
    - `locator`: Connector が `fetch` で文書を再解決するための値。本体は中身を見ない
    - `size_hint`: 取得前に分かる原本のバイト数(任意)
    - `display_name`: ログに出してよい対象の表示形(任意)。Connector が秘密を伏せて整形した値を
      入れる。同一性の判定・取得・記録には使わない
    """

    external_id: str
    locator: object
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
    """

    reason: EnumerationSkipReason
    message: str
    display_name: str
    consecutive_count: int


@dataclass(frozen=True)
class Completed:
    """列挙の完了の目印。`next()` が返す。

    Python の反復の終わり(`StopIteration`)を完了に使わない。終端なしで途切れた列挙を、完了と
    区別するため(interface 3.3 の 1)。
    """

    # 認証値を含みうるため範囲外にした URL の件数(interface 3.3 の 8)。観測のためだけで、列挙の
    # 成否・削除を変えない。該当しない Connector(FS)は既定の 0 のまま。
    secret_url_excluded_count: int = 0
    # 管理者が指定した処理量の上限(Web の `max_pages`)で列挙を打ち切ったときの、上限の値
    # (interface 3.3 の 2a・9)。打ち切らなかったときと、上限を持たない Connector(FS)は None。
    truncated_at_page_limit: int | None = None
