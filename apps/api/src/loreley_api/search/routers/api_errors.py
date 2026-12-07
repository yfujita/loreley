"""`SearchApiError` と、ドメインの例外から応答への写像(SD' 4.3。S 2.5)。

`message` は code ごとの固定の英語文(診断用)で、入力値・ID・例外のメッセージを含めない(A 5.2)。
想定外の例外(バグ)は捕捉しない: 外側の middleware が 500 `internal_error` にする。
"""

from collections import defaultdict
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from enum import StrEnum
from http import HTTPStatus
from typing import Any

from loreley_api.common.http.errors import INVALID_REQUEST_MESSAGE, ApiError
from loreley_api.search.base.errors import (
    DocumentNotFoundError,
    InvalidCriteriaError,
    SearchUnavailableError,
)
from loreley_api.search.base.violations import FieldViolation
from loreley_api.search.schemas.errors import ErrorResponse


class ErrorCode(StrEnum):
    """エラー応答の `code`。Search 固有は `document_not_found` だけ(S 2.5)。"""

    INVALID_REQUEST = "invalid_request"
    UNAVAILABLE = "unavailable"
    DOCUMENT_NOT_FOUND = "document_not_found"


# code → HTTP ステータス(1 対 1)。
STATUS_OF_CODE: dict[ErrorCode, int] = {
    ErrorCode.INVALID_REQUEST: 400,
    ErrorCode.DOCUMENT_NOT_FOUND: 404,
    ErrorCode.UNAVAILABLE: 503,
}

_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.INVALID_REQUEST: INVALID_REQUEST_MESSAGE,
    ErrorCode.UNAVAILABLE: "the data store is unavailable",
    ErrorCode.DOCUMENT_NOT_FOUND: "the document is not found",
}


class SearchApiError(ApiError):
    """Search API が統一エラー形式の応答にしたい失敗。`common.http` のハンドラが応答に変換する。"""

    def __init__(
        self,
        code: ErrorCode,
        *,
        retryable: bool = False,
        details: dict[str, object] | None = None,
    ) -> None:
        super().__init__(
            STATUS_OF_CODE[code], code.value, _MESSAGES[code], retryable=retryable, details=details
        )


def invalid_request(violations: Sequence[FieldViolation]) -> SearchApiError:
    """400 `invalid_request`。`details.errors` は項目名と理由だけで、値は載せない(A 5.2)。"""
    errors = [
        {"field": violation.field, "reason": violation.reason.value} for violation in violations
    ]
    return SearchApiError(ErrorCode.INVALID_REQUEST, details={"errors": errors})


def document_not_found() -> SearchApiError:
    """404: 指定した文書がない(存在しない・削除済みを区別しない。S 2.5)。"""
    return SearchApiError(ErrorCode.DOCUMENT_NOT_FOUND)


def unavailable() -> SearchApiError:
    """503: OpenSearch の読み取りの失敗、または応答の形の異常。再試行してよい(S 6.2)。"""
    return SearchApiError(ErrorCode.UNAVAILABLE, retryable=True)


@contextmanager
def domain_errors_as_api_errors() -> Iterator[None]:
    """`criteria`・サービスが送出するドメインの例外を、`SearchApiError` にする。

    `from None` で、元の例外との連鎖を表示しない: 例外のメッセージ・引数は応答にもログにも出さない
    方針で、元の例外が `ApiError` と並んで出力されないようにする。
    """
    try:
        yield
    except InvalidCriteriaError as error:
        raise invalid_request(error.violations) from None
    except DocumentNotFoundError:
        raise document_not_found() from None
    except SearchUnavailableError:
        raise unavailable() from None


def error_responses(*codes: ErrorCode) -> dict[int | str, dict[str, Any]]:
    """`responses=` に渡す、エラー応答の宣言。ステータスごとに、返しうる code を説明に書く。

    400 `invalid_request` は、どの EP も返しうる(未知のクエリ・形式違反。A 5.1・5.3)ので、
    `codes` になくても必ず宣言する。FastAPI が既定で足す 422 は、基盤が 400 に変えるので
    宣言しない(`app.py` が取り除く)。
    """
    codes_by_status: dict[int, list[ErrorCode]] = defaultdict(list)
    for code in (ErrorCode.INVALID_REQUEST, *codes):
        status = STATUS_OF_CODE[code]
        if code not in codes_by_status[status]:
            codes_by_status[status].append(code)
    return {
        status: {
            "model": ErrorResponse,
            "description": f"{HTTPStatus(status).phrase}. error.code: "
            + ", ".join(code.value for code in codes_in_status),
        }
        for status, codes_in_status in sorted(codes_by_status.items())
    }
