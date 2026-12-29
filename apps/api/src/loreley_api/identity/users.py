"""管理者による利用者の管理。

`create_user`・`set_temporary_password` はハッシュの計算をするので、`BlockingRunner` の
`password_hash` の枠で呼ぶ。ほかは `auth` の枠でよい。
入力の規則(パスワード・閲覧範囲・データソースの存在)は、呼び出し側が検査する。
"""

import dataclasses
import logging
from dataclasses import dataclass
from datetime import datetime

from loreley_api.common.access import Role, SelectedSources, SourceAccess
from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import Username
from loreley_api.identity.errors import (
    CannotModifySelfError,
    UsernameTakenError,
    UserNotFoundError,
    VersionConflictError,
)
from loreley_api.identity.passwords import PasswordHasher
from loreley_api.identity.tokens import generate_auth_version
from loreley_api.identity.updates import update_with_retry
from loreley_api.infrastructure.auth_store import (
    AuthStore,
    DocumentConflictError,
    DocumentVersion,
    StoredUser,
    UserRecord,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UserAccount:
    """管理画面に返せる利用者の情報(ハッシュと `auth_version` を持たない)。"""

    username: str
    role: Role
    enabled: bool
    password_change_required: bool
    source_access: SourceAccess
    created_at: datetime
    updated_at: datetime
    version: DocumentVersion


class UserAdminService:
    def __init__(self, *, store: AuthStore, hasher: PasswordHasher, clock: Clock) -> None:
        self._store = store
        self._hasher = hasher
        self._clock = clock

    def list_users(self) -> tuple[UserAccount, ...]:
        """全利用者(`username` の昇順)。"""
        return tuple(_account_of(user.record, user.version) for user in self._store.list_users())

    def get_user(self, username: Username) -> UserAccount:
        user = self._require_user(username)
        return _account_of(user.record, user.version)

    def create_user(
        self, username: Username, *, password: str, role: Role, source_access: SourceAccess
    ) -> UserAccount:
        """要変更の利用者を作る。`UsernameTakenError`・`StoreUnavailableError`。

        予約名(`RESERVED_USERNAMES`)は、呼び出し側が入力の違反にする(渡すと `ValueError`)。
        """
        if username.is_reserved:
            raise ValueError("reserved username")
        record = new_user_record(
            username,
            password_hash=self._hasher.hash(password),
            role=role,
            source_access=source_access,
            now=self._clock.now(),
        )
        try:
            version = self._store.create_user(record)
        except DocumentConflictError:
            raise UsernameTakenError("username taken") from None
        logger.info("user created: username=%s role=%s", username, role)
        return _account_of(record, version)

    def update_user(
        self,
        username: Username,
        *,
        acting_username: str,
        role: Role,
        enabled: bool,
        source_access: SourceAccess,
        expected_version: DocumentVersion,
    ) -> UserAccount:
        """ロール・有効・閲覧範囲を全置換する。無効にすると、資格情報がすべて無効になる。

        `UserNotFoundError`・`CannotModifySelfError`(自分のロール・有効の変更)・
        `VersionConflictError`・`StoreUnavailableError`。
        """
        current = self._require_user(username)
        record = current.record
        changes_own_standing = role != record.role or enabled != record.enabled
        if username.value == acting_username and changes_own_standing:
            raise CannotModifySelfError("cannot modify self")
        if current.version != expected_version:
            raise VersionConflictError("version conflict")
        is_being_disabled = record.enabled and not enabled
        updated = dataclasses.replace(
            record,
            role=role,
            enabled=enabled,
            source_access=source_access,
            # 再有効化しても古い資格情報が戻らないよう、無効にするときに変える。
            auth_version=generate_auth_version() if is_being_disabled else record.auth_version,
            updated_at=self._clock.now(),
        )
        try:
            version = self._store.update_user(updated, expected_version=expected_version)
        except DocumentConflictError:
            raise VersionConflictError("version conflict") from None
        logger.info("user updated: username=%s role=%s enabled=%s", username, role, enabled)
        return _account_of(updated, version)

    def set_temporary_password(
        self, username: Username, *, password: str, acting_username: str
    ) -> UserAccount:
        """仮パスワードを設定して要変更にする。資格情報はすべて無効になる。

        `UserNotFoundError`・`CannotModifySelfError`・`StoreUnavailableError`。
        """
        if username.value == acting_username:
            raise CannotModifySelfError("cannot modify self")
        current = self._require_user(username)
        changes = {
            "password_hash": self._hasher.hash(password),
            "auth_version": generate_auth_version(),
            "password_change_required": True,
            "updated_at": self._clock.now(),
        }

        def apply_change(latest: StoredUser | None) -> UserRecord:
            if latest is None:
                raise UserNotFoundError("user not found")
            return dataclasses.replace(latest.record, **changes)

        updated = update_with_retry(self._store, current, apply_change)
        logger.info("user password reset: username=%s", username)
        return _account_of(updated.record, updated.version)

    def remove_source_from_all_users(self, source_id: str) -> None:
        """データソースの登録の前に呼ぶ。同じ ID の削除前の権限が生き返るのを防ぐ。

        `StoreUnavailableError` のときは、呼び出し側は登録を中継しない。
        """
        self._store.refresh_users()
        for user in self._store.list_users():
            if _grants(user.record, source_id):
                self._remove_source(user, source_id)

    def _remove_source(self, user: StoredUser, source_id: str) -> None:
        now = self._clock.now()

        def apply_change(latest: StoredUser | None) -> UserRecord | None:
            if latest is None or not _grants(latest.record, source_id):
                return None
            remaining = latest.record.source_access.source_ids - {source_id}
            return dataclasses.replace(
                latest.record, source_access=SelectedSources(remaining), updated_at=now
            )

        update_with_retry(self._store, user, apply_change)
        logger.info("source permission removed: username=%s", user.record.username)

    def _require_user(self, username: Username) -> StoredUser:
        user = self._store.get_user(username)
        if user is None:
            raise UserNotFoundError("user not found")
        return user


def new_user_record(
    username: Username,
    *,
    password_hash: str,
    role: Role,
    source_access: SourceAccess,
    now: datetime,
) -> UserRecord:
    """新しい利用者は有効で、初回のログインでパスワードの変更が必要。"""
    return UserRecord(
        username=username,
        password_hash=password_hash,
        role=role,
        enabled=True,
        password_change_required=True,
        source_access=source_access,
        auth_version=generate_auth_version(),
        created_at=now,
        updated_at=now,
    )


def _grants(user: UserRecord, source_id: str) -> bool:
    access = user.source_access
    return isinstance(access, SelectedSources) and source_id in access.source_ids


def _account_of(record: UserRecord, version: DocumentVersion) -> UserAccount:
    return UserAccount(
        username=record.username.value,
        role=record.role,
        enabled=record.enabled,
        password_change_required=record.password_change_required,
        source_access=record.source_access,
        created_at=record.created_at,
        updated_at=record.updated_at,
        version=version,
    )
