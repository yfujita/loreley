"""クロール状態の型(crawl-state の 2章・3.1)。保存の技術には依存しない。

記録は「実行(1 ソース 1 件)」「探索対象」「文書」の 3 種類。意味と状態遷移の正本は
`docs/v0.x/system-design/crawler/crawl-state-v0.1.md`。
"""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from loreley_crawler.common.timestamps import format_instant, parse_instant

# 次のどれかを変えたら上げる。`connector_config` に現れないので、上げ忘れると、違う規則で作った
# 状態を黙って再開する: 状態の形式(項目、`failure` の中身)、Web の URL の正規化、`external_id` の
# 規則と `document_id` の算出、範囲の規則(Web の範囲の判定と既定で除く拡張子、FS の既定の拡張子と
# 隠しファイル・リンクの判定)。
STATE_FORMAT_VERSION = 1


class TakeOrder(StrEnum):
    """未処理の探索対象を取り出す順(`seq` の順)。"""

    OLDEST_FIRST = "oldest_first"
    NEWEST_FIRST = "newest_first"


class RunStatus(StrEnum):
    ACTIVE = "active"
    UNRESUMABLE = "unresumable"


class TargetStatus(StrEnum):
    PENDING = "pending"
    DONE = "done"
    SKIPPED = "skipped"


class DocumentStatus(StrEnum):
    PENDING = "pending"
    REGISTERED = "registered"
    OVERSIZE = "oversize"
    SKIPPED = "skipped"
    INVALID = "invalid"


class RegisteredChange(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    UNCHANGED = "unchanged"


@dataclass(frozen=True)
class RunRef:
    """探索対象・文書が属する実行。"""

    source_id: str
    run_id: str


@dataclass(frozen=True)
class Compatibility:
    """再開してよいかを比べる値(crawl-state の 5.2)。"""

    format_version: int
    connector_type: str
    connector_config_digest: str
    force_delete: bool
    rewrite_mode: bool
    max_raw_bytes: int


@dataclass(frozen=True)
class RunState:
    ref: RunRef
    job_id: str
    attempt: int
    status: RunStatus
    unresumable_reason: str | None
    compatibility: Compatibility
    started_at: datetime
    updated_at: datetime
    # ジョブが数えた列挙数(crawl-state の 6.4)。新規は 0。
    expected_enumerated_count: int

    def __post_init__(self) -> None:
        # 日時は保存の精度(UTC・ミリ秒)にそろえる。書いた値と読んだ値が等しくなり、版が合わない
        # ときに「自分が書いた内容か」を値の比較で判定できる。
        for name in ("started_at", "updated_at"):
            stored_precision = parse_instant(format_instant(getattr(self, name)))
            object.__setattr__(self, name, stored_precision)


@dataclass(frozen=True)
class StoredRun:
    """保存されている実行の記録。`version` はストアだけが解釈する。"""

    state: RunState
    version: object


@dataclass(frozen=True)
class MalformedRun:
    """記録はあるが、形式を読めない。置き換えるために版だけを持つ。"""

    version: object


@dataclass(frozen=True)
class NewTarget:
    key: str
    seq: int


@dataclass(frozen=True)
class PendingTarget:
    """未処理の対象。`is_retry` は、`skipped` から戻したもの(確定するまで保たれる)。"""

    key: str
    is_retry: bool = False


@dataclass(frozen=True)
class TargetSettlement:
    """探索対象の確定。`status` は `DONE` か `SKIPPED`。`seq` は、記録がなくて作るときだけ使う。"""

    key: str
    seq: int
    status: TargetStatus
    visited: bool
    failure: str | None
    counted: bool
    secret_url_excluded_count: int


def merge_settlements(current: TargetSettlement, incoming: TargetSettlement) -> TargetSettlement:
    """確定済みの `current` に `incoming` を重ねた結果(crawl-state の 3.2)。

    確定は原則として変えない。応答を見ずに確定したもの(`visited` が偽)だけは、応答を見た確定で
    置き換える。置き換えないときは `current` をそのまま返す。
    """
    if current.visited or not incoming.visited:
        return current
    return replace(
        incoming,
        seq=current.seq,
        counted=current.counted or incoming.counted,
        secret_url_excluded_count=(
            current.secret_url_excluded_count + incoming.secret_url_excluded_count
        ),
    )


@dataclass(frozen=True)
class KnownTarget:
    status: TargetStatus
    visited: bool
    failure: str | None


@dataclass(frozen=True)
class _DocumentFields:
    document_id: str
    external_id: str  # 識別子の規則を適用する前の値
    locator: str
    size_hint: int | None
    display_name: str | None
    seq: int


@dataclass(frozen=True)
class NewDocument(_DocumentFields):
    """列挙で見つけた、これから保存する文書。"""


@dataclass(frozen=True)
class PendingDocument(_DocumentFields):
    """保存されていて、取得・登録を終えていない文書。

    `is_retry` は、`skipped` から戻したもの(確定するまで保たれる)。
    """

    is_retry: bool = False


@dataclass(frozen=True)
class InvalidDocument:
    """識別子の規則に合わない文書。`document_id` を持たない。"""

    external_id: str  # 識別子の規則を適用する前の値
    display_external_id: str
    error_message: str
    seq: int


@dataclass(frozen=True)
class DocumentOutcome:
    """文書の状態の更新。`status` は `INVALID` 以外。`PENDING` は未処理に戻す。

    `change`・`extract_failed` を保存するのは `REGISTERED` だけ。
    """

    document_id: str
    status: DocumentStatus
    change: RegisteredChange | None = None
    extract_failed: bool = False


@dataclass(frozen=True)
class AddedDocuments:
    added_count: int
    # 同じ `document_id` で `external_id` が違う文書(最初の 1 件)。
    collided: NewDocument | None


@dataclass(frozen=True)
class RunTotals:
    pending_targets: int
    pending_retry_targets: int  # `pending_targets` のうち、スキップから戻して調べ直していないもの
    counted_targets: int
    secret_url_excluded_count: int
    pending_documents: int
    created: int
    updated: int
    unchanged: int
    extract_failed: int
    skipped: int  # 取得か登録でスキップした文書
    oversize: int
    invalid: int
    max_seq: int  # 探索対象と文書を通した最大値。記録がなければ 0

    @property
    def enumerated(self) -> int:
        """列挙した文書の数(識別子エラーは含まない)。"""
        return (
            self.pending_documents
            + self.created
            + self.updated
            + self.unchanged
            + self.skipped
            + self.oversize
        )
