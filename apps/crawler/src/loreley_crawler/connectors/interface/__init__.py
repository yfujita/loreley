"""Connector の型・エラー・`ConnectorType`。他に依存しない(R5)。"""

from loreley_crawler.connectors.interface.connector import (
    Connector,
    ConnectorType,
    EnumerationStream,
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
    Completed,
    DocumentMetadata,
    DocumentRef,
    EnumerationSkip,
    EnumerationSkipReason,
    FetchedDocument,
)

__all__ = [
    "RESOURCE_EXHAUSTED_ERRNOS",
    "Completed",
    "Connector",
    "ConnectorError",
    "ConnectorInterrupted",
    "ConnectorType",
    "DocumentMetadata",
    "DocumentRef",
    "EnumerationSkip",
    "EnumerationSkipReason",
    "EnumerationStream",
    "ErrorCategory",
    "ErrorScope",
    "FetchedDocument",
    "RetryHint",
    "converting_unexpected_errors",
    "errno_name",
    "to_connector_error",
]
