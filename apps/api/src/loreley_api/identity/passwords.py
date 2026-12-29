"""パスワードのハッシュと照合(Argon2id)。

計算は 1 回で 64 MiB を使うので、要求から呼ぶ操作は `BlockingRunner` の `password_hash` の枠
(同時 2 件)で実行する。
"""

import logging
import secrets
from functools import cached_property
from typing import Protocol

import argon2
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

logger = logging.getLogger(__name__)


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password_hash: str | None, password: str) -> bool:
        """`password_hash` が `None`(利用者がない・無効)なら、同じ手間をかけて `False`。"""
        ...


class Argon2PasswordHasher:
    def __init__(
        self, *, time_cost: int = 3, memory_cost_kib: int = 65_536, parallelism: int = 4
    ) -> None:
        self._hasher = argon2.PasswordHasher(
            time_cost=time_cost,
            memory_cost=memory_cost_kib,
            parallelism=parallelism,
            hash_len=32,
            salt_len=16,
            type=argon2.Type.ID,
        )

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str | None, password: str) -> bool:
        if password_hash is None:
            # 応答時間で利用者の有無を判別しにくくするため、ダミーのハッシュを照合する。
            self._matches(self._dummy_hash, password)
            return False
        return self._matches(password_hash, password)

    @cached_property
    def _dummy_hash(self) -> str:
        return self._hasher.hash(secrets.token_urlsafe(32))

    def _matches(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except VerifyMismatchError:
            return False
        except (InvalidHashError, VerificationError) as error:
            # 保存されたハッシュが壊れている。許可しない。
            logger.error("stored password hash is unusable: error=%s", type(error).__name__)
            return False
