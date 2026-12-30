"""管理者による利用者の管理。

`create_user`・`set_temporary_password` はハッシュの計算をするので、`BlockingRunner` の
`password_hash` の枠で呼ぶ。ほかは `auth` の枠でよい。
入力の規則(パスワード・閲覧範囲・データソースの存在)は、呼び出し側が検査する。

組み込みの guest の `enabled` は、保存された値ではなく、今の構成での有効判定を返す。画面が
閲覧範囲だけを直して保存したときに、意図せず公開しないため。
"""

import dataclasses
import logging
from dataclasses import dataclass
from datetime import datetime

from loreley_api.common.access import GrantedSourceAccess, Role
from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import Username
from loreley_api.identity.errors import (
    CannotModifyGuestError,
    CannotModifySelfError,
    GuestRoleNotAllowedError,
    UsernameTakenError,
    UserNotFoundError,
    VersionConflictError,
)
from loreley_api.identity.guest import is_guest_enabled
from loreley_api.identity.passwords import PasswordHasher
from loreley_api.identity.tokens import generate_auth_version
from loreley_api.identity.updates import update_with_retry
from loreley_api.infrastructure.auth_store import (
    AuthStore,
    DocumentConflictError,
    DocumentVersion,
    GuestSettings,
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
    source_access: GrantedSourceAccess
    created_at: datetime
    updated_at: datetime
    version: DocumentVersion
    # 組み込みの guest か(同じ名前の一般の利用者は `False`)。
    is_guest: bool
    # guest が保存上は有効だが、公開構成での利用が許可されていない。
    needs_public_approval: bool


class UserAdminService:
    def __init__(
        self, *, store: AuthStore, hasher: PasswordHasher, clock: Clock, is_public: bool
    ) -> None:
        self._store = store
        self._hasher = hasher
        self._clock = clock
        self._is_public = is_public

    def list_users(self) -> tuple[UserAccount, ...]:
        """全利用者(`username` の昇順)。"""
        return tuple(
            self._account_of(user.record, user.version) for user in self._store.list_users()
        )

    def get_user(self, username: Username) -> UserAccount:
        user = self._require_user(username)
        return self._account_of(user.record, user.version)

    def create_user(
        self, username: Username, *, password: str, role: Role, source_access: GrantedSourceAccess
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
        return self._account_of(record, version)

    def update_user(
        self,
        username: Username,
        *,
        acting_username: str,
        role: Role,
        enabled: bool,
        source_access: GrantedSourceAccess,
        expected_version: DocumentVersion,
    ) -> UserAccount:
        """ロール・有効・閲覧範囲を全置換する。無効にすると、資格情報がすべて無効になる。

        組み込みの guest は、公開構成で有効にして保存したときだけ、公開の利用を許可する。
        それ以外の保存は、許可を取り消す。

        `UserNotFoundError`・`GuestRoleNotAllowedError`・
        `CannotModifySelfError`(自分のロール・有効の変更)・`VersionConflictError`・
        `StoreUnavailableError`。
        """
        current = self._require_user(username)
        record = current.record
        if record.is_guest and role is not Role.USER:
            raise GuestRoleNotAllowedError("the role of the guest cannot be changed")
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
            guest=(
                GuestSettings(public_allowed=self._is_public and enabled)
                if record.is_guest
                else None
            ),
        )
        try:
            version = self._store.update_user(updated, expected_version=expected_version)
        except DocumentConflictError:
            raise VersionConflictError("version conflict") from None
        logger.info("user updated: username=%s role=%s enabled=%s", username, role, enabled)
        return self._account_of(updated, version)

    def set_temporary_password(
        self, username: Username, *, password: str, acting_username: str
    ) -> UserAccount:
        """仮パスワードを設定して要変更にする。資格情報はすべて無効になる。

        `UserNotFoundError`・`CannotModifySelfError`・`CannotModifyGuestError`・
        `StoreUnavailableError`。
        """
        if username.value == acting_username:
            raise CannotModifySelfError("cannot modify self")
        current = self._require_user(username)
        if current.record.is_guest:
            raise CannotModifyGuestError("the guest has no password")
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
        return self._account_of(updated.record, updated.version)

    def _require_user(self, username: Username) -> StoredUser:
        user = self._store.get_user(username)
        if user is None:
            raise UserNotFoundError("user not found")
        return user

    def _account_of(self, record: UserRecord, version: DocumentVersion) -> UserAccount:
        is_enabled = (
            is_guest_enabled(record, is_public=self._is_public)
            if record.is_guest
            else record.enabled
        )
        return UserAccount(
            username=record.username.value,
            role=record.role,
            enabled=is_enabled,
            password_change_required=record.password_change_required,
            source_access=record.source_access,
            created_at=record.created_at,
            updated_at=record.updated_at,
            version=version,
            is_guest=record.is_guest,
            needs_public_approval=record.enabled and not is_enabled,
        )


def new_user_record(
    username: Username,
    *,
    password_hash: str,
    role: Role,
    source_access: GrantedSourceAccess,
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
