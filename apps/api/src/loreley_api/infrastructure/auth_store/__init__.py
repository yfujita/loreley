"""利用者(`loreley-users`)と資格情報(`loreley-sessions`)の読み書き。

`identity` が使うのは `ports` の Protocol と型だけ。`main.py` は `create_auth_store` で組み立てる。
"""

from loreley_api.infrastructure.auth_store.config import AuthStoreConfig
from loreley_api.infrastructure.auth_store.connection import create_auth_store
from loreley_api.infrastructure.auth_store.ports import (
    AuthStore,
    CredentialKind,
    CredentialRecord,
    DocumentConflictError,
    DocumentVersion,
    StoredCredential,
    StoredUser,
    StoreUnavailableError,
    UserRecord,
)
from loreley_api.infrastructure.auth_store.store import OpenSearchAuthStore

__all__ = [
    "AuthStore",
    "AuthStoreConfig",
    "CredentialKind",
    "CredentialRecord",
    "DocumentConflictError",
    "DocumentVersion",
    "OpenSearchAuthStore",
    "StoreUnavailableError",
    "StoredCredential",
    "StoredUser",
    "UserRecord",
    "create_auth_store",
]
