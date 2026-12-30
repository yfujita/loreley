"""組み込みの guest の有効判定と、`Principal` の作成(認証・認可設計書 v0.2 4.1・5.3)。

有効かどうかは保存せず、要求ごとに文書と構成から求める(無効化と閲覧範囲の変更が、次の要求から
効くように、結果もキャッシュしない)。
"""

from loreley_api.common.access import Principal
from loreley_api.common.identifiers import GUEST_USERNAME, Username
from loreley_api.identity.authentication import principal_of
from loreley_api.infrastructure.auth_store import AuthStore, InvalidUserDocumentError, UserRecord


def is_guest_enabled(record: UserRecord, *, is_public: bool) -> bool:
    """組み込みの guest が匿名利用に使えるか。公開構成では、管理者の許可も要る。"""
    if record.guest is None:
        return False
    return record.enabled and (not is_public or record.guest.public_allowed)


class GuestAccess:
    def __init__(self, *, store: AuthStore, is_public: bool) -> None:
        self._store = store
        self._is_public = is_public

    def fetch_principal(self) -> Principal | None:
        """guest が有効なら、その `Principal`。文書がない・一般の利用者・壊れているときは `None`。

        読めなければ `StoreUnavailableError`(許可にも無効にもしない)。
        """
        try:
            stored = self._store.get_user(Username(GUEST_USERNAME))
        except InvalidUserDocumentError:
            # 原因は `auth_store` が ERROR に出している。
            return None
        if stored is None or not is_guest_enabled(stored.record, is_public=self._is_public):
            return None
        return principal_of(stored.record)
