"""EP-16〜20: ユーザー管理。`client` は `admin`(名前は `admin`)として呼ぶ。"""

import dataclasses
from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.common.access import AllSources, GrantedSourceAccess, GrantedSources, Role
from loreley_api.common.concurrency import (
    CATEGORY_AUTH,
    CATEGORY_OPENSEARCH,
    CATEGORY_PASSWORD_HASH,
)
from loreley_api.common.identifiers import Username
from loreley_api.common.results import Failed
from loreley_api.common.timestamps import format_instant
from loreley_api.identity.users import new_user_record
from loreley_api.infrastructure.auth_store import UserRecord
from tests.admin.factories import ADMIN_PREFIX, SENTINEL, errors_of
from tests.fakes.clock import DEFAULT_NOW
from tests.fakes.guests import GUEST, guest_record
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.in_memory_readers import STORE_UNAVAILABLE, InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.fakes.principals import granted

USERS = f"{ADMIN_PREFIX}/users"
PASSWORD = "temporary-password"
# 形は正しい `version`(保存された利用者の版とは関係ない)。
WELL_FORMED_VERSION = f"1.1.{'0' * 64}"


def put_user(
    store: InMemoryAuthStore,
    username: str,
    *,
    role: Role = Role.USER,
    source_access: GrantedSourceAccess | None = None,
) -> UserRecord:
    record = new_user_record(
        Username(username),
        password_hash="hashed:stored-password",
        role=role,
        source_access=source_access or granted(),
        now=DEFAULT_NOW,
    )
    return store.put_user(record).record


def stored(store: InMemoryAuthStore, username: str) -> UserRecord:
    return store.users[Username(username)].record


def version_of(client: TestClient, username: str) -> str:
    return client.get(f"{USERS}/{username}").json()["version"]


def access(mode: str = "selected", *source_ids: str) -> dict[str, Any]:
    return {"mode": mode, "source_ids": list(source_ids)}


def create_body(**overrides: Any) -> dict[str, Any]:
    return {
        "username": "tanaka",
        "password": PASSWORD,
        "role": "user",
        "source_access": access(),
        **overrides,
    }


def update_body(client: TestClient, username: str, **overrides: Any) -> dict[str, Any]:
    return {
        "role": "user",
        "enabled": True,
        "source_access": access(),
        "version": version_of(client, username),
        **overrides,
    }


def error_code(response: Any) -> str:
    return response.json()["error"]["code"]


def violations_of(response: Any) -> set[tuple[str, str]]:
    return {(error["field"], error["reason"]) for error in errors_of(response)}


# --- EP-16・18: 参照 ---


def test_the_list_has_every_user_in_username_order_without_secrets(
    client: TestClient, auth_store: InMemoryAuthStore, readers: InMemoryReaders
) -> None:
    readers.put_source("a")
    readers.put_source("b")
    put_user(auth_store, "tanaka", source_access=granted("b", "a"))
    put_user(auth_store, "admin", role=Role.ADMIN, source_access=AllSources())

    response = client.get(USERS)

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["username"] for item in items] == ["admin", "tanaka"]
    assert items[1] == {
        "username": "tanaka",
        "role": "user",
        "enabled": True,
        "password_change_required": True,
        "is_guest": False,
        "needs_public_approval": False,
        "source_access": {"mode": "selected", "source_ids": ["a", "b"]},
        "created_at": format_instant(DEFAULT_NOW),
        "updated_at": format_instant(DEFAULT_NOW),
        "version": version_of(client, "tanaka"),
    }
    assert items[0]["source_access"] == {"mode": "all", "source_ids": []}
    assert "hashed:" not in response.text
    assert stored(auth_store, "tanaka").auth_version not in response.text


def test_one_user_is_returned(client: TestClient, auth_store: InMemoryAuthStore) -> None:
    put_user(auth_store, "tanaka")

    response = client.get(f"{USERS}/tanaka")

    assert response.status_code == 200
    assert response.json()["username"] == "tanaka"


def test_a_missing_user_is_404(client: TestClient) -> None:
    response = client.get(f"{USERS}/nobody")

    assert response.status_code == 404
    assert error_code(response) == "user_not_found"


