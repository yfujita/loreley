"""AIT-75: 認証の保存内容・失効・Bearer と Admin API(認証・認可設計書 4〜7 章・3.3)。

目的:
    実 `api` → 実 OpenSearch の上で、(1) 2 つの索引に生のパスワードとトークンが残らないこと、(2) 失効が
    refresh を待たずに次の要求で効くこと、(3) Admin API が Bearer を受けないこと、(4) 同じ ID で登録し直した
    データソースに、削除前の権限が戻らないことを確かめる。
    OpenSearch の実際の反映(refresh)と、実 Crawler による削除は、単体テストでは確認できない。

扱うシナリオ: AIT-75
"""

import json
from datetime import UTC, datetime, timedelta

from auth_support import (
    ADMIN_PASSWORD,
    AUTH_API_PREFIX,
    SESSIONS_INDEX,
    TEMPORARY_PASSWORD,
    USER_PASSWORD,
    USERS_INDEX,
    AdminSignIn,
    AuthIndices,
    UserAdmin,
    UserSession,
    bearer_headers,
    change_password,
    cookie_headers,
    credential_id_of,
    fetch,
    fetch_me,
    login,
    selected_sources,
    sign_in,
)
from support import (
    ADMIN_API_PREFIX,
    SEARCH_API_PREFIX,
    SOURCES_INDEX,
    AdminApi,
    OpenSearchProbe,
    SourceDirectory,
    expect_error,
    expect_json,
    format_instant,
    register_source,
    wait_for_job_terminal,
    wait_for_lock_released,
)

SEARCH_SOURCES_PATH = f"{SEARCH_API_PREFIX}/sources"
ADMIN_SOURCES_PATH = f"{ADMIN_API_PREFIX}/sources"
TOKENS_PATH = f"{AUTH_API_PREFIX}/tokens"
RELAY_PATH = f"{ADMIN_API_PREFIX}/opensearch/request"
USER_KEYS = {
    "username",
    "role",
    "enabled",
    "password_change_required",
    "source_access",
    "created_at",
    "updated_at",
    "version",
    "is_guest",
    "needs_public_approval",
}
MAX_API_TOKENS = 20


def assert_session_revoked(session: UserSession) -> None:
    expect_error(fetch_me(session.headers), 401, "unauthenticated")
    expect_error(fetch(SEARCH_SOURCES_PATH, session.headers), 401, "unauthenticated")


def assert_api_token_revoked(token: str) -> None:
    expect_error(fetch(SEARCH_SOURCES_PATH, bearer_headers(token)), 401, "unauthenticated")


def assert_api_token_usable(token: str) -> None:
    expect_json(fetch(SEARCH_SOURCES_PATH, bearer_headers(token)), 200)


def listed_source_ids(user: UserSession) -> list[str]:
    body = expect_json(user.get(SEARCH_SOURCES_PATH), 200)
    return [item["source_id"] for item in body["items"]]


def past_instant() -> str:
    """過去の日時。テストを実行するホストと、コンテナの時計のずれに左右されない幅をとる。"""
    return format_instant(datetime.now(UTC) - timedelta(days=1))


# --- 保存内容 ---


def test_the_two_indices_hold_no_raw_password_or_token(
    admin_sign_in: AdminSignIn, user_admin: UserAdmin, auth_indices: AuthIndices
) -> None:
    user = user_admin.create_signed_in()
    api_token = user.issue_api_token()

    users = auth_indices.documents(USERS_INDEX)
    sessions = auth_indices.documents(SESSIONS_INDEX)

    stored = json.dumps([users, sessions])
    secrets = (
        ADMIN_PASSWORD,
        TEMPORARY_PASSWORD,
        USER_PASSWORD,
        admin_sign_in.session.token,
        user.token,
        api_token.token,
    )
    for secret in secrets:
        assert secret not in stored
    assert users[user.username]["password_hash"].startswith("$argon2id$")
    assert sessions[credential_id_of(user.token)]["kind"] == "session"
    assert sessions[credential_id_of(api_token.token)]["kind"] == "api_token"


