"""LLM のエラーの分類(CAA 5.3)。通信なしで全行を試せるように、値だけを受け取る。"""

from enum import StrEnum

MAX_LOGGED_MESSAGE_CHARS = 500

# 同じ要求を送り直しても直らない、利用枠・残高の不足。429 で返っても一時的な混雑と扱わない。
QUOTA_ERROR_LABELS = frozenset(
    {
        "insufficient_quota",
        "credit_balance_exhausted",
        "api_key_spend_limit_exceeded",
        "organization_spend_limit_exceeded",
        "organization_usage_limit_exceeded",
        "project_spend_limit_exceeded",
    }
)


class LlmFailureKind(StrEnum):
    """値は、配信の `error` の code と同じ。"""

    CONTEXT_TOO_LONG = "context_too_long"
    REJECTED = "llm_rejected"
    UNAVAILABLE = "llm_unavailable"
    INVALID_RESPONSE = "llm_invalid_response"
    ANSWER_TRUNCATED = "answer_truncated"


class LlmError(Exception):
    """`detail` はログ用(API キーを含めない)。"""

    def __init__(self, kind: LlmFailureKind, detail: str) -> None:
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail


def classify(*, status: int | None, code: object, error_type: object) -> LlmFailureKind:
    """`status` は HTTP のエラー応答だけが持つ。配信の途中のエラーは `None`。"""
    if code == "context_length_exceeded":
        return LlmFailureKind.CONTEXT_TOO_LONG
    if code == "invalid_prompt":
        return LlmFailureKind.REJECTED
    if any(isinstance(label, str) and label in QUOTA_ERROR_LABELS for label in (code, error_type)):
        return LlmFailureKind.REJECTED
    if status is not None and 300 <= status < 500 and status != 429:
        return LlmFailureKind.REJECTED
    return LlmFailureKind.UNAVAILABLE


def describe(*, status: int | None, error: object, api_key: str) -> str:
    """エラーの `type`・`code`・`message` を、ログ用の 1 行にする(CAA 7.3)。"""
    fields = error if isinstance(error, dict) else {}
    parts = [
        f"status={status}",
        f"type={_clip(fields.get('type'), api_key)!r}",
        f"code={_clip(fields.get('code'), api_key)!r}",
    ]
    # 401・403 の message には、接続先がキーの一部を書くことがある。
    if status not in (401, 403):
        parts.append(f"message={_clip(fields.get('message'), api_key)!r}")
    return " ".join(parts)


def _clip(value: object, api_key: str) -> str | None:
    if value is None:
        return None
    text = str(value)
    # 先にキーを伏せる。逆の順では、途中で切れたキーが置き換えをすり抜ける。
    if api_key:
        text = text.replace(api_key, "***")
    return text[:MAX_LOGGED_MESSAGE_CHARS]