@pytest.mark.parametrize(("method", "suffix"), [("get", ""), ("put", ""), ("put", "/password")])
@pytest.mark.parametrize("username", ["Tanaka", "-a", "a" * 65, "a%20b"])
def test_a_malformed_username_in_the_path_is_rejected_without_reading(
    client: TestClient, auth_store: InMemoryAuthStore, method: str, suffix: str, username: str
) -> None:
    response = client.request(method, f"{USERS}/{username}{suffix}", json={})

    assert violations_of(response) == {("username", "format")}
    assert auth_store.calls == []


@pytest.mark.parametrize("path", ["", "/tanaka"])
def test_an_unknown_query_is_rejected(client: TestClient, path: str) -> None:
    response = client.get(f"{USERS}{path}?page=1")

    assert violations_of(response) == {("page", "unknown_field")}


# --- 閲覧権限と `registration_id` ---


@pytest.mark.parametrize("path", ["", "/tanaka"])
def test_only_the_permissions_matching_the_current_registration_are_returned(
    client: TestClient, auth_store: InMemoryAuthStore, readers: InMemoryReaders, path: str
) -> None:
    readers.put_source("current", registration_id="r1")
    readers.put_source("recreated", registration_id="r2")
    put_user(
        auth_store,
        "tanaka",
        source_access=granted("current", "recreated", "gone", registration_id="r1"),
    )

    body = client.get(f"{USERS}{path}").json()

    user = body["items"][0] if path == "" else body
    assert user["source_access"] == {"mode": "selected", "source_ids": ["current"]}


def test_a_saved_permission_is_bound_to_the_current_registration_id(
    client: TestClient, auth_store: InMemoryAuthStore, readers: InMemoryReaders
) -> None:
    readers.put_source("docs", registration_id="r1")
    readers.put_source("legacy")

    response = client.post(
        USERS, json=create_body(source_access=access("selected", "docs", "legacy"))
    )

    assert response.status_code == 201
    saved = stored(auth_store, "tanaka").source_access
    assert isinstance(saved, GrantedSources)
    assert {(grant.source_id, grant.registration_id) for grant in saved.grants} == {
        ("docs", "r1"),
        ("legacy", ""),
    }


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "", None),
        ("get", "/tanaka", None),
        ("put", "/tanaka/password", {"password": PASSWORD}),
    ],
)
def test_a_failure_to_read_the_registrations_of_a_response_is_503(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    readers: InMemoryReaders,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    put_user(auth_store, "tanaka", source_access=granted("docs"))
    readers.fail_document(
        "sources.get_registrations", "docs", Failed("unavailable", "store", "ConnectionError")
    )

    response = client.request(method, f"{USERS}{path}", json=body)

    assert response.status_code == 503
    assert error_code(response) == "unavailable"
    assert "update_user" not in auth_store.calls


# --- EP-17: 登録 ---


def test_a_user_is_created_as_requiring_a_password_change(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    readers: InMemoryReaders,
    inline_runner: InlineRunner,
) -> None:
    readers.put_source("hr-docs")

    response = client.post(USERS, json=create_body(source_access=access("selected", "hr-docs")))

    assert response.status_code == 201
    created = response.json()
    assert created["password_change_required"] is True
    assert created["enabled"] is True
    assert created["source_access"] == {"mode": "selected", "source_ids": ["hr-docs"]}
    assert PASSWORD not in response.text
    assert stored(auth_store, "tanaka").password_hash == f"hashed:{PASSWORD}"
    assert inline_runner.categories == [CATEGORY_OPENSEARCH, CATEGORY_PASSWORD_HASH]


def test_an_admin_with_all_sources_is_created(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    response = client.post(USERS, json=create_body(role="admin", source_access=access("all")))

    assert response.status_code == 201
    assert stored(auth_store, "tanaka").role is Role.ADMIN
    assert stored(auth_store, "tanaka").source_access == AllSources()


def test_a_taken_username_is_409(client: TestClient, auth_store: InMemoryAuthStore) -> None:
    put_user(auth_store, "tanaka")

    response = client.post(USERS, json=create_body())

    assert response.status_code == 409
    assert error_code(response) == "username_taken"
    assert stored(auth_store, "tanaka").password_hash == "hashed:stored-password"


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"username": "Tanaka"}, ("username", "format")),
        ({"username": "a/b"}, ("username", "format")),
        ({"username": "new"}, ("username", "unsupported")),
        ({"password": "short"}, ("password", "range")),
        ({"password": "x" * 129}, ("password", "range")),
        ({"password": "temporary\npassword"}, ("password", "format")),
        ({"username": "tanaka-tanaka", "password": "tanaka-tanaka"}, ("password", "unsupported")),
        ({"role": "root"}, ("role", "unsupported")),
        ({"source_access": access("some")}, ("source_access.mode", "unsupported")),
        ({"source_access": access("all", "docs")}, ("source_access.source_ids", "exclusive")),
        (
            {"source_access": access("selected", *(f"s{n}" for n in range(1_001)))},
            ("source_access.source_ids", "range"),
        ),
        (
            {"source_access": access("selected", "../x")},
            ("source_access.source_ids[0]", "format"),
        ),
        (
            {"source_access": access("selected", "docs", "docs")},
            ("source_access.source_ids[1]", "unsupported"),
        ),
        (
            {"source_access": access("selected", "no-such-source")},
            ("source_access.source_ids[0]", "unsupported"),
        ),
    ],
)
def test_an_invalid_value_is_rejected_without_writing(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    readers: InMemoryReaders,
    overrides: dict[str, Any],
    expected: tuple[str, str],
) -> None:
    readers.put_source("docs")

    response = client.post(USERS, json=create_body(**overrides))

    assert violations_of(response) == {expected}
    assert auth_store.calls == []


