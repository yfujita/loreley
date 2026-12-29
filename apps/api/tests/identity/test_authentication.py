import dataclasses

import pytest

from loreley_api.common.access import Principal, Role
from loreley_api.identity import CredentialKind, StoreUnavailableError
from tests.fakes.principals import granted
from tests.identity.conftest import World


def test_the_principal_is_made_from_the_current_user_document(world: World) -> None:
    access = granted("hr-docs")
    world.add_user("tanaka", source_access=access)
    token = world.services.sessions.login("tanaka", "correct-horse-battery").token

    world.add_user(
        "tanaka",
        source_access=access,
        role=Role.ADMIN,
        auth_version=(world.user("tanaka").auth_version),
    )

    assert world.authenticate(token).principal == Principal(
        username="tanaka", role=Role.ADMIN, password_change_required=False, source_access=access
    )


@pytest.mark.parametrize(
    "changes", [{"enabled": False}, {"auth_version": "another"}], ids=["disabled", "version"]
)
def test_a_changed_user_invalidates_the_credential(world: World, changes: dict) -> None:
    record = world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", "correct-horse-battery").token

    world.store.put_user(dataclasses.replace(record, **changes))

    assert world.authenticate(token) is None


def test_a_deleted_user_invalidates_the_credential(world: World) -> None:
    world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", "correct-horse-battery").token

    world.store.users.clear()

    assert world.authenticate(token) is None


def test_an_expired_credential_is_rejected_although_the_document_remains(world: World) -> None:
    world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", "correct-horse-battery").token

    world.clock.advance(seconds=12 * 3600 - 1)
    assert world.authenticate(token) is not None

    world.clock.advance(seconds=1)
    assert world.authenticate(token) is None
    assert world.store.credentials


def test_only_the_accepted_kinds_are_authenticated(world: World) -> None:
    world.add_user("tanaka")
    authentication = world.login()
    api_token = world.services.api_tokens.issue_token(
        authentication, name="cli", expires_in_days=1
    ).token

    assert (
        world.services.authenticator.authenticate(
            api_token, accepted_kinds={CredentialKind.SESSION}
        )
        is None
    )
    accepted = world.services.authenticator.authenticate(
        api_token, accepted_kinds={CredentialKind.SESSION, CredentialKind.API_TOKEN}
    )
    assert accepted.kind is CredentialKind.API_TOKEN


def test_a_malformed_token_is_rejected_without_reading(world: World) -> None:
    assert world.authenticate("../_search") is None
    assert world.store.calls == []


@pytest.mark.parametrize("operation", ["get_credential", "get_user"])
def test_a_store_failure_is_not_turned_into_a_result(world: World, operation: str) -> None:
    world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", "correct-horse-battery").token

    world.store.failing.add(operation)

    with pytest.raises(StoreUnavailableError):
        world.authenticate(token)
