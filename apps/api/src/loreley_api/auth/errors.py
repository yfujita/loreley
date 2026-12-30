"""guard と Auth API が返すエラー(認証・認可設計書 5.4・6.3・6.4)。

`message` は固定の英語文で、入力値・ユーザー名・例外のメッセージを含めない。
"""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Literal

from loreley_api.common.http.errors import INVALID_REQUEST_MESSAGE, ApiError
from loreley_api.identity import (
    CredentialRevokedError,
    CurrentPasswordIncorrectError,
    InvalidCredentialsError,
    StoreUnavailableError,
    TokenLimitReachedError,
    TokenNotFoundError,
    TooManyAttemptsError,
)


@dataclass(frozen=True)
class FieldViolation:
    """入力の違反 1 件。値は持たない。"""

    field: str
    reason: Literal["required", "type", "unknown_field", "range", "format", "unsupported"]


def invalid_request(violations: Sequence[FieldViolation] = ()) -> ApiError:
    """400 `invalid_request`。項目の違反がなければ(JSON として読めないなど)`details` を付けない。"""
    details = None
    if violations:
        errors = [
            {"field": violation.field, "reason": violation.reason} for violation in violations
        ]
        details = {"errors": errors}
    return ApiError(400, "invalid_request", INVALID_REQUEST_MESSAGE, details=details)


def origin_not_allowed() -> ApiError:
    return ApiError(403, "origin_not_allowed", "the request origin is not allowed")


def setup_incomplete() -> ApiError:
    return ApiError(503, "setup_incomplete", "the initial setup is not complete")


def unavailable() -> ApiError:
    return ApiError(503, "unavailable", "the data store is unavailable", retryable=True)


def unauthenticated(*, guest_available: bool | None = None) -> ApiError:
    """`guest_available` は `GET /me` だけが付ける。"""
    details = None if guest_available is None else {"guest_available": guest_available}
    return ApiError(401, "unauthenticated", "authentication is required", details=details)


def password_change_required() -> ApiError:
    return ApiError(403, "password_change_required", "the password must be changed")


def forbidden() -> ApiError:
    return ApiError(403, "forbidden", "the operation is not permitted")


def invalid_credentials() -> ApiError:
    return ApiError(401, "invalid_credentials", "the username or password is incorrect")


def too_many_attempts(retry_after_seconds: int) -> ApiError:
    return ApiError(
        429,
        "too_many_attempts",
        "too many attempts",
        retryable=True,
        headers={"Retry-After": str(retry_after_seconds)},
    )


def current_password_incorrect() -> ApiError:
    """401 にしない(画面の「未認証ならログイン画面へ」と混ざるため)。"""
    return ApiError(400, "current_password_incorrect", "the current password is incorrect")


def token_limit_reached() -> ApiError:
    return ApiError(409, "token_limit_reached", "the number of API tokens has reached the limit")


def token_not_found() -> ApiError:
    return ApiError(404, "token_not_found", "the API token is not found")


@contextmanager
def identity_errors_as_api_errors() -> Iterator[None]:
    """`identity` の失敗を応答にする。`from None` で、元の例外を連鎖させない。"""
    try:
        yield
    except InvalidCredentialsError:
        raise invalid_credentials() from None
    except TooManyAttemptsError as error:
        raise too_many_attempts(error.retry_after_seconds) from None
    except CurrentPasswordIncorrectError:
        raise current_password_incorrect() from None
    except CredentialRevokedError:
        raise unauthenticated() from None
    except TokenLimitReachedError:
        raise token_limit_reached() from None
    except TokenNotFoundError:
        raise token_not_found() from None
    except StoreUnavailableError:
        raise unavailable() from None