def test_all_the_violations_are_returned_without_the_values(client: TestClient) -> None:
    body = create_body(
        username=SENTINEL,
        password="short",
        role=SENTINEL,
        source_access=access(SENTINEL, f"{SENTINEL}/"),
    )

    response = client.post(USERS, json=body)

    assert violations_of(response) == {
        ("username", "format"),
        ("password", "range"),
        ("role", "unsupported"),
        ("source_access.mode", "unsupported"),
        ("source_access.source_ids[0]", "format"),
    }
    assert SENTINEL not in response.text


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (
            {},
            {
                ("username", "required"),
                ("password", "required"),
                ("role", "required"),
                ("source_access", "required"),
            },
        ),
        (create_body(role=1), {("role", "type")}),
        (create_body(extra=True), {("extra", "unknown_field")}),
        (
            create_body(source_access={"mode": "all"}),
            {("source_access.source_ids", "required")},
        ),
        (
            create_body(source_access=access("selected", 1)),
            {("source_access.source_ids[0]", "type")},
        ),
    ],
)
def test_a_body_of_the_wrong_shape_is_rejected(
    client: TestClient, body: dict[str, Any], expected: set[tuple[str, str]]
) -> None:
    assert violations_of(client.post(USERS, json=body)) == expected


# --- EP-19: 更新 ---


def test_the_role_the_state_and_the_sources_are_replaced(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    readers: InMemoryReaders,
    inline_runner: InlineRunner,
) -> None:
    before = put_user(auth_store, "tanaka")
    readers.put_source("docs")
    body = update_body(
        client, "tanaka", role="admin", enabled=False, source_access=access("selected", "docs")
    )
    inline_runner.categories.clear()

    response = client.put(f"{USERS}/tanaka", json=body)

    assert response.status_code == 200
    assert inline_runner.categories == [CATEGORY_OPENSEARCH, CATEGORY_AUTH, CATEGORY_AUTH]
    assert response.json()["version"] == version_of(client, "tanaka")
    after = stored(auth_store, "tanaka")
    assert (after.role, after.enabled) == (Role.ADMIN, False)
    assert after.source_access == granted("docs")
    assert after.auth_version != before.auth_version


def test_an_old_version_is_a_conflict(client: TestClient, auth_store: InMemoryAuthStore) -> None:
    put_user(auth_store, "tanaka")
    body = update_body(client, "tanaka", role="admin")
    put_user(auth_store, "tanaka")

    response = client.put(f"{USERS}/tanaka", json=body)

    assert response.status_code == 409
    assert error_code(response) == "version_conflict"
    assert stored(auth_store, "tanaka").role is Role.USER


