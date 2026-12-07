"""ドメインの例外 → 応答の写像(`api_errors.py`。SD' 4.3。S 2.5)。"""

import pytest

from loreley_api.search.base.errors import (
    DocumentNotFoundError,
    InvalidCriteriaError,
    SearchUnavailableError,
)
from loreley_api.search.base.violations import FieldViolation, Reason
from loreley_api.search.routers.api_errors import (
    STATUS_OF_CODE,
    ErrorCode,
    SearchApiError,
    domain_errors_as_api_errors,
    error_responses,
    invalid_request,
)
from loreley_api.search.schemas.errors import ErrorResponse


def raised_by(error: Exception) -> SearchApiError:
    with pytest.raises(SearchApiError) as raised, domain_errors_as_api_errors():
        raise error
    return raised.value


def test_the_invalid_criteria_is_a_400_with_the_violations_in_their_order() -> None:
    violations = [
        FieldViolation("sort", Reason.UNKNOWN_FIELD),
        FieldViolation("source_ids[1]", Reason.FORMAT),
        FieldViolation("limit", Reason.RANGE),
    ]

    error = raised_by(InvalidCriteriaError(violations))

    assert (error.status_code, error.code, error.retryable) == (400, "invalid_request", False)
    assert error.message == "the request is invalid"
    assert error.details == {
        "errors": [
            {"field": "sort", "reason": "unknown_field"},
            {"field": "source_ids[1]", "reason": "format"},
            {"field": "limit", "reason": "range"},
        ]
    }


def test_the_document_not_found_is_a_non_retryable_404_without_details() -> None:
    error = raised_by(DocumentNotFoundError())

    assert (error.status_code, error.code, error.retryable) == (404, "document_not_found", False)
    assert error.message == "the document is not found"
    assert error.details is None


def test_the_unavailable_error_is_a_retryable_503_without_details() -> None:
    error = raised_by(SearchUnavailableError())

    assert (error.status_code, error.code, error.retryable) == (503, "unavailable", True)
    assert error.message == "the data store is unavailable"
    assert error.details is None


@pytest.mark.parametrize("unexpected", [RuntimeError("bug"), ValueError("x"), KeyError("k")])
def test_an_unexpected_exception_is_not_caught(unexpected: Exception) -> None:
    """バグは 500 `internal_error` にする(外側の middleware)。503 や 400 に変えない。"""
    with pytest.raises(type(unexpected)) as raised, domain_errors_as_api_errors():
        raise unexpected

    assert raised.value is unexpected


def test_the_original_exception_is_not_chained_to_the_api_error() -> None:
    error = raised_by(SearchUnavailableError())

    assert error.__cause__ is None
    assert error.__suppress_context__ is True


def test_no_exception_message_of_the_domain_reaches_the_api_error() -> None:
    """`message` は code ごとの固定文で、例外の文字列を使わない。"""
    messages = {
        raised_by(InvalidCriteriaError([])).message,
        raised_by(DocumentNotFoundError()).message,
        raised_by(SearchUnavailableError()).message,
    }

    assert messages == {
        "the request is invalid",
        "the document is not found",
        "the data store is unavailable",
    }


def test_the_codes_of_the_search_api_are_the_three_of_the_spec() -> None:
    assert {code.value for code in ErrorCode} == {
        "invalid_request",
        "unavailable",
        "document_not_found",
    }
    assert STATUS_OF_CODE == {
        ErrorCode.INVALID_REQUEST: 400,
        ErrorCode.DOCUMENT_NOT_FOUND: 404,
        ErrorCode.UNAVAILABLE: 503,
    }


def test_an_invalid_request_without_violations_has_empty_errors() -> None:
    assert invalid_request([]).details == {"errors": []}


def test_the_declaration_always_has_the_400_and_lists_the_codes_per_status() -> None:
    declared = error_responses(ErrorCode.DOCUMENT_NOT_FOUND, ErrorCode.UNAVAILABLE)

    assert list(declared) == [400, 404, 503]
    assert declared[400]["description"] == "Bad Request. error.code: invalid_request"
    assert declared[404]["description"] == "Not Found. error.code: document_not_found"
    assert declared[503]["description"] == "Service Unavailable. error.code: unavailable"
    assert all(response["model"] is ErrorResponse for response in declared.values())


def test_a_code_given_twice_is_declared_once() -> None:
    declared = error_responses(
        ErrorCode.INVALID_REQUEST, ErrorCode.UNAVAILABLE, ErrorCode.UNAVAILABLE
    )

    assert declared[400]["description"] == "Bad Request. error.code: invalid_request"
    assert declared[503]["description"] == "Service Unavailable. error.code: unavailable"
