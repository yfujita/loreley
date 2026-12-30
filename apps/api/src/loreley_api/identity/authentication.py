"""資格情報の検証。結果はキャッシュせず、失効と権限の変更が次の要求から効くようにする。"""

from collections.abc import Collection
from dataclasses import dataclass, field

from loreley_api.common.access import Principal
from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import CredentialId
from loreley_api.identity.tokens import credential_id_of
from loreley_api.infrastructure.auth_store import AuthStore, CredentialKind, UserRecord


@dataclass(frozen=True)
class Authentication:
    """検証できた資格情報。Auth API だけが使う(ほかの機能には `principal` だけを渡す)。"""

    principal: Principal
    credential_id: CredentialId
    kind: CredentialKind
    # 検証に使った利用者の文書の値。この資格情報から別の資格情報を発行するときに引き継ぐ
    # (発行の直前に読み直すと、間に入った管理者の無効化を打ち消してしまう)。
    auth_version: str = field(repr=False)


def principal_of(user: UserRecord) -> Principal:
    return Principal(
        username=user.username.value,
        role=user.role,
        password_change_required=user.password_change_required,
        source_access=user.source_access,
        is_guest=user.is_guest,
    )


class Authenticator:
    def __init__(self, store: AuthStore, clock: Clock) -> None:
        self._store = store
        self._clock = clock

    def authenticate(
        self, token: str, *, accepted_kinds: Collection[CredentialKind]
    ) -> Authentication | None:
        """`token` が有効で、種類が `accepted_kinds` にあるときだけ返す。

        要変更(`principal.password_change_required`)とロールは、呼び出し側(guard)が調べる。
        保存先の失敗は `StoreUnavailableError`(許可にも未認証にもしない)。
        """
        credential_id = credential_id_of(token)
        if credential_id is None:
            return None
        return self.authenticate_by_id(credential_id, accepted_kinds=accepted_kinds)

    def authenticate_by_id(
        self, credential_id: CredentialId, *, accepted_kinds: Collection[CredentialKind]
    ) -> Authentication | None:
        """`authenticate` の、トークンの代わりに文書 ID を受け取る形。

        代理トークンの元(生のトークンは持っていない)を読み直すためにある。
        """
        credential = self._store.get_credential(credential_id)
        # 期限切れは、掃除を待たずに拒否する。
        if (
            credential is None
            or credential.expires_at <= self._clock.now()
            or credential.kind not in accepted_kinds
        ):
            return None
        stored = self._store.get_user(credential.username)
        # guest はセッションも API トークンも持たない。文書が残っていても使わせない。
        if (
            stored is None
            or stored.record.is_guest
            or not stored.record.enabled
            or stored.record.auth_version != credential.auth_version
        ):
            return None
        return Authentication(
            principal=principal_of(stored.record),
            credential_id=credential_id,
            kind=credential.kind,
            auth_version=credential.auth_version,
        )
