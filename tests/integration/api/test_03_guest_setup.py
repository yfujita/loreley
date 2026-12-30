"""AIT-03: 組み込みの guest の初期化(認証・認可設計書 v0.2 4.1・8.1)。

目的:
    実 `api` → 実 OpenSearch の上で、(1) ローカル構成の新規セットアップで guest が有効になる(guest の
    作成が利用者の索引への最初の書き込みで `_seq_no` が 0 になる)こと、(2) 管理者の設定が再起動で
    上書きされないこと、(3) guest の項目がない版の索引には `opensearch-init` が項目を足し、guest が無効で
    作られることを確かめる。`_seq_no` の振り方とマッピングの追加は、単体テストでは確認できない。

扱うシナリオ: AIT-03
"""

import json
import uuid

import pytest

from auth_support import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    GUEST_MARK_HEADER,
    GUEST_USERNAME,
    USERS_INDEX,
    AdminSignIn,
    AuthIndices,
    UserAdmin,
    Visitor,
    login_after_setup,
    schema_of,
    selected_sources,
)
from support import (
    SEARCH_API_PREFIX,
    ComposeControl,
    SyntheticDocument,
    SyntheticDocumentWriter,
    expect_error,
    expect_json,
    observed,
)

GUEST_FIELDS = ("builtin", "guest_public_allowed")
SOURCES_PATH = f"{SEARCH_API_PREFIX}/sources"


def test_a_new_local_installation_lets_a_visitor_search_every_source(
    admin_sign_in: AdminSignIn,
    auth_indices: AuthIndices,
    synthetic_documents: SyntheticDocumentWriter,
) -> None:
    if admin_sign_in.initial_state is None:
        pytest.skip("新規セットアップでないスタック(--keep の再実行)では観測できない")
    guest = auth_indices.get(USERS_INDEX, GUEST_USERNAME)
    assert guest is not None
    assert (guest["builtin"], guest["enabled"], guest["source_access_mode"]) == (
        GUEST_USERNAME,
        True,
        "all",
    )
    assert guest["guest_public_allowed"] is False
    # 作成が 0 番、有効にする更新が 1 番。
    seq_no = auth_indices.seq_no(USERS_INDEX, GUEST_USERNAME)
    observed("seq_no of the built-in guest after the setup", seq_no)
    assert seq_no == 1
    marker = f"guestprobe{uuid.uuid4().hex[:8]}"
    document = SyntheticDocument("guest.txt", "guest note", marker)

    with synthetic_documents.owned_source("guest") as source_id:
        (document_id,) = synthetic_documents.write(source_id, [document])

        response = Visitor().search([("q", marker)])

        body = expect_json(response, 200)
        assert [item["document_id"] for item in body["items"]] == [document_id]
        assert response.headers[GUEST_MARK_HEADER] == "1"


def test_a_restart_of_api_does_not_overwrite_the_guest_settings(
    user_admin: UserAdmin, auth_indices: AuthIndices, compose_control: ComposeControl
) -> None:
    with user_admin.configured_guest(enabled=False, source_access=selected_sources([])):
        before = auth_indices.get(USERS_INDEX, GUEST_USERNAME)

        with compose_control.stopped("api"):
            pass
        expect_json(login_after_setup(ADMIN_USERNAME, ADMIN_PASSWORD), 200)

        assert auth_indices.get(USERS_INDEX, GUEST_USERNAME) == before
        expect_error(Visitor().get(SOURCES_PATH), 401, "unauthenticated")


def test_an_index_of_the_previous_version_gets_the_fields_and_a_disabled_guest(
    admin_sign_in: AdminSignIn, auth_indices: AuthIndices, compose_control: ComposeControl
) -> None:
    """guest の項目がないマッピングと、`admin` だけがいる状態から更新する。"""
    saved = auth_indices.documents(USERS_INDEX)
    previous_schema = json.loads(schema_of("users.json").read_text())
    for field in GUEST_FIELDS:
        del previous_schema["mappings"]["properties"][field]
    try:
        with compose_control.stopped("api"):
            auth_indices.delete_index(USERS_INDEX)
            auth_indices.create_index(USERS_INDEX, previous_schema)
            for username, source in saved.items():
                if username != GUEST_USERNAME:
                    auth_indices.put(USERS_INDEX, username, source)
            compose_control.run_opensearch_init()
        expect_json(login_after_setup(ADMIN_USERNAME, ADMIN_PASSWORD), 200)

        assert set(GUEST_FIELDS) <= set(auth_indices.mapping_properties(USERS_INDEX))
        guest = auth_indices.get(USERS_INDEX, GUEST_USERNAME)
        assert guest is not None
        assert (guest["builtin"], guest["enabled"]) == (GUEST_USERNAME, False)
        assert (guest["source_access_mode"], guest["source_grants"]) == ("selected", [])
        expect_error(Visitor().get(SOURCES_PATH), 401, "unauthenticated")
    finally:
        auth_indices.restore(USERS_INDEX, "users.json", saved)

    expect_json(Visitor().get(SOURCES_PATH), 200)
