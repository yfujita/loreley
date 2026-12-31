"""クロール状態の永続化の抽象と型(module 3章。crawl-state の 3章)。

依存は `common` だけ。実装は `infrastructure/opensearch` に置き、`main.py` が選ぶ。
"""

from loreley_crawler.crawl_state.models import (
    STATE_FORMAT_VERSION,
    AddedDocuments,
    Compatibility,
    DocumentOutcome,
    DocumentStatus,
    InvalidDocument,
    KnownTarget,
    MalformedRun,
    NewDocument,
    NewTarget,
    PendingDocument,
    PendingTarget,
    RegisteredChange,
    RunRef,
    RunState,
    RunStatus,
    RunTotals,
    StoredRun,
    TakeOrder,
    TargetSettlement,
    TargetStatus,
    merge_settlements,
)
from loreley_crawler.crawl_state.store import (
    CrawlStateStore,
    DocumentRecordMissingError,
    require_positive_limit,
)

__all__ = [
    "STATE_FORMAT_VERSION",
    "AddedDocuments",
    "Compatibility",
    "CrawlStateStore",
    "DocumentOutcome",
    "DocumentRecordMissingError",
    "DocumentStatus",
    "InvalidDocument",
    "KnownTarget",
    "MalformedRun",
    "NewDocument",
    "NewTarget",
    "PendingDocument",
    "PendingTarget",
    "RegisteredChange",
    "RunRef",
    "RunState",
    "RunStatus",
    "RunTotals",
    "StoredRun",
    "TakeOrder",
    "TargetSettlement",
    "TargetStatus",
    "merge_settlements",
    "require_positive_limit",
]
