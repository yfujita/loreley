"""AU-05〜08(API トークンと `verify`。認証・認可設計書 6 章)。"""

from collections.abc import Callable

import pytest

from loreley_api.common.access import Role
from tests.auth.conftest import SEARCH_PROBE, AuthWorld

TOKENS = "/api/auth/v1/tokens"
VERIFY = "/api/auth/v1/verify"


def error_of(response) -> dict:
    return response.json()["error"]


def violations_of(response) -> list[tuple[str, str]]:
    assert response.status_code == 400
    return [(item["field"], item["reason"]) for item in error_of(response)["details"]["errors"]]


@pytest.fixture
def tanaka(world: AuthWorld) -> AuthWorld:
    world.add_user("tanaka")
    return world


def signed_in_client(world: AuthWorld, username: str = "tanaka"):
    client = world.client()
    client.headers["Cookie"] = f"{world.cookie_name}={world.session_of(username)}"
    return client


def issue(client, *, name: str = "Claude Code", expires_in_days: int = 90):
    return client.post(TOKENS, json={"name": name, "expires_in_days": expires_in_days})


def test_an_issued_token_is_shown_once_listed_and_usable_for_search(tanaka: AuthWorld) -> None:
    client = signed_in_client(tanaka)

    issued = issue(client)
    listed = client.get(TOKENS)

    assert issued.status_code == 201
    body = issued.json()
    assert body["token"].startswith("lrly_")
    assert body["created_at"] == "2026-11-24T00:00:00.000Z"
    assert body["expires_at"] == "2027-02-22T00:00:00.000Z"
    item = {key: body[key] for key in ("token_id", "name", "created_at", "expires_at")}
    assert listed.json() == {"items": [item]}
    search = tanaka.client().get(SEARCH_PROBE, headers={"Authorization": f"Bearer {body['token']}"})
    assert search.status_code == 200


def test_a_revoked_token_stops_working_at_the_next_request(tanaka: AuthWorld) -> None:
    client = signed_in_client(tanaka)
    body = issue(client).json()

    response = client.delete(f"{TOKENS}/{body['token_id']}")

    assert response.status_code == 204
    assert client.get(TOKENS).json() == {"items": []}
    headers = {"Authorization": f"Bearer {body['token']}"}
    assert tanaka.client().get(SEARCH_PROBE, headers=headers).status_code == 401


def test_the_token_of_another_user_is_not_found(tanaka: AuthWorld) -> None:
    tanaka.add_user("suzuki")
    token_id = issue(signed_in_client(tanaka)).json()["token_id"]

    response = signed_in_client(tanaka, "suzuki").delete(f"{TOKENS}/{token_id}")

    assert (response.status_code, error_of(response)["code"]) == (404, "token_not_found")


def test_the_twenty_first_token_is_409(tanaka: AuthWorld) -> None:
    client = signed_in_client(tanaka)
    for number in range(20):
        assert issue(client, name=f"token-{number}").status_code == 201

    response = issue(client)

    assert (response.status_code, error_of(response)["code"]) == (409, "token_limit_reached")


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({}, [("name", "required"), ("expires_in_days", "required")]),
        (
            {"name": 1, "expires_in_days": "90"},
            [("name", "type"), ("expires_in_days", "type")],
        ),
        ({"name": "a", "expires_in_days": True}, [("expires_in_days", "type")]),
        ({"name": "", "expires_in_days": 0}, [("name", "range"), ("expires_in_days", "range")]),
        (
            {"name": "a" * 101, "expires_in_days": 366},
            [("name", "range"), ("expires_in_days", "range")],
        ),
        ({"name": "a\nb", "expires_in_days": 1}, [("name", "format")]),
    ],
)
def test_the_token_request_violations(
    tanaka: AuthWorld, body: dict[str, object], expected: list[tuple[str, str]]
) -> None:
    assert violations_of(signed_in_client(tanaka).post(TOKENS, json=body)) == expected


@pytest.mark.parametrize(("name", "days"), [("a", 1), ("a" * 100, 365)])
def test_the_token_request_limits_are_accepted(tanaka: AuthWorld, name: str, days: int) -> None:
    response = issue(signed_in_client(tanaka), name=name, expires_in_days=days)

    assert response.status_code == 201


def test_a_token_id_that_is_not_a_uuid_is_a_format_violation(tanaka: AuthWorld) -> None:
    response = signed_in_client(tanaka).delete(f"{TOKENS}/abc")

    assert violations_of(response) == [("token_id", "format")]


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", TOKENS), ("POST", TOKENS), ("DELETE", f"{TOKENS}/abc")],
)
def test_the_token_endpoints_need_a_session_with_a_changed_password(
    world: AuthWorld, method: str, path: str
) -> None:
    world.add_user("tanaka", password_change_required=True)

    anonymous = world.client().request(method, path)
    pending = signed_in_client(world).request(method, path)

    assert anonymous.status_code == 401
    assert (pending.status_code, error_of(pending)["code"]) == (403, "password_change_required")


# --- verify(nginx の `auth_request` 用) ---


@pytest.mark.parametrize(
    ("role", "view", "status"),
    [
        (Role.USER, "user", 204),
        (Role.USER, "admin", 403),
        (Role.ADMIN, "user", 204),
        (Role.ADMIN, "admin", 204),
    ],
)
def test_verify_answers_by_the_role(world: AuthWorld, role: Role, view: str, status: int) -> None:
    world.add_user("tanaka", role=role)

    response = signed_in_client(world).get(VERIFY, params={"view": view})

    assert response.status_code == status


@pytest.mark.parametrize("view", ["user", "admin"])
def test_verify_is_401_for_no_session_and_for_a_pending_password_change(
    world: AuthWorld, view: str
) -> None:
    world.add_user("admin", role=Role.ADMIN, password_change_required=True)

    anonymous = world.client().get(VERIFY, params={"view": view})
    pending = signed_in_client(world, "admin").get(VERIFY, params={"view": view})

    assert (anonymous.status_code, pending.status_code) == (401, 401)


def test_verify_is_503_when_the_store_fails(tanaka: AuthWorld) -> None:
    client = signed_in_client(tanaka)
    tanaka.store.failing.add("*")

    assert client.get(VERIFY, params={"view": "user"}).status_code == 503


def test_verify_is_503_until_the_initial_setup_is_complete(
    make_world: Callable[..., AuthWorld],
) -> None:
    world = make_world(is_setup_complete=False)

    assert world.client().get(VERIFY, params={"view": "user"}).status_code == 503


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({}, [("view", "required")]),
        ({"view": "root"}, [("view", "unsupported")]),
        ({"view": "user", "x": "1"}, [("x", "unknown_field")]),
    ],
)
def test_the_verify_query_violations(
    tanaka: AuthWorld, query: dict[str, str], expected: list[tuple[str, str]]
) -> None:
    assert violations_of(signed_in_client(tanaka).get(VERIFY, params=query)) == expected
