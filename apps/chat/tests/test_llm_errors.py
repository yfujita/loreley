"""LLM のエラーの分類(CAA 5.3)と、ログ用の説明(CAA 7.3)。"""

import pytest

from loreley_chat.llm_errors import QUOTA_ERROR_LABELS, LlmFailureKind, classify, describe

QUOTA_VALUES = (
    "insufficient_quota",
    "credit_balance_exhausted",
    "api_key_spend_limit_exceeded",
    "organization_spend_limit_exceeded",
    "organization_usage_limit_exceeded",
    "project_spend_limit_exceeded",
)


def test_the_quota_labels_are_the_six_values_of_the_design() -> None:
    assert frozenset(QUOTA_VALUES) == QUOTA_ERROR_LABELS


@pytest.mark.parametrize("status", [429, 400, 500, None])
def test_the_code_takes_precedence_over_the_status(status: int | None) -> None:
    assert (
        classify(status=status, code="context_length_exceeded", error_type=None)
        is LlmFailureKind.CONTEXT_TOO_LONG
    )
    assert classify(status=status, code="invalid_prompt", error_type=None) is (
        LlmFailureKind.REJECTED
    )
    for label in QUOTA_VALUES:
        for code, error_type in ((label, None), (None, label)):
            kind = classify(status=status, code=code, error_type=error_type)
            assert kind is LlmFailureKind.REJECTED


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (429, LlmFailureKind.UNAVAILABLE),
        (500, LlmFailureKind.UNAVAILABLE),
        (503, LlmFailureKind.UNAVAILABLE),
        (None, LlmFailureKind.UNAVAILABLE),
        (302, LlmFailureKind.REJECTED),
        (400, LlmFailureKind.REJECTED),
        (401, LlmFailureKind.REJECTED),
        (404, LlmFailureKind.REJECTED),
    ],
)
def test_the_classification_by_status(status: int | None, expected: LlmFailureKind) -> None:
    assert classify(status=status, code="something", error_type=["not a string"]) is expected


@pytest.mark.parametrize("status", [401, 403])
def test_the_message_of_an_authentication_error_is_not_described(status: int) -> None:
    error = {"type": "auth", "code": "invalid_api_key", "message": "secret part"}

    detail = describe(status=status, error=error, api_key="sk-test")

    assert "secret part" not in detail
    assert "invalid_api_key" in detail


def test_the_key_is_redacted_before_the_message_is_cut() -> None:
    api_key = "sk-" + "s" * 40
    message = "m" * 480 + api_key + "tail"

    detail = describe(status=400, error={"message": message}, api_key=api_key)

    assert "sk-" not in detail
    assert "sss" not in detail
    assert "***" in detail