def test_only_an_admin_can_read_the_two_indices_through_the_relay(
    api: AdminApi, user_admin: UserAdmin
) -> None:
    user = user_admin.create_signed_in()

    for index in (USERS_INDEX, SESSIONS_INDEX):
        request = {"method": "GET", "path": f"/{index}/_search"}

        relayed = expect_json(api.opensearch_request(request), 200)

        assert relayed["status"] == 200, relayed
        expect_error(user.post(RELAY_PATH, request), 403, "forbidden")


def test_user_management_responses_have_no_password_hash(
    admin_sign_in: AdminSignIn, user_admin: UserAdmin
) -> None:
    username = user_admin.create()["username"]

    listing = admin_sign_in.session.get(f"{ADMIN_API_PREFIX}/users")

    for item in expect_json(listing, 200)["items"]:
        assert set(item) == USER_KEYS
    assert set(user_admin.get(username)) == USER_KEYS
    assert "argon2" not in listing.text


# --- Bearer と Admin API ---


def test_the_admin_api_does_not_accept_bearer_tokens(admin_sign_in: AdminSignIn) -> None:
    admin = admin_sign_in.session
    api_token = admin.issue_api_token()
    try:
        for token in (admin.token, api_token.token):
            response = fetch(ADMIN_SOURCES_PATH, bearer_headers(token))

            expect_error(response, 401, "unauthenticated")
        # Search API が Bearer で受けるのは API トークンと代理トークンだけ(v0.3 5.3)。
        assert_api_token_usable(api_token.token)
        search = fetch(SEARCH_SOURCES_PATH, bearer_headers(admin.token))
        expect_error(search, 401, "unauthenticated")
        # API トークンは、Cookie に載せても使えない。
        for path in (ADMIN_SOURCES_PATH, f"{AUTH_API_PREFIX}/me", SEARCH_SOURCES_PATH):
            response = fetch(path, cookie_headers(api_token.token))

            expect_error(response, 401, "unauthenticated")
    finally:
        assert admin.delete(f"{TOKENS_PATH}/{api_token.token_id}").status_code == 204


# --- 失効(5.7) ---


def test_logout_revokes_the_session_at_once(user_admin: UserAdmin) -> None:
    user = user_admin.create_signed_in()

    response = user.post(f"{AUTH_API_PREFIX}/logout")

    assert response.status_code == 204
    assert_session_revoked(user)


def test_changing_the_own_password_revokes_other_sessions_and_api_tokens(
    user_admin: UserAdmin,
) -> None:
    user = user_admin.create_signed_in()
    other_session = sign_in(user.username, user.password)
    api_token = user.issue_api_token()

    new_token = change_password(user.token, user.password, "loreley-it-changed-password")

    assert_session_revoked(user)
    assert_session_revoked(other_session)
    assert_api_token_revoked(api_token.token)
    expect_json(fetch_me(cookie_headers(new_token)), 200)


def test_a_password_reset_by_an_admin_revokes_every_credential(user_admin: UserAdmin) -> None:
    user = user_admin.create_signed_in()
    api_token = user.issue_api_token()

    user_admin.reset_password(user.username)

    assert_session_revoked(user)
    assert_api_token_revoked(api_token.token)
    signed_in = expect_json(login(user.username, TEMPORARY_PASSWORD), 200)
    assert signed_in["password_change_required"] is True


def test_disabling_a_user_revokes_every_credential_for_good(user_admin: UserAdmin) -> None:
    user = user_admin.create_signed_in()
    api_token = user.issue_api_token()

    user_admin.update(user.username, enabled=False)

    assert_session_revoked(user)
    assert_api_token_revoked(api_token.token)
    expect_error(login(user.username, user.password), 401, "invalid_credentials")

    user_admin.update(user.username, enabled=True)

    assert_session_revoked(user)
    assert_api_token_revoked(api_token.token)
    expect_json(login(user.username, user.password), 200)


