"""ログイン・ログアウト・本人のパスワード変更(ブラウザのセッション)。

`login` と `change_password` はハッシュの計算をするので、`BlockingRunner` の `password_hash` の
枠で呼ぶ。`logout` は `auth` の枠でよい。
"""

import dataclasses
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from loreley_api.common.access import Principal
from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import Username
from loreley_api.identity.authentication import Authentication, principal_of
from loreley_api.identity.errors import (
    CredentialRevokedError,
    CurrentPasswordIncorrectError,
    InvalidCredentialsError,
    SessionIssueFailedError,
    TooManyAttemptsError,
)
from loreley_api.identity.passwords import PasswordHasher
from loreley_api.identity.throttle import LoginThrottle
from loreley_api.identity.tokens import (
    credential_id_of,
    generate_auth_version,
    generate_session_token,
)
from loreley_api.identity.updates import update_with_retry
from loreley_api.infrastructure.auth_store import (
    AuthStore,
    CredentialKind,
    CredentialRecord,
    StoredUser,
    StoreUnavailableError,
    UserRecord,
)

logger = logging.getLogger(__name__)

# 発行からの固定の期限(延長しない)。Cookie の `Max-Age` も同じ値にする。
SESSION_LIFETIME = timedelta(hours=12)


@dataclass(frozen=True)
class IssuedSession:
    # Cookie にだけ載せる。
    token: str = field(repr=False)
    principal: Principal
    expires_at: datetime


class SessionService:
    def __init__(
        self, *, store: AuthStore, hasher: PasswordHasher, throttle: LoginThrottle, clock: Clock
    ) -> None:
        self._store = store
        self._hasher = hasher
        self._throttle = throttle
        self._clock = clock

    def login(
        self, username: str, password: str, *, previous_token: str | None = None
    ) -> IssuedSession:
        """`previous_token`(要求に付いていたセッション)は、発行の前に削除する(固定化の防止)。

        `InvalidCredentialsError`・`TooManyAttemptsError`・`StoreUnavailableError`。
        """
        try:
            user = self._verify_login(username, password)
        except TooManyAttemptsError:
            # 読まずに拒否するので、利用者の有無が分からない。名前は出さない。
            logger.info("login rejected: too many attempts")
            raise
        self.logout(previous_token)
        session = self._issue(user)
        logger.info("login succeeded: username=%s", user.username)
        return session

    def logout(self, token: str | None) -> None:
        """冪等。保存先の失敗は `StoreUnavailableError`(呼び出し側は Cookie を残す)。"""
        credential_id = None if token is None else credential_id_of(token)
        if credential_id is not None:
            self._store.delete_credential(credential_id, kind=CredentialKind.SESSION)

    def change_password(
        self, authentication: Authentication, *, current_password: str, new_password: str
    ) -> IssuedSession:
        """パスワードを変えて、この画面用の新しいセッションを発行する。

        ほかのセッションと全 API トークンは無効になる。新しいパスワードの規則は呼び出し側が
        検査する。失敗は `CurrentPasswordIncorrectError`・`TooManyAttemptsError`・
        `CredentialRevokedError`・`SessionIssueFailedError`(変更は済んでいる)・
        `StoreUnavailableError`。
        """
        username = Username(authentication.principal.username)
        verified = self._store.get_user(username)
        if not _still_holds(verified, authentication.auth_version):
            raise CredentialRevokedError("credential revoked")
        with self._throttle.attempt(username.value) as attempt:
            if not self._hasher.verify(verified.record.password_hash, current_password):
                attempt.fail()
                logger.info("password change rejected: username=%s", username)
                raise CurrentPasswordIncorrectError("current password incorrect")
            attempt.succeed()
        updated = self._replace_password(verified, self._hasher.hash(new_password))
        try:
            session = self._issue(updated)
        except StoreUnavailableError:
            raise SessionIssueFailedError("session could not be issued") from None
        logger.info("password changed: username=%s", username)
        return session

    def _verify_login(self, username: str, password: str) -> UserRecord:
        with self._throttle.attempt(username) as attempt:
            # 形の合わない名前は、OpenSearch を読まずにダミーのハッシュを照合する。
            name = Username.parse(username)
            stored = None if name is None else self._store.get_user(name)
            # guest はパスワードでログインできない。固定値のハッシュは照合に渡さない
            # (壊れたハッシュとして扱われ、ERROR が出るため)。
            is_usable = stored is not None and stored.record.enabled and not stored.record.is_guest
            password_hash = stored.record.password_hash if is_usable else None
            if not self._hasher.verify(password_hash, password):
                attempt.fail()
                # 入力欄の取り違えでパスワードが残らないよう、実在する利用者のときだけ名前を出す。
                logger.info("login failed: username=%s", stored.record.username if stored else "-")
                raise InvalidCredentialsError("invalid credentials")
            attempt.succeed()
            return stored.record

    def _replace_password(self, verified: StoredUser, password_hash: str) -> UserRecord:
        changes = {
            "password_hash": password_hash,
            "auth_version": generate_auth_version(),
            "password_change_required": False,
            "updated_at": self._clock.now(),
        }

        def apply_change(current: StoredUser | None) -> UserRecord:
            # 照合の後に管理者の再設定・無効化が入っていたら、上書きしない。
            if not _still_holds(current, verified.record.auth_version):
                raise CredentialRevokedError("credential revoked")
            return dataclasses.replace(current.record, **changes)

        return update_with_retry(self._store, verified, apply_change).record

    def _issue(self, user: UserRecord) -> IssuedSession:
        token = generate_session_token()
        now = self._clock.now()
        expires_at = now + SESSION_LIFETIME
        self._store.create_credential(
            credential_id_of(token),
            CredentialRecord(
                kind=CredentialKind.SESSION,
                username=user.username,
                # 照合に使った(または自分が書いた)文書の値。読み直さない。
                auth_version=user.auth_version,
                created_at=now,
                expires_at=expires_at,
            ),
        )
        return IssuedSession(token=token, principal=principal_of(user), expires_at=expires_at)


def _still_holds(stored: StoredUser | None, auth_version: str) -> bool:
    return (
        stored is not None and stored.record.enabled and stored.record.auth_version == auth_version
    )
