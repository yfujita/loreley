"""利用者ごとの API トークン(MCP クライアント用)。どの操作も `auth` の枠で呼べる。

一覧と上限の対象は、有効なもの(期限内で、`auth_version` が現在の値と一致)だけ。
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import Username
from loreley_api.identity.authentication import Authentication
from loreley_api.identity.errors import TokenLimitReachedError, TokenNotFoundError
from loreley_api.identity.tokens import credential_id_of, generate_api_token
from loreley_api.infrastructure.auth_store import (
    AuthStore,
    CredentialKind,
    CredentialRecord,
    StoredCredential,
)

logger = logging.getLogger(__name__)

MAX_API_TOKENS_PER_USER = 20
MAX_API_TOKEN_LIFETIME_DAYS = 365


@dataclass(frozen=True)
class ApiTokenInfo:
    token_id: str
    name: str
    created_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class IssuedApiToken:
    # 発行の応答でだけ返す。
    token: str = field(repr=False)
    info: ApiTokenInfo


class ApiTokenService:
    def __init__(self, *, store: AuthStore, clock: Clock) -> None:
        self._store = store
        self._clock = clock

    def list_tokens(self, authentication: Authentication) -> tuple[ApiTokenInfo, ...]:
        """作成日時の降順。"""
        return tuple(_info_of(stored.record) for stored in self._valid_tokens(authentication))

    def issue_token(
        self, authentication: Authentication, *, name: str, expires_in_days: int
    ) -> IssuedApiToken:
        """`name` と `expires_in_days` の規則は、呼び出し側が検査する。

        `TokenLimitReachedError`・`StoreUnavailableError`。同時に発行すると、上限をわずかに超えうる。
        """
        if len(self._valid_tokens(authentication)) >= MAX_API_TOKENS_PER_USER:
            raise TokenLimitReachedError("token limit reached")
        token = generate_api_token()
        now = self._clock.now()
        record = CredentialRecord(
            kind=CredentialKind.API_TOKEN,
            username=Username(authentication.principal.username),
            auth_version=authentication.auth_version,
            created_at=now,
            expires_at=now + timedelta(days=expires_in_days),
            token_id=str(uuid.uuid4()),
            name=name,
        )
        self._store.create_credential(credential_id_of(token), record)
        logger.info("api token issued: username=%s", record.username)
        return IssuedApiToken(token=token, info=_info_of(record))

    def revoke_token(self, authentication: Authentication, token_id: str) -> None:
        """`TokenNotFoundError`(ない、または他人のもの)・`StoreUnavailableError`。"""
        for stored in self._valid_tokens(authentication):
            if stored.record.token_id == token_id:
                self._store.delete_credential(stored.credential_id, kind=CredentialKind.API_TOKEN)
                logger.info("api token revoked: username=%s", stored.record.username)
                return
        raise TokenNotFoundError("token not found")

    def _valid_tokens(self, authentication: Authentication) -> tuple[StoredCredential, ...]:
        return self._store.list_api_tokens(
            Username(authentication.principal.username),
            auth_version=authentication.auth_version,
            now=self._clock.now(),
        )


def _info_of(record: CredentialRecord) -> ApiTokenInfo:
    return ApiTokenInfo(
        token_id=record.token_id,
        name=record.name,
        created_at=record.created_at,
        expires_at=record.expires_at,
    )
