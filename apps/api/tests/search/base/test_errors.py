"""ドメインの例外(HTTP に依存しない。メッセージは固定で、値を含まない)。"""

import pytest

from loreley_api.search.base.errors import (
    DocumentNotFoundError,
    InvalidCriteriaError,
    SearchUnavailableError,
)
from loreley_api.search.base.violations import FieldViolation, Reason


def test_the_invalid_criteria_error_keeps_the_violations_in_order() -> None:
    violations = [FieldViolation("q", Reason.RANGE), FieldViolation("limit", Reason.TYPE)]

    error = InvalidCriteriaError(violations)

    assert error.violations == tuple(violations)
    assert str(error) == "the request is invalid"


def test_the_messages_are_fixed_sentences() -> None:
    assert str(DocumentNotFoundError()) == "the document is not found"
    assert str(SearchUnavailableError()) == "the data store is unavailable"


@pytest.mark.parametrize(
    "error", [DocumentNotFoundError(), SearchUnavailableError(), InvalidCriteriaError([])]
)
def test_the_domain_errors_are_not_http_errors(error: Exception) -> None:
    """HTTP の枠組みに依存しない(`ApiError` の派生ではない。写像は `routers` が行う)。"""
    assert type(error).__mro__[1] is Exception
