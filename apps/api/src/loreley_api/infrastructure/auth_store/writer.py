"""OpenSearch への書き込み。`api` で書き込みを行う唯一の場所。

呼んでよい API は `create`・`index`・`delete`・`delete_by_query`・`indices.refresh` で、索引は
利用者と資格情報の 2 つだけ(`tests/architecture` が検査する)。
"""

from collections.abc import Mapping

from opensearchpy import OpenSearch

from loreley_api.infrastructure.auth_store.ports import DocumentVersion


class AuthStoreWriter:
    """文書 ID は、呼び出し側が形を確かめた型から渡す(パスへの符号化は opensearch-py が行う)。"""

    def __init__(self, write_client: OpenSearch, *, users_index: str, sessions_index: str) -> None:
        self._write_client = write_client
        self._users_index = users_index
        self._sessions_index = sessions_index

    def create_user(self, *, document_id: str, document: Mapping[str, object]) -> object:
        # 利用者の一覧にすぐ出すため、書き込みは `refresh=true`。
        return self._write_client.create(
            index=self._users_index, id=document_id, body=document, refresh="true"
        )

    def replace_user(
        self, *, document_id: str, document: Mapping[str, object], expected: DocumentVersion
    ) -> object:
        return self._write_client.index(
            index=self._users_index,
            id=document_id,
            body=document,
            if_seq_no=expected.seq_no,
            if_primary_term=expected.primary_term,
            refresh="true",
        )

    def refresh_users(self) -> None:
        self._write_client.indices.refresh(index=self._users_index)

    def create_credential(
        self, *, document_id: str, document: Mapping[str, object], refresh: bool
    ) -> None:
        self._write_client.create(
            index=self._sessions_index,
            id=document_id,
            body=document,
            refresh="true" if refresh else "false",
        )

    def delete_credential(self, *, document_id: str, refresh: bool) -> None:
        self._write_client.delete(
            index=self._sessions_index,
            id=document_id,
            refresh="true" if refresh else "false",
        )

    def delete_credentials_by_query(self, *, body: Mapping[str, object]) -> object:
        # `proceed`: 掃除と同時のログアウトで版が衝突しても、残りを消す。
        return self._write_client.delete_by_query(
            index=self._sessions_index, body=body, conflicts="proceed"
        )
