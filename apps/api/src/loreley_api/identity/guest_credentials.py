"""guest の Chat のための、短命の代理資格情報(認証・認可設計書 v0.2 13.1)。

「guest として検索してよい」ことだけを表し、権限を持たない(有効判定と閲覧範囲は、使うたびに
guest の文書から求める)。状態はメモリだけに持つ(`api` は単一プロセス。再起動で消える)。
"""

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import CredentialId
from loreley_api.identity.tokens import credential_id_of, generate_guest_token

logger = logging.getLogger(__name__)

GUEST_CREDENTIAL_LIFETIME = timedelta(minutes=60)
# 残りがこれ以上ある間は同じ値を返す。`mcp` の回数制限はトークンごとなので、要求のたびに新しい
# 値を作ると、guest に制限が効かない。
MIN_REMAINING_LIFETIME = timedelta(minutes=30)


@dataclass(frozen=True)
class GuestCredential:
    # 発行の応答でだけ返す。
    token: str = field(repr=False)
    expires_at: datetime


class GuestCredentials:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._latest: GuestCredential | None = None
        # 値を切り替えた後も、前の値は期限まで使える。
        self._expiry_by_id: dict[CredentialId, datetime] = {}

    def issue(self) -> GuestCredential:
        with self._lock:
            now = self._clock.now()
            if self._latest is None or self._latest.expires_at - now < MIN_REMAINING_LIFETIME:
                self._latest = self._create(now)
            return self._latest

    def is_issued(self, token: str) -> bool:
        """`token` がここで発行した期限内の値か。guest が有効かは調べない。"""
        credential_id = credential_id_of(token)
        if credential_id is None:
            return False
        with self._lock:
            expires_at = self._expiry_by_id.get(credential_id)
        return expires_at is not None and self._clock.now() < expires_at

    def _create(self, now: datetime) -> GuestCredential:
        """呼び出し側がロックを持つ。"""
        self._expiry_by_id = {
            credential_id: expires_at
            for credential_id, expires_at in self._expiry_by_id.items()
            if now < expires_at
        }
        credential = GuestCredential(generate_guest_token(), now + GUEST_CREDENTIAL_LIFETIME)
        self._expiry_by_id[credential_id_of(credential.token)] = credential.expires_at
        logger.info("guest credential issued")
        return credential
