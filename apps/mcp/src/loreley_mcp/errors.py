"""失敗の分類と、クライアントに返すエラー文(M 5 章)。

エラー文は固定文で、入力値・URL・例外の文字列を入れない。例外の詳細はログにだけ出す。
"""

from dataclasses import dataclass
from enum import StrEnum

from loreley_mcp.search_api import FailureKind, FieldError, SearchApiError


class ToolName(StrEnum):
    SEARCH_DOCUMENTS = "search_documents"
    GET_DOCUMENT = "get_document"
    LIST_SOURCES = "list_sources"


class Category(StrEnum):
    """呼び出しログの結果の分類(MA 7.1)。成功の `ok` は失敗ではないので含めない。"""

    INVALID_REQUEST = "invalid_request"
    NOT_FOUND = "not_found"
    UNAUTHENTICATED = "unauthenticated"
    UNAVAILABLE = "unavailable"
    RATE_LIMITED = "rate_limited"
    TOO_LARGE = "too_large"
    ERROR = "error"


@dataclass(frozen=True)
class ToolFailure:
    category: Category
    message: str

    @property
    def is_business_error(self) -> bool:
        """業務エラーは分類だけを記録し、それ以外はトレースバックも記録する(MA 7.1)。"""
        return self.category not in (Category.UNAVAILABLE, Category.ERROR)


UNKNOWN_ARGUMENT = ToolFailure(Category.INVALID_REQUEST, "Invalid arguments: unknown argument.")
RATE_LIMITED = ToolFailure(
    Category.RATE_LIMITED,
    "Too many calls in a short time. Wait a few seconds before calling again.",
)
UNAUTHENTICATED = ToolFailure(
    Category.UNAUTHENTICATED,
    "The credential is missing, expired, or revoked. "
    "Do not retry; tell the user to sign in again or issue a new API token.",
)
REQUEST_TOO_LONG = ToolFailure(
    Category.TOO_LARGE,
    "Invalid arguments: query or source_ids is too long. "
    "Use at most 100 characters for query and fewer source_ids.",
)
DOCUMENT_TOO_LARGE = ToolFailure(
    Category.TOO_LARGE, "The result is too large. Call again with a smaller max_length."
)
DOCUMENT_METADATA_TOO_LARGE = ToolFailure(
    Category.TOO_LARGE,
    "The document's metadata is too large to return. Do not retry; tell the user.",
)
DOCUMENT_NOT_FOUND = ToolFailure(
    Category.NOT_FOUND,
    "The document was not found. It may have been deleted. "
    "Search again to get a current document_id.",
)
UNEXPECTED = ToolFailure(
    Category.ERROR,
    "The search service returned an unexpected error. Do not retry; tell the user.",
)


def item_too_large(offset: int) -> ToolFailure:
    """一覧の 1 件だけで応答の上限を超えるとき。"""
    return ToolFailure(
        Category.TOO_LARGE,
        f"The item at offset {offset} is too large to return. Continue with offset={offset + 1}.",
    )


def unavailable(tool: ToolName) -> ToolFailure:
    """Search API の 503・接続の失敗・時間切れ。"""
    # 入力が原因の失敗も 503 で返りうるので、再試行は 1 回に限る案内にする(M 5 章。#131)。
    next_step = (
        "try a different query or tell the user."
        if tool is ToolName.SEARCH_DOCUMENTS
        else "tell the user."
    )
    return ToolFailure(
        Category.UNAVAILABLE,
        "The search service could not complete the request. You may retry once after a few "
        f"seconds. If it fails again, do not keep retrying; {next_step}",
    )


def from_search_api_error(error: SearchApiError, tool: ToolName) -> ToolFailure:
    match error.kind:
        case FailureKind.INVALID_REQUEST:
            return _invalid_arguments(error.field_errors, tool)
        case FailureKind.NOT_FOUND:
            return DOCUMENT_NOT_FOUND
        case FailureKind.UNAUTHENTICATED:
            return UNAUTHENTICATED
        case FailureKind.UNAVAILABLE:
            return unavailable(tool)
        case FailureKind.REQUEST_TOO_LONG:
            return REQUEST_TOO_LONG
        case FailureKind.UNEXPECTED:
            return UNEXPECTED


def _invalid_arguments(field_errors: tuple[FieldError, ...], tool: ToolName) -> ToolFailure:
    if not field_errors:
        return ToolFailure(Category.INVALID_REQUEST, "Invalid arguments.")

    violations = [
        ("query" if error.field == "q" else error.field, error.reason) for error in field_errors
    ]
    listed = ", ".join(f"{argument} ({reason})" for argument, reason in violations)
    hints = [f"Invalid arguments: {listed}."]
    if ("query", "range") in violations:
        hints.append("Use at most 100 characters.")
    if tool is ToolName.SEARCH_DOCUMENTS and ("offset", "range") in violations:
        hints.append("offset + limit must be 10000 or less.")
    return ToolFailure(Category.INVALID_REQUEST, " ".join(hints))
