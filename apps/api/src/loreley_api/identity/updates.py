"""利用者の文書の条件付き更新。"""

from collections.abc import Callable

from loreley_api.infrastructure.auth_store import (
    AuthStore,
    DocumentConflictError,
    StoredUser,
    StoreUnavailableError,
    UserRecord,
)

MAX_UPDATE_ATTEMPTS = 5


def update_with_retry(
    store: AuthStore,
    stored: StoredUser,
    change: Callable[[StoredUser | None], UserRecord | None],
) -> StoredUser:
    """`change` が作る内容を書き、書いた内容と版を返す。競合したら読み直して、`change` をやり直す。

    `change` には最新の文書(削除されていれば `None`)を渡す。中止するときは例外を送出し、
    変更が要らなければ `None` を返す(そのときは、読んだ内容をそのまま返す)。
    """
    current: StoredUser | None = stored
    for _ in range(MAX_UPDATE_ATTEMPTS):
        updated = change(current)
        if updated is None:
            return current or stored
        try:
            version = store.update_user(updated, expected_version=current.version)
        except DocumentConflictError:
            current = store.get_user(stored.record.username)
            continue
        return StoredUser(updated, version)
    raise StoreUnavailableError("user update kept conflicting")
