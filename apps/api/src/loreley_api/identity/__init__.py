"""認証・認可の業務(HTTP に依存しない)。`auth`・`admin`・`main` が使う。

`auth` は `infrastructure` を import できないので、必要な保存先の型はここから再公開する。
どの操作も同期の呼び出しで、保存先の失敗は `StoreUnavailableError`。
"""

from loreley_api.identity.api_tokens import (
    MAX_API_TOKEN_LIFETIME_DAYS,
    MAX_API_TOKENS_PER_USER,
    ApiTokenInfo,
    ApiTokenService,
    IssuedApiToken,
)
from loreley_api.identity.authentication import Authentication, Authenticator
from loreley_api.identity.delegated_credentials import (
    DelegatedCredential,
    DelegatedCredentials,
    Delegation,
)
from loreley_api.identity.errors import (
    CannotModifyGuestError,
    CannotModifySelfError,
    CredentialRevokedError,
    CurrentPasswordIncorrectError,
    GuestRoleNotAllowedError,
    IdentityError,
    InvalidCredentialsError,
    SessionIssueFailedError,
    TokenLimitReachedError,
    TokenNotFoundError,
    TooManyAttemptsError,
    UsernameTakenError,
    UserNotFoundError,
    VersionConflictError,
)
from loreley_api.identity.guest import GuestAccess
from loreley_api.identity.maintenance import IdentityMaintenance, SetupState
from loreley_api.identity.passwords import Argon2PasswordHasher, PasswordHasher
from loreley_api.identity.services import IdentityServices, build_identity_services
from loreley_api.identity.sessions import SESSION_LIFETIME, IssuedSession, SessionService
from loreley_api.identity.users import UserAccount, UserAdminService
from loreley_api.infrastructure.auth_store import (
    CredentialKind,
    DocumentVersion,
    StoreUnavailableError,
)

__all__ = [
    "MAX_API_TOKENS_PER_USER",
    "MAX_API_TOKEN_LIFETIME_DAYS",
    "SESSION_LIFETIME",
    "ApiTokenInfo",
    "ApiTokenService",
    "Argon2PasswordHasher",
    "Authentication",
    "Authenticator",
    "CannotModifyGuestError",
    "CannotModifySelfError",
    "CredentialKind",
    "CredentialRevokedError",
    "CurrentPasswordIncorrectError",
    "DelegatedCredential",
    "DelegatedCredentials",
    "Delegation",
    "DocumentVersion",
    "GuestAccess",
    "GuestRoleNotAllowedError",
    "IdentityError",
    "IdentityMaintenance",
    "IdentityServices",
    "InvalidCredentialsError",
    "IssuedApiToken",
    "IssuedSession",
    "PasswordHasher",
    "SessionIssueFailedError",
    "SessionService",
    "SetupState",
    "StoreUnavailableError",
    "TokenLimitReachedError",
    "TokenNotFoundError",
    "TooManyAttemptsError",
    "UserAccount",
    "UserAdminService",
    "UserNotFoundError",
    "UsernameTakenError",
    "VersionConflictError",
    "build_identity_services",
]
