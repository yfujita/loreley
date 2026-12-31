"""Reader の入口(Protocol)と、Reader が返す素の値の型(D 4.8。C 3.3)。

`admin` が `infrastructure.opensearch` から import してよいのは、この Protocol と型だけ(D 6章 R6)。
**どの Protocol にも書き込みを表すメソッドを置かない**(R8 (c)。`tests/architecture` が検査する)。

Reader の各メソッドは `Ok(値)` か `Failed` を返し、OpenSearch 由来の例外を呼び出し側へ漏らさない
(C 8.6)。例外になるのは、呼び出し側の誤り(窓を超えるページ指定など)だけで、`ValueError`。

`mget` を使うメソッド(`get_locks`・`get_jobs`・`get`・`get_result`)は、文書ごとに成否を返す
(他の文書の結果は使える。C 3.2)。`mget` 全体が失敗したときは、すべての ID が同じ `Failed`。

EP-15 の中継の層(`RequestRelay`)は Reader ではなく、別の経路(`request_relay.py`)。失敗は
`Ok / Failed` ではなく例外で返す(通信の失敗は `RelayUnavailableError`、呼び出しの不具合は
`RelayGuardViolationError`。C 3.8)。
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from loreley_api.common.results import Result

# 文書の `_source`。値は Crawler・Indexer が書いたもので、読めるかどうかは導出が確かめる(C 5.0)。
type Source = Mapping[str, object]

# C 9章の固定の上限。`admin` は `common` にしか依存しない葉(`admin.base`)にも同じ値を持つ。
MAX_RESULT_WINDOW = 10_000
MAX_ITEMS_PER_PAGE = 100
# `loreley-sources` の全件取得の上限。超えたら取りこぼしを避けるため `Failed`(B 3.1)。
MAX_SOURCES = 10_000
# `existence`(R-11)の 1 回の問い合わせの上限(`MAX_ITEMS_PER_PAGE` と同じ)。
MAX_EXISTENCE_IDS = 100

# `JobBrief` の項目(C 3.3 R-3)。
JOB_BRIEF_FIELDS: tuple[str, ...] = (
    "job_id",
    "source_id",
    "job_type",
    "trigger",
    "status",
    "force_delete",
    "rewrite_mode",
    "queued_at",
    "started_at",
    "finished_at",
    "failure_reason",
)
# EP-10 のジョブ詳細の項目(C 3.3 R-5)。`finish_notice` は ID の一覧を持つので、必要な項目だけ読む。
JOB_DETAIL_FIELDS: tuple[str, ...] = (
    *JOB_BRIEF_FIELDS,
    "failure_detail",
    "warnings",
    "registration",
    "deletion_summary",
    "confirmation",
    "settings_snapshot",
    "finish_notice.send_started_at",
    "resume_if_available",
    "resume",
)
LOCK_FIELDS: tuple[str, ...] = (
    "record_type",
    "source_id",
    "job_id",
    "lease_expires_at",
    "acquired_at",
)

CountTarget = Literal["document_count", "skipped", "oversize", "extract_failed", "summary_pending"]


@dataclass(frozen=True)
class StoredRecord:
    """取得した文書 1 件。`record_id` は文書の `_id`(`job_id` の元になる。C 5.0)。"""

    record_id: str
    # 読み取りで指定した項目(`_source_includes`)だけが入る。`mget` で `record_type` を確かめる
    # メソッドでは、指定になくても `record_type` が入ることがある。
    source: Source


@dataclass(frozen=True)
class PageRequest:
    """ページ指定。`page * items_per_page` は窓(10,000)を超えられない(C 3.2。API 層で検証済み)。"""

    page: int
    items_per_page: int
    # 並べ替えの項目(一覧ごとに 1 つ。B 2.1)を降順にするか。同順位は ID の昇順。
    descending: bool

    def __post_init__(self) -> None:
        if self.page < 1:
            raise ValueError("page must be at least 1")
        if not 1 <= self.items_per_page <= MAX_ITEMS_PER_PAGE:
            raise ValueError("items_per_page is out of range")
        if self.page * self.items_per_page > MAX_RESULT_WINDOW:
            raise ValueError("page window exceeds the result window")

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.items_per_page


@dataclass(frozen=True)
class Page:
    """一覧の 1 ページ。`total` は絞り込み後の総件数(窓を超えても正確)。"""

    total: int
    items: tuple[StoredRecord, ...]


@dataclass(frozen=True)
class JobListQuery:
    """EP-09 の絞り込み。`statuses` が空なら絞らない。複数なら、そのどれか(`active`)。"""

    page: PageRequest
    source_id: str | None = None
    statuses: tuple[str, ...] = ()


@dataclass(frozen=True)
class SourceJobsSummary:
    """ソース 1 件の、最新のジョブと最終完了日時(R-3)。該当がなければ `None`。"""

    latest_crawl: StoredRecord | None
    latest_source_delete: StoredRecord | None
    # `succeeded`・`partially_succeeded` の `crawl` の `finished_at` の最大(エポックミリ秒)。
    last_completed_epoch_millis: int | None


@dataclass(frozen=True)
class ClusterSnapshot:
    """EP-12 の元の値(R-12)。値は応答のまま返し、正規化は `derivation` が行う(C 3.4)。"""

    health: Source
    indices: tuple[Source, ...]
    shards: tuple[Source, ...]
    nodes: tuple[Source, ...]


@dataclass(frozen=True)
class ScoredHit:
    """Search API の検索のヒット 1 件。`sort` の値は読まない(応答に出さない。SC 4.8)。"""

    document_id: str
    source: Source
    # `sort` が `_score` を含まないとき、OpenSearch は `null` を返す。
    score: float | None
    # ハイライトの対象フィールドの断片。`highlight`・そのキーが無い、または文字列の配列として
    # 読めないときは空(`digest` が `[]` になる。SC 5.4)。
    highlight: tuple[str, ...]


@dataclass(frozen=True)
class ScoredPage:
    """Search API の検索の 1 ページ。`total` は絞り込み後の総件数(窓を超えても正確)。"""

    total: int
    hits: tuple[ScoredHit, ...]


# ID(`source_id`・`job_id`)をキーにした、文書ごとの取得結果。文書がなければ `Ok(None)`。
type RecordResults = dict[str, Result[StoredRecord | None]]


class SourcesReader(Protocol):
    def list_all(self) -> Result[tuple[StoredRecord, ...]]:
        """R-1: データソースの全件(`connector_config` を除く)。上限を超えたら `Failed`。"""
        ...

    def get(self, source_id: str, fields: Sequence[str] | None) -> Result[StoredRecord | None]:
        """R-2: 1 件の取得。`fields` が `None` なら全項目、空なら存在確認だけ(`_source` なし)。"""
        ...

    def get_registrations(self, source_ids: Sequence[str]) -> Result[dict[str, str]]:
        """R-2 の複数版: 存在するデータソースの `source_id` → 現在の `registration_id`(`mget`)。

        閲覧権限の判定に使う。存在しないものと、値が読めないものはキーを持たない。1 件でも読み取りに
        失敗したら `Failed`(一部だけを答えない)。
        """
        ...


class DocumentsReader(Protocol):
    """Search API の文書の読み取り(検索インデックスのエイリアス)。クエリの意味は知らない。"""

    def search(self, body: Mapping[str, object], *, highlight_field: str) -> Result[ScoredPage]:
        """SR-1: 渡された本文を実行する。`timed_out`・`_shards`・`hits.total` の検証つき。

        `highlight_field` は、ヒットの断片を読むフィールド(本文のハイライトの対象)。
        """
        ...

    def get(self, document_id: str, fields: Sequence[str]) -> Result[StoredRecord | None]:
        """SR-2: 1 件の取得。`fields` だけを読む。文書がなければ `Ok(None)`。"""
        ...


class JobsReader(Protocol):
    def latest_by_source(self, source_ids: Sequence[str]) -> Result[dict[str, SourceJobsSummary]]:
        """R-3: ソースごとの最新ジョブ。ジョブが 1 件もないソースはキーがない。"""
        ...

    def get_locks(self, source_ids: Sequence[str]) -> RecordResults:
        """R-4: ロック文書。キーは `source_id`。`record_type` が `lock` でなければ `Ok(None)`。"""
        ...

    def get_jobs(self, job_ids: Sequence[str], fields: Sequence[str]) -> RecordResults:
        """R-5: ジョブ記録。`record_type` が `job` でなければ `Ok(None)`。"""
        ...

    def list_jobs(self, query: JobListQuery) -> Result[Page]:
        """R-6: ジョブ一覧(`queued_at`、同順位は `job_id` 昇順)。"""
        ...

    def latest_crawl_id(self, source_id: str) -> Result[str | None]:
        """R-7: そのソースの最新の `crawl` ジョブの ID。"""
        ...

    def list_skipped(self, source_id: str, page: PageRequest) -> Result[Page]:
        """R-10: `skipped` タブ(`last_skipped_at`)。"""
        ...

    def list_oversize(self, source_id: str, page: PageRequest) -> Result[Page]:
        """R-10: `oversize` タブ(`last_detected_at`)。"""
        ...


class DeletionsReader(Protocol):
    def get_result(self, job_id: str) -> Result[StoredRecord | None]:
        """R-8: 削除結果。`record_type` が `deletion_result` でなければ `Ok(None)`。"""
        ...


class SearchIndexReader(Protocol):
    def count_by_source(self, source_ids: Sequence[str]) -> Result[dict[str, int]]:
        """R-9(EP-01): ソースごとの登録文書数。文書のないソースは 0。"""
        ...

    def list_extract_failed(self, source_id: str, page: PageRequest) -> Result[Page]:
        """R-10: `extract_failed` タブ(`last_seen_at`)。"""
        ...

    def list_summary_pending(self, source_id: str, page: PageRequest) -> Result[Page]:
        """R-10: `summary_pending` タブ(`indexed_at`)。"""
        ...

    def existing_ids(self, document_ids: Sequence[str]) -> Result[frozenset[str]]:
        """R-11: 検索インデックスにある `document_id` の集合(100 件まで)。"""
        ...


class CountsReader(Protocol):
    def count_for_source(
        self, source_id: str, targets: Sequence[CountTarget]
    ) -> dict[CountTarget, Result[int]]:
        """R-9(EP-02・11): 件数。サブ要求ごとに成否が分かれる(1 つの失敗が他に影響しない)。"""
        ...


class ClusterReader(Protocol):
    def read(self) -> Result[ClusterSnapshot]:
        """R-12: `cluster.health` と `cat.*` を逐次に読む。最初の失敗で打ち切る。"""
        ...


# --- EP-15 の中継の層(D 4.8 の 4。C 3.8) ---


@dataclass(frozen=True)
class RelayedResponse:
    """OpenSearch の応答。4xx・5xx も失敗にせず、そのまま持つ(B 7.2)。"""

    status: int
    content_type: str | None
    # 上限(1 MiB)を超えた分は切り詰めてある。UTF-8 として読め(不正なバイトは置換)、HEAD は空。
    body: str
    truncated: bool


class RelayUnavailableError(Exception):
    """通信の失敗(接続不可・タイムアウト・応答の読み取り中の切断など)。サービスが 503 にする。

    パス・本文・例外のメッセージ(URL を含みうる)を持たない。
    """


class RelayGuardViolationError(Exception):
    """送る前の不変条件(メソッドは GET・HEAD、パスは `is_relayable_path`)に違反した。

    入口の検証を通った値では起きない呼び出しの不具合なので、サービスは 503 に写さず、想定外の
    例外として 500 にする(C の AAA-U-14)。`reason` は固定の値で、パスの値を含まない。
    """

    def __init__(self, reason: Literal["method", "path"]) -> None:
        super().__init__(reason)
        self.reason = reason


class RequestRelay(Protocol):
    def get(self, path: str, body: str | None) -> RelayedResponse:
        """`GET`。`body` が空でなければ本文を付ける(`Content-Type: application/json`)。"""
        ...

    def head(self, path: str) -> RelayedResponse:
        """`HEAD`。本文は付けず、応答の本文は読まない(`body` は空)。"""
        ...
