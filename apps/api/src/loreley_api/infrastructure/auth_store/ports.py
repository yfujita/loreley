"""利用者と資格情報の保存先の Protocol と型。

どの操作も、読み書きに失敗したら例外を送出する。「見つからない」(`None`・空)は、OpenSearch が
文書なしと答えたときだけで、失敗を「なし」や「許可」として返さない。
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Protocol, Self

from loreley_api.common.access import GrantedSourceAccess, Role
from loreley_api.common.identifiers import CredentialId, Username

_VERSION_PATTERN = re.compile(r"([0-9]{1,19})\.([0-9]{1,19})")

# 組み込みの guest のパスワードハッシュの固定値。Argon2 の形でないので、どのパスワードとも
# 一致しない(旧版のコードが読んでも、ログインできない)。
GUEST_PASSWORD_HASH = "!"


class StoreUnavailableError(Exception):
    """OpenSearch との通信の失敗、索引がない、保存された形の異常。応答は 503 `unavailable`。

    原因は `auth_store` がログに出す。メッセージは固定文で、接続先や ID を持たない。
    """


class InvalidUserDocumentError(StoreUnavailableError):
    """利用者の文書の形の異常(文書は読めた)。組み込みの guest だけは、無効として扱う。"""


class RejectedRequestError(StoreUnavailableError):
    """OpenSearch が要求を 400 で拒否した(古いマッピングへの書き込みなど)。通信はできている。"""


class DocumentConflictError(Exception):
    """同じ ID の文書がすでにある(作成)、または読んだ後に更新された(条件付きの更新)。"""


@dataclass(frozen=True)
class DocumentVersion:
    """条件付きの更新に使う `_seq_no` と `_primary_term`。API には `{seq_no}.{primary_term}`。"""

    seq_no: int
    primary_term: int

    @classmethod
    def parse(cls, text: str) -> Self | None:
        match = _VERSION_PATTERN.fullmatch(text)
        return cls(int(match[1]), int(match[2])) if match else None

    def __str__(self) -> str:
        return f"{self.seq_no}.{self.primary_term}"


class CredentialKind(StrEnum):
    SESSION = "session"
    API_TOKEN = "api_token"


@dataclass(frozen=True)
class GuestSettings:
    """組み込みの guest だけが持つ項目。"""

    # 公開構成での匿名利用を、管理者が許可したか。
    public_allowed: bool


@dataclass(frozen=True)
class UserRecord:
    username: Username
    password_hash: str = field(repr=False)
    role: Role
    enabled: bool
    password_change_required: bool
    source_access: GrantedSourceAccess
    # 変えると、この利用者の全資格情報が無効になる。
    auth_version: str = field(repr=False)
    created_at: datetime
    updated_at: datetime
    # `None` は一般の利用者(名前が `guest` でも)。
    guest: GuestSettings | None = None

    @property
    def is_guest(self) -> bool:
        return self.guest is not None


@dataclass(frozen=True)
class StoredUser:
    record: UserRecord
    version: DocumentVersion


@dataclass(frozen=True)
class CredentialRecord:
    kind: CredentialKind
    username: Username
    auth_version: str = field(repr=False)
    created_at: datetime
    expires_at: datetime
    # `api_token` だけが持つ。
    token_id: str | None = None
    name: str | None = None


@dataclass(frozen=True)
class StoredCredential:
    credential_id: CredentialId
    record: CredentialRecord


class AuthStore(Protocol):
    def find_missing_indices(self) -> tuple[str, ...]:
        """2 つの索引のうち、存在しないものの名前。"""
        ...

    def get_user(self, username: Username) -> StoredUser | None:
        """ID で読む(refresh を待たず、最新の内容が返る)。"""
        ...

    def list_users(self) -> tuple[StoredUser, ...]:
        """全利用者(`username` の昇順)。直前の書き込みは、refresh 済みのものだけが見える。"""
        ...

    def create_user(self, record: UserRecord) -> DocumentVersion:
        """同じ名前があれば `DocumentConflictError`。"""
        ...

    def update_user(
        self, record: UserRecord, *, expected_version: DocumentVersion
    ) -> DocumentVersion:
        """読んだ後に更新されていれば `DocumentConflictError`。"""
        ...

    def get_credential(self, credential_id: CredentialId) -> CredentialRecord | None:
        """期限切れでも、文書があれば返す(期限の判定は呼び出し側)。"""
        ...

    def list_api_tokens(
        self, username: Username, *, auth_version: str, now: datetime
    ) -> tuple[StoredCredential, ...]:
        """有効な API トークン(期限内で `auth_version` が一致)を、作成日時の降順で返す。"""
        ...

    def create_credential(self, credential_id: CredentialId, record: CredentialRecord) -> None: ...

    def delete_credential(self, credential_id: CredentialId, *, kind: CredentialKind) -> None:
        """なければ何もしない。`kind` は、一覧にすぐ反映するか(`api_token`)の判断に使う。"""
        ...

    def delete_expired_credentials(self, *, now: datetime) -> None: ...
