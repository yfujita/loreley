"""Admin API と Search API の guard(認証・認可設計書 5.3〜5.5)。"""

import logging
from collections.abc import Callable

import pytest

from loreley_api.common.access import Role
from tests.auth.conftest import ADMIN_PROBE, PUBLIC_ORIGIN, SEARCH_PROBE, AuthWorld

WRITE_METHODS = ["POST", "PUT", "PATCH", "DELETE"]
BOTH_APIS = [ADMIN_PROBE, SEARCH_PROBE]


def code_of(response) -> str:
    return response.json()["error"]["code"]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def signed_in(world: AuthWorld) -> AuthWorld:
    world.add_user("admin", role=Role.ADMIN)
    world.add_user("tanaka")
    return world


# --- 通る要求 ---


@pytest.mark.parametrize("path", BOTH_APIS)
def test_an_admin_session_passes_and_the_handler_reads_the_principal(
    signed_in: AuthWorld, path: str
) -> None:
    session = signed_in.session_of("admin")

    response = signed_in.client().get(path, headers=signed_in.cookie(session))

    assert response.status_code == 200
    assert response.json() == {"username": "admin", "role": "admin"}


def test_a_user_can_search_but_cannot_use_the_admin_api(
    signed_in: AuthWorld, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    cookie = signed_in.cookie(signed_in.session_of("tanaka"))
    client = signed_in.client()

    assert client.get(SEARCH_PROBE, headers=cookie).status_code == 200
    refused = client.get(ADMIN_PROBE, headers=cookie)

    assert (refused.status_code, code_of(refused)) == (403, "forbidden")
    assert "access denied: code=forbidden username=tanaka" in caplog.messages


@pytest.mark.parametrize("issue", [AuthWorld.session_of, AuthWorld.api_token_of])
def test_the_search_api_accepts_a_session_and_an_api_token_as_bearer(
    signed_in: AuthWorld, issue: Callable[[AuthWorld, str], str]
) -> None:
    token = issue(signed_in, "tanaka")

    response = signed_in.client().get(SEARCH_PROBE, headers=bearer(token))

    assert response.json() == {"username": "tanaka", "role": "user"}


@pytest.mark.parametrize("method", WRITE_METHODS)
def test_a_bearer_request_to_the_search_api_needs_no_origin(
    signed_in: AuthWorld, method: str
) -> None:
    token = signed_in.api_token_of("tanaka")
    client = signed_in.client()
    del client.headers["Origin"]

    response = client.request(method, SEARCH_PROBE, headers=bearer(token))

    assert response.status_code == 200


def test_an_authorization_of_another_scheme_is_ignored(signed_in: AuthWorld) -> None:
    headers = {**signed_in.cookie(signed_in.session_of("tanaka")), "Authorization": "Basic eA=="}

    response = signed_in.client().get(SEARCH_PROBE, headers=headers)

    assert response.status_code == 200


# --- 未認証 ---


@pytest.mark.parametrize("path", BOTH_APIS)
def test_a_request_without_credentials_is_401_with_the_common_error_shape(
    signed_in: AuthWorld, path: str
) -> None:
    response = signed_in.client().get(path)

    assert response.status_code == 401
    assert response.json() == {
        "error": {
            "code": "unauthenticated",
            "message": "authentication is required",
            "retryable": False,
        }
    }
    assert response.headers["cache-control"] == "no-store"
    assert "www-authenticate" not in response.headers


@pytest.mark.parametrize("path", [*BOTH_APIS, "/api/admin/v1/openapi.json", "/api/search/v1/no"])
def test_undefined_paths_under_a_guard_also_need_credentials(
    signed_in: AuthWorld, path: str
) -> None:
    assert signed_in.client().get(path).status_code == 401


@pytest.mark.parametrize("issue", [AuthWorld.session_of, AuthWorld.api_token_of])
def test_the_admin_api_ignores_bearer_credentials(
    signed_in: AuthWorld, issue: Callable[[AuthWorld, str], str]
) -> None:
    response = signed_in.client().get(ADMIN_PROBE, headers=bearer(issue(signed_in, "admin")))

    assert (response.status_code, code_of(response)) == (401, "unauthenticated")


@pytest.mark.parametrize("path", BOTH_APIS)
def test_an_api_token_in_the_cookie_is_refused(signed_in: AuthWorld, path: str) -> None:
    cookie = signed_in.cookie(signed_in.api_token_of("admin"))

    assert signed_in.client().get(path, headers=cookie).status_code == 401


@pytest.mark.parametrize("authorization", ["Bearer ", "Bearer not-a-token", "bearer x"])
def test_an_unusable_bearer_does_not_fall_back_to_the_cookie(
    signed_in: AuthWorld, authorization: str
) -> None:
    headers = {
        **signed_in.cookie(signed_in.session_of("tanaka")),
        "Authorization": authorization,
    }

    assert signed_in.client().get(SEARCH_PROBE, headers=headers).status_code == 401


def test_the_cookie_of_the_other_configuration_is_not_read(signed_in: AuthWorld) -> None:
    session = signed_in.session_of("admin")

    response = signed_in.client().get(
        ADMIN_PROBE, headers={"Cookie": f"__Host-loreley_session={session}"}
    )

    assert response.status_code == 401


@pytest.mark.parametrize("path", BOTH_APIS)
def test_an_expired_session_is_refused_even_before_the_cleanup(
    signed_in: AuthWorld, path: str
) -> None:
    cookie = signed_in.cookie(signed_in.session_of("admin"))
    signed_in.clock.advance(seconds=3600)

    assert signed_in.client().get(path, headers=cookie).status_code == 401


@pytest.mark.parametrize("change", [{"enabled": False}, {"auth_version": "0" * 32}])
def test_a_disabled_user_or_a_revoked_credential_is_refused_at_the_next_request(
    signed_in: AuthWorld, change: dict[str, object]
) -> None:
    cookie = signed_in.cookie(signed_in.session_of("tanaka"))
    client = signed_in.client()
    assert client.get(SEARCH_PROBE, headers=cookie).status_code == 200

    signed_in.add_user("tanaka", **change)

    assert client.get(SEARCH_PROBE, headers=cookie).status_code == 401


# --- 要変更・初期セットアップ・保存先の失敗 ---


@pytest.mark.parametrize("path", BOTH_APIS)
def test_a_user_who_must_change_the_password_is_refused_before_the_role_check(
    world: AuthWorld, path: str
) -> None:
    world.add_user("tanaka", password_change_required=True)
    cookie = world.cookie(world.session_of("tanaka"))

    response = world.client().get(path, headers=cookie)

    assert (response.status_code, code_of(response)) == (403, "password_change_required")


@pytest.mark.parametrize("path", BOTH_APIS)
def test_every_request_is_503_until_the_initial_setup_is_complete(
    make_world: Callable[..., AuthWorld], path: str
) -> None:
    world = make_world(is_setup_complete=False)
    world.add_user("admin", role=Role.ADMIN)
    cookie = world.cookie(world.session_of("admin"))
    client = world.client()

    response = client.get(path, headers=cookie)
    anonymous = client.get(path)

    assert response.status_code == anonymous.status_code == 503
    assert response.json()["error"] == {
        "code": "setup_incomplete",
        "message": "the initial setup is not complete",
        "retryable": False,
    }
    assert world.store.calls == []


@pytest.mark.parametrize("failing", ["get_credential", "get_user"])
@pytest.mark.parametrize("path", BOTH_APIS)
def test_a_store_failure_is_503_and_never_lets_the_request_through(
    signed_in: AuthWorld, path: str, failing: str
) -> None:
    cookie = signed_in.cookie(signed_in.session_of("admin"))
    signed_in.store.failing.add(failing)

    response = signed_in.client().get(path, headers=cookie)

    assert response.status_code == 503
    assert code_of(response) == "unavailable"
    assert response.json()["error"]["retryable"] is True


# --- Origin ---


@pytest.mark.parametrize("method", WRITE_METHODS)
@pytest.mark.parametrize("path", BOTH_APIS)
def test_a_write_with_a_cookie_and_a_foreign_origin_is_403_before_anything_else(
    signed_in: AuthWorld, path: str, method: str
) -> None:
    cookie = signed_in.cookie(signed_in.session_of("admin"))

    response = signed_in.client().request(
        method, path, headers={**cookie, "Origin": "http://evil.example"}
    )

    assert (response.status_code, code_of(response)) == (403, "origin_not_allowed")
    assert signed_in.store.calls == []


@pytest.mark.parametrize("path", BOTH_APIS)
def test_a_write_without_an_origin_is_refused(signed_in: AuthWorld, path: str) -> None:
    client = signed_in.client()
    del client.headers["Origin"]

    response = client.post(path, headers=signed_in.cookie(signed_in.session_of("admin")))

    assert code_of(response) == "origin_not_allowed"


def test_a_read_needs_no_origin(signed_in: AuthWorld) -> None:
    client = signed_in.client()
    del client.headers["Origin"]

    response = client.get(ADMIN_PROBE, headers=signed_in.cookie(signed_in.session_of("admin")))

    assert response.status_code == 200


@pytest.mark.parametrize("path", BOTH_APIS)
def test_the_public_configuration_accepts_its_cookie_and_origin(
    make_world: Callable[..., AuthWorld], path: str
) -> None:
    world = make_world(public_origin=PUBLIC_ORIGIN)
    world.add_user("admin", role=Role.ADMIN)
    cookie = world.cookie(world.session_of("admin"))

    accepted = world.client().post(path, headers=cookie)
    refused = world.client().post(path, headers={**cookie, "Origin": "http://127.0.0.1:8090"})

    assert accepted.status_code == 200
    assert code_of(refused) == "origin_not_allowed"
