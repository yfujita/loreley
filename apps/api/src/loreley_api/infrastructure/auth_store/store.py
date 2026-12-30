"""`AuthStore` の OpenSearch 実装。読み取りはここ、書き込みは `writer.py`。

認証と権限の判定に使う読み取りは、ID 指定の GET(リアルタイム)だけで、検索を使わない。
例外は外へ漏らさず、`StoreUnavailableError` か `DocumentConflictError` にする。
"""

import logging
from collections.abc import Callable, Mapping
from datetime import datetime

from opensearchpy import OpenSearch
from opensearchpy.exceptions import ConflictError, NotFoundError, RequestError, TransportError

from loreley_api.common.identifiers import GUEST_USERNAME, CredentialId, Username
from loreley_api.common.timestamps import format_instant
from loreley_api.infrastructure.auth_store.documents import (
    DocumentShapeError,
    UserDocumentShapeError,
    as_object,
    credential_from_document,
    credential_to_document,
    user_from_document,
    user_to_document,
)
from loreley_api.infrastructure.auth_store.ports import (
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
from loreley_api.infrastructure.auth_store.writer import AuthStoreWriter

logger = logging.getLogger(__name__)

# 一覧の上限(`index.max_result_window` の既定値)。超えたら、一部だけを返さず失敗にする。
MAX_USERS = 10_000
# 有効な API トークンは 1 人 20 個まで(同時発行でわずかに超えうる)なので、十分に大きい値。
MAX_LISTED_TOKENS = 1_000

_INDEX_NOT_FOUND = "index_not_found_exception"


class OpenSearchAuthStore:
    def __init__(
        self,
        *,
        read_client: OpenSearch,
        write_client: OpenSearch,
        users_index: str,
        sessions_index: str,
    ) -> None:
        self._read_client = read_client
        self._writer = AuthStoreWriter(
            write_client, users_index=users_index, sessions_index=sessions_index
        )
        self._write_client = write_client
        self._users_index = users_index
        self._sessions_index = sessions_index

    def close(self) -> None:
        self._read_client.close()
        self._write_client.close()

    def find_missing_indices(self) -> tuple[str, ...]:
        def find() -> tuple[str, ...]:
            return tuple(
                index
                for index in (self._users_index, self._sessions_index)
                if not self._read_client.indices.exists(index=index)
            )

        return self._guarded("indices.exists", find)

    def get_user(self, username: Username) -> StoredUser | None:
        def get() -> StoredUser | None:
            response = self._fetch_document(self._users_index, username.value)
            if response is None:
                return None
            stored = _stored_user_of(response)
            if stored.record.username != username:
                raise UserDocumentShapeError("username does not match the document id")
            return stored

        return self._guarded("users.get", get)

    def list_users(self) -> tuple[StoredUser, ...]:
        body = {
            "query": {"match_all": {}},
            "sort": [{"username": "asc"}],
            "size": MAX_USERS,
            "track_total_hits": True,
            "seq_no_primary_term": True,
        }

        def search() -> tuple[StoredUser, ...]:
            hits = self._search_all(self._users_index, body, max_total=MAX_USERS)
            listed = (_listed_user_of(hit) for hit in hits)
            return tuple(user for user in listed if user is not None)

        return self._guarded("users.list", search)

    def create_user(self, record: UserRecord) -> DocumentVersion:
        def create() -> DocumentVersion:
            response = self._writer.create_user(
                document_id=record.username.value, document=user_to_document(record)
            )
            return _version_of(as_object(response))

        return self._guarded("users.create", create)

    def update_user(
        self, record: UserRecord, *, expected_version: DocumentVersion
    ) -> DocumentVersion:
        def replace() -> DocumentVersion:
            response = self._writer.replace_user(
                document_id=record.username.value,
                document=user_to_document(record),
                expected=expected_version,
            )
            return _version_of(as_object(response))

        return self._guarded("users.update", replace)

    def get_credential(self, credential_id: CredentialId) -> CredentialRecord | None:
        def get() -> CredentialRecord | None:
            response = self._fetch_document(self._sessions_index, credential_id.value)
            return None if response is None else credential_from_document(response.get("_source"))

        return self._guarded("credentials.get", get)

    def list_api_tokens(
        self, username: Username, *, auth_version: str, now: datetime
    ) -> tuple[StoredCredential, ...]:
        body = {
            "query": {
                "bool": {
                    "filter": [
                        {"term": {"kind": CredentialKind.API_TOKEN.value}},
                        {"term": {"username": username.value}},
                        {"term": {"auth_version": auth_version}},
                        {"range": {"expires_at": {"gt": format_instant(now)}}},
                    ]
                }
            },
            "sort": [{"created_at": "desc"}],
            "size": MAX_LISTED_TOKENS,
            "track_total_hits": True,
        }

        def search() -> tuple[StoredCredential, ...]:
            hits = self._search_all(self._sessions_index, body, max_total=MAX_LISTED_TOKENS)
            return tuple(_stored_credential_of(hit) for hit in hits)

        return self._guarded("credentials.list_api_tokens", search)

    def create_credential(self, credential_id: CredentialId, record: CredentialRecord) -> None:
        def create() -> None:
            self._writer.create_credential(
                document_id=credential_id.value,
                document=credential_to_document(record),
                refresh=record.kind is CredentialKind.API_TOKEN,
            )

        self._guarded("credentials.create", create)

    def delete_credential(self, credential_id: CredentialId, *, kind: CredentialKind) -> None:
        def delete() -> None:
            try:
                self._writer.delete_credential(
                    document_id=credential_id.value, refresh=kind is CredentialKind.API_TOKEN
                )
            except NotFoundError as error:
                if not _is_missing_on_delete(error):
                    raise

        self._guarded("credentials.delete", delete)

    def delete_expired_credentials(self, *, now: datetime) -> None:
        body = {"query": {"range": {"expires_at": {"lte": format_instant(now)}}}}

        def delete() -> None:
            response = as_object(self._writer.delete_credentials_by_query(body=body))
            if response.get("timed_out") is not False or response.get("failures") != []:
                raise DocumentShapeError("delete by query did not complete")

        self._guarded("credentials.delete_expired", delete)

    def _fetch_document(self, index: str, document_id: str) -> Mapping[str, object] | None:
        """文書がなければ `None`。索引がない 404 は、失敗として送出する。"""
        try:
            response = as_object(self._read_client.get(index=index, id=document_id))
        except NotFoundError as error:
            if _is_missing_document(error):
                return None
            raise
        if response.get("found") is not True:
            raise DocumentShapeError("found is not true")
        return response

    def _search_all(
        self, index: str, body: Mapping[str, object], *, max_total: int
    ) -> list[Mapping[str, object]]:
        response = as_object(self._read_client.search(index=index, body=body))
        # HTTP 200 の部分的な失敗を、全件の結果として使わない。
        if response.get("timed_out") is not False:
            raise DocumentShapeError("search timed out")
        if as_object(response.get("_shards")).get("failed") != 0:
            raise DocumentShapeError("search had failed shards")
        hits_section = as_object(response.get("hits"))
        total = as_object(hits_section.get("total"))
        hits = hits_section.get("hits")
        num_total = total.get("value")
        if not isinstance(hits, list) or not isinstance(num_total, int):
            raise DocumentShapeError("unexpected search response")
        if num_total > max_total or total.get("relation") != "eq":
            raise DocumentShapeError("too many documents to list")
        return [as_object(hit) for hit in hits]

    def _guarded[T](self, operation: str, call: Callable[[], T]) -> T:
        try:
            return call()
        except ConflictError:
            failure: Exception = DocumentConflictError("document conflict")
        except Exception as error:
            _log_failure(operation, error)
            failure = _failure_type_of(error)("auth store is unavailable")
        # `except` の外で送出し、接続先や ID を含みうる元の例外を連鎖させない。
        raise failure


def _failure_type_of(error: Exception) -> type[StoreUnavailableError]:
    if isinstance(error, UserDocumentShapeError):
        return InvalidUserDocumentError
    if isinstance(error, RequestError):
        return RejectedRequestError
    return StoreUnavailableError


def _listed_user_of(hit: Mapping[str, object]) -> StoredUser | None:
    """一覧の 1 件。組み込みの guest の文書が壊れていても、ほかの利用者の一覧は返す。"""
    try:
        return _stored_user_of(hit)
    except UserDocumentShapeError as error:
        if hit.get("_id") != GUEST_USERNAME:
            raise
        _log_failure("users.list", error)
        return None


def _stored_user_of(document: Mapping[str, object]) -> StoredUser:
    return StoredUser(
        record=user_from_document(document.get("_source")), version=_version_of(document)
    )


def _stored_credential_of(hit: Mapping[str, object]) -> StoredCredential:
    document_id = hit.get("_id")
    if not isinstance(document_id, str):
        raise DocumentShapeError("_id is not a string")
    try:
        credential_id = CredentialId(document_id)
    except ValueError:
        raise DocumentShapeError("_id is not a credential id") from None
    return StoredCredential(credential_id, credential_from_document(hit.get("_source")))


def _version_of(document: Mapping[str, object]) -> DocumentVersion:
    seq_no = document.get("_seq_no")
    primary_term = document.get("_primary_term")
    if not isinstance(seq_no, int) or not isinstance(primary_term, int):
        raise DocumentShapeError("version is missing")
    return DocumentVersion(seq_no, primary_term)


def _is_missing_document(error: NotFoundError) -> bool:
    info = error.info
    return isinstance(info, Mapping) and info.get("found") is False and "error" not in info


def _is_missing_on_delete(error: NotFoundError) -> bool:
    info = error.info
    return isinstance(info, Mapping) and info.get("result") == "not_found"


def _log_failure(operation: str, error: Exception) -> None:
    """固定の項目だけを出す。`str(error)` は、接続先や ID を含みうるので出さない。"""
    if isinstance(error, DocumentShapeError):
        # メッセージは固定文(値を含まない)。
        logger.error("auth store data is invalid: operation=%s reason=%s", operation, error)
    elif isinstance(error, NotFoundError) and error.error == _INDEX_NOT_FOUND:
        logger.error("auth store index is missing: operation=%s", operation)
    elif isinstance(error, RequestError):
        # 400 は、実装とスキーマの不一致を示すことが多い。
        logger.error(
            "auth store request was rejected: operation=%s error_type=%s", operation, error.error
        )
    else:
        status = error.status_code if isinstance(error, TransportError) else "n/a"
        logger.warning(
            "auth store request failed: operation=%s error=%s status=%s",
            operation,
            type(error).__name__,
            status,
        )
