"""Connector の型・エラー・`ConnectorType`。他に依存しない(R5)。"""

from loreley_crawler.connectors.interface.connector import (
    Connector,
    ConnectorType,
    EnumerationSession,
    FindVisited,
)
from loreley_crawler.connectors.interface.errors import (
    RESOURCE_EXHAUSTED_ERRNOS,
    ConnectorError,
    ConnectorInterrupted,
    ErrorCategory,
    ErrorScope,
    RetryHint,
    converting_unexpected_errors,
    errno_name,
    to_connector_error,
)
from loreley_crawler.connectors.interface.models import (
    DocumentMetadata,
    DocumentRef,
    EnumerationSkip,
    EnumerationSkipReason,
    ExplorationOrder,
    FetchedDocument,
    FoundTarget,
    TargetExplored,
    VisitedTarget,
)

__all__ = [
    "RESOURCE_EXHAUSTED_ERRNOS",
    "Connector",
    "ConnectorError",
    "ConnectorInterrupted",
    "ConnectorType",
    "DocumentMetadata",
    "DocumentRef",
    "EnumerationSession",
    "EnumerationSkip",
    "EnumerationSkipReason",
    "ErrorCategory",
    "ErrorScope",
    "ExplorationOrder",
    "FetchedDocument",
    "FindVisited",
    "FoundTarget",
    "RetryHint",
    "TargetExplored",
    "VisitedTarget",
    "converting_unexpected_errors",
    "errno_name",
    "to_connector_error",
]
