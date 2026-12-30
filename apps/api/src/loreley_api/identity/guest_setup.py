"""初期セットアップのうち、組み込みの guest の分(認証・認可設計書 v0.2 8.1 の表)。

新規のセットアップかどうかは、guest の作成が利用者の索引への最初の書き込み(`_seq_no` = 0)か
どうかで見分ける。`admin` を作り直す復旧では過去の書き込みがあるので、guest は有効にならない。

guest だけの問題(同名の一般利用者、壊れた文書、書き込みの 400)は、警告を出して guest を無効の
ままにし、セットアップを止めない。通信の失敗と競合は送出し、呼び出し側がやり直す。
"""

import dataclasses
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from loreley_api.common.access import AllSources, GrantedSources, Role
from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import GUEST_USERNAME, Username
from loreley_api.identity.tokens import generate_auth_version
from loreley_api.infrastructure.auth_store import (
    GUEST_PASSWORD_HASH,
    AuthStore,
    GuestSettings,
    InvalidUserDocumentError,
    RejectedRequestError,
    StoredUser,
    UserRecord,
)

logger = logging.getLogger(__name__)

# 索引への最初の書き込みの `_seq_no`。
FIRST_SEQ_NO = 0


@dataclass(frozen=True)
class GuestState:
    """セットアップの表が区別する、`_doc/guest` の状態。"""

    is_absent: bool = False
    # 索引への最初の書き込みのまま無効の、組み込みの guest(初期化の途中で止まった状態)。
    untouched: StoredUser | None = None


class GuestSetup:
    def __init__(self, *, store: AuthStore, clock: Clock) -> None:
        self._store = store
        self._clock = clock
        # 警告は起動ごとに 1 回(セットアップは、完了するまで繰り返す)。
        self._has_warned = False

    def read_state(self) -> GuestState:
        try:
            stored = self._store.get_user(Username(GUEST_USERNAME))
        except InvalidUserDocumentError:
            self._warn_unusable()
            return GuestState()
        if stored is None:
            return GuestState(is_absent=True)
        if not stored.record.is_guest:
            self._warn_unusable()
            return GuestState()
        is_untouched = not stored.record.enabled and stored.version.seq_no == FIRST_SEQ_NO
        return GuestState(untouched=stored if is_untouched else None)

    def enable_for_new_installation(self, untouched: StoredUser | None) -> None:
        """ローカル構成で `admin` を作る前に呼ぶ(表の #1・#2)。

        guest が索引への最初の書き込みなら、有効・全データソースにする。無効で作ってから有効に
        するのは、途中で止まっても有効のまま残らないようにするため。
        """
        with self._tolerating_rejected_write():
            guest = untouched or self._create_disabled()
            if guest.version.seq_no != FIRST_SEQ_NO:
                return
            enabled = dataclasses.replace(
                guest.record,
                enabled=True,
                source_access=AllSources(),
                updated_at=self._clock.now(),
            )
            self._store.update_user(enabled, expected_version=guest.version)
            logger.info("guest enabled for the new installation")

    def advance_version(self, untouched: StoredUser) -> None:
        """公開構成で `admin` を作る前に呼ぶ(表の #3)。内容を変えずに書き直し、番号を進める。

        こうしないと、後でローカル構成にして `admin` を作り直したときに、新規と区別できない。
        書けないまま `admin` を作らないよう、失敗は 400 も含めて送出する。
        """
        self._store.update_user(untouched.record, expected_version=untouched.version)

    def create_disabled(self) -> None:
        """表の #4・#5。"""
        with self._tolerating_rejected_write():
            self._create_disabled()

    def _create_disabled(self) -> StoredUser:
        record = _new_guest_record(self._clock.now())
        version = self._store.create_user(record)
        logger.info("guest created: enabled=False")
        return StoredUser(record, version)

    @contextmanager
    def _tolerating_rejected_write(self) -> Iterator[None]:
        try:
            yield
        except RejectedRequestError:
            self._warn_unusable()

    def _warn_unusable(self) -> None:
        if self._has_warned:
            return
        self._has_warned = True
        logger.warning(
            "the built-in guest cannot be set up: anonymous access is disabled (see README)"
        )


def _new_guest_record(now: datetime) -> UserRecord:
    """無効で、閲覧範囲が空の guest。有効にするだけでは、何も公開されない。"""
    return UserRecord(
        username=Username(GUEST_USERNAME),
        password_hash=GUEST_PASSWORD_HASH,
        role=Role.USER,
        enabled=False,
        password_change_required=False,
        source_access=GrantedSources(frozenset()),
        auth_version=generate_auth_version(),
        created_at=now,
        updated_at=now,
        guest=GuestSettings(public_allowed=False),
    )
