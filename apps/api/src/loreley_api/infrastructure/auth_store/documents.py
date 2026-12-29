"""レコードと OpenSearch の文書の相互変換(`infra/opensearch/schema/users.json`・`sessions.json`)。

必須項目の欠落・型違いは `DocumentShapeError`。一部が読めない文書を、既定値で補って使わない
(権限の判定に使うため)。
"""

from collections.abc import Mapping
from datetime import datetime

from loreley_api.common.access import (
    AllSources,
    GrantedSourceAccess,
    GrantedSources,
    Role,
    SourceGrant,
)
from loreley_api.common.identifiers import Username
from loreley_api.common.timestamps import format_instant, parse_instant
from loreley_api.infrastructure.auth_store.ports import CredentialKind, CredentialRecord, UserRecord

SOURCE_ACCESS_ALL = "all"
SOURCE_ACCESS_SELECTED = "selected"


class DocumentShapeError(Exception):
    """保存された文書(または応答)が、期待の形でない。メッセージに値を含めない。"""


def user_to_document(record: UserRecord) -> dict[str, object]:
    access = record.source_access
    is_selected = isinstance(access, GrantedSources)
    grants = sorted(access.grants, key=lambda grant: grant.source_id) if is_selected else []
    return {
        "username": record.username.value,
        "password_hash": record.password_hash,
        "role": record.role.value,
        "enabled": record.enabled,
        "password_change_required": record.password_change_required,
        "source_access_mode": SOURCE_ACCESS_SELECTED if is_selected else SOURCE_ACCESS_ALL,
        "source_grants": [
            {"source_id": grant.source_id, "registration_id": grant.registration_id}
            for grant in grants
        ],
        "auth_version": record.auth_version,
        "created_at": format_instant(record.created_at),
        "updated_at": format_instant(record.updated_at),
    }


def user_from_document(source: object) -> UserRecord:
    document = as_object(source)
    try:
        return UserRecord(
            username=Username(_string(document, "username")),
            password_hash=_string(document, "password_hash"),
            role=Role(_string(document, "role")),
            enabled=_boolean(document, "enabled"),
            password_change_required=_boolean(document, "password_change_required"),
            source_access=_source_access(document),
            auth_version=_string(document, "auth_version"),
            created_at=_instant(document, "created_at"),
            updated_at=_instant(document, "updated_at"),
        )
    except ValueError:
        # 列挙・名前・日時の値の異常。元の例外は値を含むので、連鎖させない。
        raise DocumentShapeError("invalid user document") from None


def credential_to_document(record: CredentialRecord) -> dict[str, object]:
    document: dict[str, object] = {
        "kind": record.kind.value,
        "username": record.username.value,
        "auth_version": record.auth_version,
        "created_at": format_instant(record.created_at),
        "expires_at": format_instant(record.expires_at),
    }
    if record.kind is CredentialKind.API_TOKEN:
        document["token_id"] = record.token_id
        document["name"] = record.name
    return document


def credential_from_document(source: object) -> CredentialRecord:
    document = as_object(source)
    try:
        kind = CredentialKind(_string(document, "kind"))
        is_api_token = kind is CredentialKind.API_TOKEN
        return CredentialRecord(
            kind=kind,
            username=Username(_string(document, "username")),
            auth_version=_string(document, "auth_version"),
            created_at=_instant(document, "created_at"),
            expires_at=_instant(document, "expires_at"),
            token_id=_string(document, "token_id") if is_api_token else None,
            name=_string(document, "name") if is_api_token else None,
        )
    except ValueError:
        raise DocumentShapeError("invalid credential document") from None


def as_object(value: object) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise DocumentShapeError("expected an object")
    return value


def _string(document: Mapping[str, object], name: str) -> str:
    value = document.get(name)
    if not isinstance(value, str):
        raise DocumentShapeError(f"{name} is not a string")
    return value


def _boolean(document: Mapping[str, object], name: str) -> bool:
    value = document.get(name)
    if not isinstance(value, bool):
        raise DocumentShapeError(f"{name} is not a boolean")
    return value


def _instant(document: Mapping[str, object], name: str) -> datetime:
    return parse_instant(_string(document, name))


def _source_access(document: Mapping[str, object]) -> GrantedSourceAccess:
    mode = _string(document, "source_access_mode")
    if mode == SOURCE_ACCESS_ALL:
        return AllSources()
    grants = document.get("source_grants")
    if mode != SOURCE_ACCESS_SELECTED or not isinstance(grants, list):
        raise DocumentShapeError("invalid source access")
    return GrantedSources(frozenset(_source_grant(as_object(grant)) for grant in grants))


def _source_grant(document: Mapping[str, object]) -> SourceGrant:
    return SourceGrant(
        source_id=_string(document, "source_id"),
        registration_id=_string(document, "registration_id"),
    )