@pytest.mark.parametrize("change", [{"role": "user"}, {"enabled": False}])
def test_the_own_role_and_state_cannot_be_changed(
    client: TestClient, auth_store: InMemoryAuthStore, change: dict[str, Any]
) -> None:
    before = put_user(auth_store, "admin", role=Role.ADMIN, source_access=AllSources())
    body = update_body(
        client, "admin", **{"role": "admin", "source_access": access("all"), **change}
    )

    response = client.put(f"{USERS}/admin", json=body)

    assert response.status_code == 409
    assert error_code(response) == "cannot_modify_self"
    assert stored(auth_store, "admin") == before


def test_the_own_sources_can_be_changed(client: TestClient, auth_store: InMemoryAuthStore) -> None:
    put_user(auth_store, "admin", role=Role.ADMIN, source_access=AllSources())

    response = client.put(f"{USERS}/admin", json=update_body(client, "admin", role="admin"))

    assert response.status_code == 200
    assert stored(auth_store, "admin").source_access == granted()


def test_updating_a_missing_user_is_404(client: TestClient) -> None:
    body = {
        "role": "user",
        "enabled": True,
        "source_access": access(),
        "version": WELL_FORMED_VERSION,
    }

    response = client.put(f"{USERS}/nobody", json=body)

    assert response.status_code == 404
    assert error_code(response) == "user_not_found"


@pytest.mark.parametrize(
    "version",
    [
        "",
        "1",
        "1.1",
        "1.1.1",
        f"1.{'0' * 64}",
        f"-1.1.{'0' * 64}",
        f"1.1.{'0' * 63}",
        f"1.1.{'A' * 64}",
    ],
)
def test_a_malformed_version_is_rejected(
    client: TestClient, auth_store: InMemoryAuthStore, version: str
) -> None:
    put_user(auth_store, "tanaka")

    response = client.put(f"{USERS}/tanaka", json=update_body(client, "tanaka", version=version))

    assert violations_of(response) == {("version", "format")}


# --- EP-20: 仮パスワード ---


def test_the_temporary_password_requires_a_change_and_revokes_the_credentials(
    client: TestClient, auth_store: InMemoryAuthStore, inline_runner: InlineRunner
) -> None:
    record = put_user(auth_store, "tanaka")
    auth_store.put_user(dataclasses.replace(record, password_change_required=False))

    response = client.put(f"{USERS}/tanaka/password", json={"password": PASSWORD})

    assert response.status_code == 200
    assert response.json()["password_change_required"] is True
    assert PASSWORD not in response.text
    after = stored(auth_store, "tanaka")
    assert after.password_hash == f"hashed:{PASSWORD}"
    assert after.auth_version != record.auth_version
    assert inline_runner.categories == [CATEGORY_AUTH, CATEGORY_PASSWORD_HASH]
    assert response.json()["version"] == version_of(client, "tanaka")


def test_the_temporary_password_does_not_read_the_registrations_after_writing(
    client: TestClient, auth_store: InMemoryAuthStore, readers: InMemoryReaders
) -> None:
    readers.put_source("docs")
    put_user(auth_store, "tanaka", source_access=granted("docs"))
    auth_store.before_update.append(
        lambda: readers.behavior.inject("sources.get_registrations", STORE_UNAVAILABLE, times=None)
    )

    response = client.put(f"{USERS}/tanaka/password", json={"password": PASSWORD})

    assert response.status_code == 200
    assert response.json()["source_access"]["source_ids"] == ["docs"]