def test_a_role_change_applies_to_the_next_request(user_admin: UserAdmin) -> None:
    user = user_admin.create_signed_in()
    expect_error(fetch(ADMIN_SOURCES_PATH, user.headers), 403, "forbidden")

    user_admin.update(user.username, role="admin")

    expect_json(fetch(ADMIN_SOURCES_PATH, user.headers), 200)

    user_admin.update(user.username, role="user")

    expect_error(fetch(ADMIN_SOURCES_PATH, user.headers), 403, "forbidden")


def test_deleting_an_api_token_revokes_it(user_admin: UserAdmin) -> None:
    user = user_admin.create_signed_in()
    api_token = user.issue_api_token()
    assert_api_token_usable(api_token.token)

    response = user.delete(f"{TOKENS_PATH}/{api_token.token_id}")

    assert response.status_code == 204
    assert_api_token_revoked(api_token.token)


def test_an_expired_credential_is_refused_while_its_document_remains(
    user_admin: UserAdmin, auth_indices: AuthIndices
) -> None:
    user = user_admin.create_signed_in()
    api_token = user.issue_api_token()
    past = past_instant()

    for token in (user.token, api_token.token):
        auth_indices.set_fields(SESSIONS_INDEX, credential_id_of(token), {"expires_at": past})

    assert_session_revoked(user)
    assert_api_token_revoked(api_token.token)
    # 掃除(10 分ごと)を待たずに拒否している。
    assert auth_indices.get(SESSIONS_INDEX, credential_id_of(user.token)) is not None


def test_tokens_that_no_longer_work_are_not_listed_nor_counted(
    user_admin: UserAdmin, auth_indices: AuthIndices
) -> None:
    user = user_admin.create_signed_in()
    tokens = [user.issue_api_token(name=f"it-{number}") for number in range(MAX_API_TOKENS)]
    over_limit = {"name": "one-too-many", "expires_in_days": 1}
    expect_error(user.post(TOKENS_PATH, over_limit), 409, "token_limit_reached")

    expired, outdated = tokens[0], tokens[1]
    past = past_instant()
    auth_indices.set_fields(SESSIONS_INDEX, credential_id_of(expired.token), {"expires_at": past})
    auth_indices.set_fields(
        SESSIONS_INDEX, credential_id_of(outdated.token), {"auth_version": "0" * 32}
    )

    listed = expect_json(user.get(TOKENS_PATH), 200)["items"]

    listed_ids = {item["token_id"] for item in listed}
    assert listed_ids == {token.token_id for token in tokens[2:]}
    for _ in range(2):
        user.issue_api_token()
    expect_error(user.post(TOKENS_PATH, over_limit), 409, "token_limit_reached")


# --- データソースの再登録(3.3) ---


def test_registering_a_deleted_source_again_does_not_restore_permissions(
    api: AdminApi,
    opensearch: OpenSearchProbe,
    user_admin: UserAdmin,
    source_directory: SourceDirectory,
) -> None:
    source_id = source_directory.source_id
    register_source(api, source_directory)
    # SEP-03 の一覧は検索なので、登録の直後は refresh するまで出ない。
    opensearch.refresh(SOURCES_INDEX)
    user = user_admin.create_signed_in(source_access=selected_sources([source_id]))
    assert listed_source_ids(user) == [source_id]
    accepted = expect_json(api.start_source_delete(source_id), 202)
    assert wait_for_job_terminal(api, accepted["job_id"])["status"] == "succeeded"
    wait_for_lock_released(opensearch, source_id)

    register_source(api, source_directory)
    opensearch.refresh(SOURCES_INDEX)

    assert listed_source_ids(user) == []
    assert user_admin.get(user.username)["source_access"] == selected_sources([])
    # 保存し直すと、新しい登録に付与される。
    user_admin.update(user.username, source_access=selected_sources([source_id]))
    assert listed_source_ids(user) == [source_id]
