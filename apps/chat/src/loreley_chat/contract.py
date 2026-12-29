"""Chat API の契約: 要求・イベント・エラーの型と、固定の英語文(CA 2〜4 章)。"""

import re
from enum import StrEnum
from typing import Annotated, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# 出典の印。サーバーと画面で同じ定義を使う(CA 3.3)。
CITATION_MARKER = re.compile(r"\[出典([1-9][0-9]*)\]")

NonEmptyText = Annotated[str, StringConstraints(min_length=1)]

# データソースの ID の形と件数の上限は、Search API の `source_ids` と同じにする(CA 2 章)。
SourceId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$")]
MAX_SOURCE_IDS = 50


class _RequestModel(BaseModel):
    # 未知の項目は 400。型の読み替え(数値を文字列にするなど)はしない。
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class HistoryCitation(_RequestModel):
    document_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    title: str


class HistoryTurn(_RequestModel):
    question: NonEmptyText
    answer: str
    citations: list[HistoryCitation]


class AnswerRequest(_RequestModel):
    # 長さは前後の空白を除いて数えるが、値は加工せずに使う。
    question: Annotated[str, StringConstraints(pattern=r"\S")]
    history: list[HistoryTurn]
    llm_host: NonEmptyText
    llm_model: NonEmptyText
    # 絞り込みなしを表すのは項目の省略だけ。型に `None` を含めないことで `null` を拒否し、
    # 選択が壊れた要求を黙って全データソースに広げない。
    source_ids: Annotated[list[SourceId], Field(min_length=1, max_length=MAX_SOURCE_IDS)] = None


class StatusResponse(BaseModel):
    enabled: bool
    llm_host: str | None
    llm_model: str | None


class Phase(StrEnum):
    THINKING = "thinking"
    SEARCHING = "searching"
    READING = "reading"


class Outcome(StrEnum):
    ANSWERED = "answered"
    NO_CITATION = "no_citation"
    NOT_FOUND = "not_found"


class Citation(BaseModel):
    number: int
    document_id: str
    source_id: str
    title: str
    url: str | None
    path: str | None


class StatusEvent(BaseModel):
    event_name: ClassVar[Literal["status"]] = "status"
    phase: Phase


class DeltaEvent(BaseModel):
    event_name: ClassVar[Literal["delta"]] = "delta"
    text: str


class DoneEvent(BaseModel):
    event_name: ClassVar[Literal["done"]] = "done"
    outcome: Outcome
    incomplete: bool
    queries: list[str]
    citations: list[Citation]


class ErrorBody(BaseModel):
    code: str
    message: str
    retryable: bool


class ErrorEvent(BaseModel):
    event_name: ClassVar[Literal["error"]] = "error"
    error: ErrorBody


ChatEvent = StatusEvent | DeltaEvent | DoneEvent | ErrorEvent


class ErrorCode(StrEnum):
    """配信中の失敗(CA 3.4)。"""

    SEARCH_FAILED = "search_failed"
    LLM_UNAVAILABLE = "llm_unavailable"
    LLM_REJECTED = "llm_rejected"
    LLM_INVALID_RESPONSE = "llm_invalid_response"
    LLM_CALL_LIMIT = "llm_call_limit"
    CONTEXT_TOO_LONG = "context_too_long"
    ANSWER_TRUNCATED = "answer_truncated"
    INTERNAL_ERROR = "internal_error"


_STREAM_ERRORS: dict[ErrorCode, tuple[str, bool]] = {
    ErrorCode.SEARCH_FAILED: ("the document search failed", True),
    ErrorCode.LLM_UNAVAILABLE: ("the language model is unavailable", True),
    ErrorCode.LLM_REJECTED: ("the language model rejected the request", False),
    ErrorCode.LLM_INVALID_RESPONSE: ("the language model returned an unusable response", True),
    ErrorCode.LLM_CALL_LIMIT: ("the language model call limit was reached", True),
    ErrorCode.CONTEXT_TOO_LONG: ("the conversation is too long for the language model", False),
    ErrorCode.ANSWER_TRUNCATED: ("the answer was cut off at the output limit", True),
    ErrorCode.INTERNAL_ERROR: ("an internal error occurred", False),
}


def error_event(code: ErrorCode) -> ErrorEvent:
    message, retryable = _STREAM_ERRORS[code]
    return ErrorEvent(error=ErrorBody(code=code, message=message, retryable=retryable))


class RequestRefusal(StrEnum):
    """配信を始める前の失敗(CA 3.1 と、共通の code)。"""

    INVALID_REQUEST = "invalid_request"
    UNAUTHENTICATED = "unauthenticated"
    PASSWORD_CHANGE_REQUIRED = "password_change_required"
    UNAVAILABLE = "unavailable"
    ORIGIN_NOT_ALLOWED = "origin_not_allowed"
    HOST_NOT_ALLOWED = "host_not_allowed"
    LLM_DESTINATION_CHANGED = "llm_destination_changed"
    CHAT_DISABLED = "chat_disabled"
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    HTTP_ERROR = "http_error"
    INTERNAL_ERROR = "internal_error"


# code → (HTTP ステータス, message)。
_REFUSALS: dict[RequestRefusal, tuple[int, str]] = {
    RequestRefusal.INVALID_REQUEST: (400, "the request is invalid"),
    RequestRefusal.UNAUTHENTICATED: (401, "authentication is required"),
    RequestRefusal.PASSWORD_CHANGE_REQUIRED: (403, "the password must be changed"),
    RequestRefusal.UNAVAILABLE: (503, "the service is temporarily unavailable"),
    RequestRefusal.ORIGIN_NOT_ALLOWED: (403, "the origin is not allowed"),
    RequestRefusal.HOST_NOT_ALLOWED: (421, "the host is not allowed"),
    RequestRefusal.LLM_DESTINATION_CHANGED: (409, "the language model destination has changed"),
    RequestRefusal.CHAT_DISABLED: (503, "chat is disabled"),
    RequestRefusal.NOT_FOUND: (404, "not found"),
    RequestRefusal.METHOD_NOT_ALLOWED: (405, "method not allowed"),
    RequestRefusal.HTTP_ERROR: (400, "the request failed"),
    RequestRefusal.INTERNAL_ERROR: (500, "an internal error occurred"),
}
# ほかは、同じ要求を送り直しても通らない。
_RETRYABLE_REFUSALS = frozenset({RequestRefusal.UNAVAILABLE})


class RequestRefusedError(Exception):
    def __init__(self, code: RequestRefusal) -> None:
        super().__init__(code)
        self.code = code


def refusal_response_parts(code: RequestRefusal) -> tuple[int, dict[str, object]]:
    """HTTP ステータスと、本文(A 5.2 の形)。"""
    status, message = _REFUSALS[code]
    body = ErrorBody(code=code, message=message, retryable=code in _RETRYABLE_REFUSALS)
    return status, {"error": body.model_dump()}
