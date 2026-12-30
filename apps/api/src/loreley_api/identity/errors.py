"""`identity` の業務の失敗。HTTP のステータス・`code` への変換は、呼び出し側(ルーター)が行う。

保存先の失敗は `StoreUnavailableError`(`auth_store`)のまま送出する。
"""

from loreley_api.infrastructure.auth_store import StoreUnavailableError


class IdentityError(Exception):
    pass


class InvalidCredentialsError(IdentityError):
    """ログインの失敗。利用者がない・無効・パスワード違いを区別しない。"""


class TooManyAttemptsError(IdentityError):
    def __init__(self, *, retry_after_seconds: int) -> None:
        super().__init__("too many attempts")
        self.retry_after_seconds = retry_after_seconds


class CurrentPasswordIncorrectError(IdentityError):
    pass


class CredentialRevokedError(IdentityError):
    """検証した後に、資格情報が無効になった(応答は 401 `unauthenticated`)。"""


class SessionIssueFailedError(StoreUnavailableError):
    """パスワードの更新に成功した後で、新しいセッションを作れなかった(Cookie を消して 503)。"""


class TokenLimitReachedError(IdentityError):
    pass


class TokenNotFoundError(IdentityError):
    """トークンがない、または他人のもの。"""


class UserNotFoundError(IdentityError):
    pass


class UsernameTakenError(IdentityError):
    pass


class VersionConflictError(IdentityError):
    pass


class CannotModifySelfError(IdentityError):
    pass


class CannotModifyGuestError(IdentityError):
    """組み込みの guest にはできない操作。"""


class GuestRoleNotAllowedError(IdentityError):
    """組み込みの guest のロールは変えられない。"""