def test_the_own_password_cannot_be_set_here(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    put_user(auth_store, "admin", role=Role.ADMIN)

    response = client.put(f"{USERS}/admin/password", json={"password": PASSWORD})

    assert response.status_code == 409
    assert error_code(response) == "cannot_modify_self"


def test_setting_the_password_of_a_missing_user_is_404(client: TestClient) -> None:
    response = client.put(f"{USERS}/nobody/password", json={"password": PASSWORD})

    assert response.status_code == 404
    assert error_code(response) == "user_not_found"


@pytest.mark.parametrize(
    ("password", "reason"),
    [("short", "range"), ("temporary\tpassword", "format"), ("tanaka-tanaka", "unsupported")],
)
def test_an_invalid_temporary_password_is_rejected(
    client: TestClient, auth_store: InMemoryAuthStore, password: str, reason: str
) -> None:
    put_user(auth_store, "tanaka-tanaka")

    response = client.put(f"{USERS}/tanaka-tanaka/password", json={"password": password})

    assert violations_of(response) == {("password", reason)}
    assert auth_store.calls == []


# --- 保存先の失敗 ---


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "", None),
        ("post", "", create_body()),
        ("get", "/tanaka", None),
        (
            "put",
            "/tanaka",
            {
                "role": "user",
                "enabled": True,
                "source_access": access(),
                "version": WELL_FORMED_VERSION,
            },
        ),
        ("put", "/tanaka/password", {"password": PASSWORD}),
    ],
)
def test_a_store_failure_is_503(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    auth_store.failing.add("*")

    response = client.request(method, f"{USERS}{path}", json=body)

    assert response.status_code == 503
    assert error_code(response) == "unavailable"
    assert response.json()["error"]["retryable"] is True


def test_a_failure_to_check_the_sources_is_503(
    client: TestClient, auth_store: InMemoryAuthStore, readers: InMemoryReaders
) -> None:
    readers.fail_document(
        "sources.get_registrations", "docs", Failed("unavailable", "store", "ConnectionError")
    )

    response = client.post(USERS, json=create_body(source_access=access("selected", "docs")))

    assert response.status_code == 503
    assert error_code(response) == "unavailable"
    assert auth_store.calls == []


# --- 組み込みの guest(認証・認可設計書 v0.2 7 章)---


def test_the_guest_is_listed_and_shown_like_any_other_user(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    auth_store.put_user(guest_record(source_access=granted()))

    [listed] = client.get(USERS).json()["items"]
    shown = client.get(f"{USERS}/guest").json()

    assert listed == shown
    assert (shown["is_guest"], shown["enabled"], shown["needs_public_approval"]) == (
        True,
        True,
        False,
    )
    assert shown["source_access"] == {"mode": "selected", "source_ids": []}
    assert "password_hash" not in shown


def test_a_user_with_the_same_name_is_not_the_guest(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    put_user(auth_store, "guest")

    assert client.get(f"{USERS}/guest").json()["is_guest"] is False


def test_the_enabled_state_and_the_access_of_the_guest_are_updated(
    client: TestClient, auth_store: InMemoryAuthStore, readers: InMemoryReaders
) -> None:
    readers.put_source("docs", registration_id="r1")
    auth_store.put_user(guest_record())

    response = client.put(
        f"{USERS}/guest",
        json=update_body(client, "guest", enabled=False, source_access=access("selected", "docs")),
    )

    assert response.status_code == 200
    assert (response.json()["enabled"], response.json()["is_guest"]) == (False, True)
    assert response.json()["source_access"] == {"mode": "selected", "source_ids": ["docs"]}
    saved = stored(auth_store, "guest")
    assert saved.enabled is False
    assert saved.is_guest


def test_changing_the_role_of_the_guest_is_a_400(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    existing = auth_store.put_user(guest_record())

    response = client.put(f"{USERS}/guest", json=update_body(client, "guest", role="admin"))

    assert response.status_code == 400
    assert violations_of(response) == {("role", "unsupported")}
    assert auth_store.users[GUEST] == existing


def test_setting_a_password_of_the_guest_is_a_409(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    existing = auth_store.put_user(guest_record())

    response = client.put(f"{USERS}/guest/password", json={"password": PASSWORD})

    assert response.status_code == 409
    assert error_code(response) == "cannot_modify_guest"
    assert auth_store.users[GUEST] == existing


def test_the_name_of_the_guest_cannot_be_registered(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    response = client.post(USERS, json=create_body(username="guest"))

    assert violations_of(response) == {("username", "unsupported")}
    assert auth_store.users == {}


def test_a_broken_guest_is_left_out_of_the_list_and_is_503_by_name(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    put_user(auth_store, "tanaka")
    auth_store.put_user(guest_record())
    auth_store.broken_users.add(GUEST)

    listed = client.get(USERS)
    shown = client.get(f"{USERS}/guest")

    assert [user["username"] for user in listed.json()["items"]] == ["tanaka"]
    assert (shown.status_code, error_code(shown)) == (503, "unavailable")
