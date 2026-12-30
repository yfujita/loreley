"""`chat`・`mcp` に渡す、短命の代理トークン(認証・認可設計書 v0.3 13.1)。

「セッションか guest の代わりに検索してよい」ことだけを表し、権限を持たない(失効と権限は、使う
たびに結び付き先の文書から求める)。状態はメモリだけに持つ(`api` は単一プロセス。再起動で消える)。
"""

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import CredentialId
from loreley_api.identity.tokens import credential_id_of, generate_delegated_token

logger = logging.getLogger(__name__)

DELEGATED_CREDENTIAL_LIFETIME = timedelta(minutes=60)
# 残りがこれ以上ある間は、同じ結び付き先に同じ値を返す。`mcp` の回数制限はトークンごとなので、
# 質問のたびに新しい値を作ると、制限が効かない。
MIN_REMAINING_LIFETIME = timedelta(minutes=30)


@dataclass(frozen=True)
class Delegation:
    """代理トークンの結び付き先。"""

    # 元のセッションの文書 ID。`None` は guest。
    session_id: CredentialId | None


@dataclass(frozen=True)
class DelegatedCredential:
    # nginx の `auth_request` への応答ヘッダーでだけ返す。
    token: str = field(repr=False)
    expires_at: datetime


@dataclass(frozen=True)
class _IssuedToken:
    delegation: Delegation
    expires_at: datetime


class DelegatedCredentials:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._latest: dict[Delegation, DelegatedCredential] = {}
        # 値を切り替えた後も、前の値は期限まで使える。
        self._issued: dict[CredentialId, _IssuedToken] = {}

    def issue(self, session_id: CredentialId | None) -> DelegatedCredential:
        """`session_id` は検証済みのセッションの文書 ID。`None` なら guest の代理。"""
        delegation = Delegation(session_id)
        with self._lock:
            now = self._clock.now()
            latest = self._latest.get(delegation)
            if latest is not None and latest.expires_at - now >= MIN_REMAINING_LIFETIME:
                return latest
            return self._create(delegation, now)

    def find(self, token: str) -> Delegation | None:
        """`token` がここで発行した期限内の値なら、その結び付き先。

        結び付き先がまだ有効かは調べない。
        """
        credential_id = credential_id_of(token)
        if credential_id is None:
            return None
        with self._lock:
            issued = self._issued.get(credential_id)
        if issued is None or issued.expires_at <= self._clock.now():
            return None
        return issued.delegation

    def _create(self, delegation: Delegation, now: datetime) -> DelegatedCredential:
        """呼び出し側がロックを持つ。"""
        self._drop_expired(now)
        credential = DelegatedCredential(
            generate_delegated_token(), now + DELEGATED_CREDENTIAL_LIFETIME
        )
        self._latest[delegation] = credential
        self._issued[credential_id_of(credential.token)] = _IssuedToken(
            delegation, credential.expires_at
        )
        logger.info(
            "delegated credential issued: origin=%s",
            "guest" if delegation.session_id is None else "session",
        )
        return credential

    def _drop_expired(self, now: datetime) -> None:
        self._latest = {
            delegation: credential
            for delegation, credential in self._latest.items()
            if now < credential.expires_at
        }
        self._issued = {
            credential_id: issued
            for credential_id, issued in self._issued.items()
            if now < issued.expires_at
        }
