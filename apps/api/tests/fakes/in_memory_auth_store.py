"""`AuthStore` のメモリ上の実装。失敗と、読み書きの間に入る別の操作を再現できる。"""

from collections.abc import Callable
from datetime import datetime

from loreley_api.common.identifiers import CredentialId, Username
from loreley_api.infrastructure.auth_store import (
    CredentialKind,
    CredentialRecord,
    DocumentConflictError,
    DocumentVersion,
    InvalidUserDocumentError,
    RejectedRequestError,
    StoredCredential,
    StoredUser,
    StoreUnavailableError,
    UserRecord,
)


class InMemoryAuthStore:
    def __init__(self) -> None:
        self.users: dict[Username, StoredUser] = {}
        self.credentials: dict[CredentialId, CredentialRecord] = {}
        self.missing_indices: tuple[str, ...] = ()
        # 失敗させる操作(メソッド名)。`"*"` はすべて。
        self.failing: set[str] = set()
        # 呼ばれたメソッド名(順)。
        self.calls: list[str] = []
        # 次の `update_user` の直前に 1 回だけ実行する操作(競合の再現)。
        self.before_update: list[Callable[[], None]] = []
        self.close_count = 0
        # 文書の形が壊れている利用者と、書き込みが 400 で拒否される利用者。
        self.broken_users: set[Username] = set()
        self.rejected_users: set[Username] = set()
        # OpenSearch と同じく、利用者の索引への最初の書き込みが 0。
        self._next_seq_no = 0

    def put_user(self, record: UserRecord) -> StoredUser:
        """テストの準備・別の操作の再現用。版を進めて置き換える(`calls` に残さない)。"""
        stored = StoredUser(record, DocumentVersion(self._next_seq_no, 1))
        self._next_seq_no += 1
        self.users[record.username] = stored
        return stored

    def close(self) -> None:
        """`main` が、クライアントの停止で呼ぶ。"""
        self.close_count += 1

    def find_missing_indices(self) -> tuple[str, ...]:
        self._enter("find_missing_indices")
        return self.missing_indices

    def get_user(self, username: Username) -> StoredUser | None:
        self._enter("get_user")
        if username in self.broken_users:
            raise InvalidUserDocumentError("auth store is unavailable")
        return self.users.get(username)

    def list_users(self) -> tuple[StoredUser, ...]:
        self._enter("list_users")
        # 実物と同じく、壊れた guest の行は除き、ほかの利用者が壊れていれば失敗にする。
        if self.broken_users - {Username("guest")}:
            raise InvalidUserDocumentError("auth store is unavailable")
        names = sorted(set(self.users) - self.broken_users, key=str)
        return tuple(self.users[name] for name in names)

    def create_user(self, record: UserRecord) -> DocumentVersion:
        self._enter("create_user")
        self._reject_if_configured(record.username)
        if record.username in self.users:
            raise DocumentConflictError("document conflict")
        return self.put_user(record).version

    def update_user(
        self, record: UserRecord, *, expected_version: DocumentVersion
    ) -> DocumentVersion:
        self._enter("update_user")
        self._reject_if_configured(record.username)
        if self.before_update:
            self.before_update.pop(0)()
        current = self.users.get(record.username)
        if current is None or current.version != expected_version:
            raise DocumentConflictError("document conflict")
        return self.put_user(record).version

    def get_credential(self, credential_id: CredentialId) -> CredentialRecord | None:
        self._enter("get_credential")
        return self.credentials.get(credential_id)

    def list_api_tokens(
        self, username: Username, *, auth_version: str, now: datetime
    ) -> tuple[StoredCredential, ...]:
        self._enter("list_api_tokens")
        matches = [
            StoredCredential(credential_id, record)
            for credential_id, record in self.credentials.items()
            if record.kind is CredentialKind.API_TOKEN
            and record.username == username
            and record.auth_version == auth_version
            and record.expires_at > now
        ]
        return tuple(sorted(matches, key=lambda item: item.record.created_at, reverse=True))

    def create_credential(self, credential_id: CredentialId, record: CredentialRecord) -> None:
        self._enter("create_credential")
        if credential_id in self.credentials:
            raise DocumentConflictError("document conflict")
        self.credentials[credential_id] = record

    def delete_credential(self, credential_id: CredentialId, *, kind: CredentialKind) -> None:
        self._enter("delete_credential")
        self.credentials.pop(credential_id, None)

    def delete_expired_credentials(self, *, now: datetime) -> None:
        self._enter("delete_expired_credentials")
        self.credentials = {
            credential_id: record
            for credential_id, record in self.credentials.items()
            if record.expires_at > now
        }

    def _reject_if_configured(self, username: Username) -> None:
        if username in self.rejected_users:
            raise RejectedRequestError("auth store is unavailable")

    def _enter(self, operation: str) -> None:
        self.calls.append(operation)
        if operation in self.failing or "*" in self.failing:
            raise StoreUnavailableError("auth store is unavailable")
