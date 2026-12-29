import pytest

from loreley_mcp import errors
from loreley_mcp.errors import Category, ToolFailure, ToolName, from_search_api_error
from loreley_mcp.search_api import FailureKind, FieldError, SearchApiError

UNAVAILABLE_HEAD = (
    "The search service could not complete the request. You may retry once after a few seconds. "
    "If it fails again, do not keep retrying; "
)


def invalid_request(*violations: tuple[str, str]) -> SearchApiError:
    return SearchApiError(
        FailureKind.INVALID_REQUEST,
        status=400,
        field_errors=tuple(FieldError(field=field, reason=reason) for field, reason in violations),
    )


@pytest.mark.parametrize(
    ("tool", "violations", "message"),
    [
        (
            ToolName.SEARCH_DOCUMENTS,
            [("q", "range")],
            "Invalid arguments: query (range). Use at most 100 characters.",
        ),
        (
            ToolName.SEARCH_DOCUMENTS,
            [("offset", "range")],
            "Invalid arguments: offset (range). offset + limit must be 10000 or less.",
        ),
        (ToolName.GET_DOCUMENT, [("offset", "range")], "Invalid arguments: offset (range)."),
        (
            ToolName.SEARCH_DOCUMENTS,
            [("q", "range"), ("source_ids[1]", "format"), ("offset", "range")],
            "Invalid arguments: query (range), source_ids[1] (format), offset (range). "
            "Use at most 100 characters. offset + limit must be 10000 or less.",
        ),
        (ToolName.SEARCH_DOCUMENTS, [], "Invalid arguments."),
    ],
)
def test_invalid_request(tool: ToolName, violations: list[tuple[str, str]], message: str) -> None:
    failure = from_search_api_error(invalid_request(*violations), tool)

    assert failure == ToolFailure(Category.INVALID_REQUEST, message)


@pytest.mark.parametrize(
    ("kind", "tool", "category", "message"),
    [
        (
            FailureKind.NOT_FOUND,
            ToolName.GET_DOCUMENT,
            Category.NOT_FOUND,
            "The document was not found. It may have been deleted. "
            "Search again to get a current document_id.",
        ),
        (
            FailureKind.UNAVAILABLE,
            ToolName.SEARCH_DOCUMENTS,
            Category.UNAVAILABLE,
            UNAVAILABLE_HEAD + "try a different query or tell the user.",
        ),
        (
            FailureKind.UNAVAILABLE,
            ToolName.GET_DOCUMENT,
            Category.UNAVAILABLE,
            UNAVAILABLE_HEAD + "tell the user.",
        ),
        (
            FailureKind.UNAVAILABLE,
            ToolName.LIST_SOURCES,
            Category.UNAVAILABLE,
            UNAVAILABLE_HEAD + "tell the user.",
        ),
        (
            FailureKind.REQUEST_TOO_LONG,
            ToolName.SEARCH_DOCUMENTS,
            Category.TOO_LARGE,
            "Invalid arguments: query or source_ids is too long. "
            "Use at most 100 characters for query and fewer source_ids.",
        ),
        (
            FailureKind.UNEXPECTED,
            ToolName.LIST_SOURCES,
            Category.ERROR,
            "The search service returned an unexpected error. Do not retry; tell the user.",
        ),
        (
            FailureKind.UNAUTHENTICATED,
            ToolName.LIST_SOURCES,
            Category.UNAUTHENTICATED,
            "The credential is missing, expired, or revoked. "
            "Do not retry; tell the user to sign in again or issue a new API token.",
        ),
    ],
)
def test_search_api_failure(
    kind: FailureKind, tool: ToolName, category: Category, message: str
) -> None:
    assert from_search_api_error(SearchApiError(kind), tool) == ToolFailure(category, message)


@pytest.mark.parametrize(
    ("failure", "category", "message"),
    [
        (
            errors.RATE_LIMITED,
            Category.RATE_LIMITED,
            "Too many calls in a short time. Wait a few seconds before calling again.",
        ),
        (
            errors.DOCUMENT_TOO_LARGE,
            Category.TOO_LARGE,
            "The result is too large. Call again with a smaller max_length.",
        ),
        (
            errors.DOCUMENT_METADATA_TOO_LARGE,
            Category.TOO_LARGE,
            "The document's metadata is too large to return. Do not retry; tell the user.",
        ),
        (
            errors.item_too_large(3),
            Category.TOO_LARGE,
            "The item at offset 3 is too large to return. Continue with offset=4.",
        ),
        (
            errors.UNKNOWN_ARGUMENT,
            Category.INVALID_REQUEST,
            "Invalid arguments: unknown argument.",
        ),
    ],
)
def test_failure_raised_by_the_server_itself(
    failure: ToolFailure, category: Category, message: str
) -> None:
    assert failure == ToolFailure(category, message)


@pytest.mark.parametrize("category", list(Category))
def test_only_unavailable_and_error_are_not_business_errors(category: Category) -> None:
    is_business_error = ToolFailure(category, "m").is_business_error

    assert is_business_error == (category not in (Category.UNAVAILABLE, Category.ERROR))
