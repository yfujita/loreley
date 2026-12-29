import dataclasses

import pytest

from loreley_api.common.access import AllSources, Role, SelectedSources
from loreley_api.common.identifiers import Username
from loreley_api.identity import (
    CannotModifySelfError,
    DocumentVersion,
    StoreUnavailableError,
    UsernameTakenError,
    UserNotFoundError,
    VersionConflictError,
)
from tests.identity.conftest import PASSWORD, World

TANAKA = Username("tanaka")
NO_SOURCES = SelectedSources(frozenset())


def create(world: World, username: str = "tanaka"):
    return world.services.users.create_user(
        Username(username), password=PASSWORD, role=Role.USER, source_access=NO_SOURCES
    )


def update(world: World, username: str = "tanaka", *, actor: str = "admin", **changes):
    current = world.services.users.get_user(Username(username))
    values = {
        "role": current.role,
        "enabled": current.enabled,
        "source_access": current.source_access,
        "expected_version": current.version,
        **changes,
    }
    return world.services.users.update_user(Username(username), acting_username=actor, **values)


def test_a_new_user_must_change_the_password_and_has_no_secret_fields(world: World) -> None:
    account = create(world)

    assert account.enabled and account.password_change_required
    assert account.source_access == NO_SOURCES
    assert not {"password_hash", "auth_version"} & set(dataclasses.asdict(account))
    assert world.services.users.get_user(TANAKA) == account
    assert world.services.users.list_users() == (account,)


def test_a_taken_name_is_not_overwritten(world: World) -> None:
    create(world)

    with pytest.raises(UsernameTakenError):
        create(world)


def test_the_reserved_name_cannot_be_created(world: World) -> None:
    with pytest.raises(ValueError):
        create(world, "new")

    assert world.store.users == {}


def test_the_users_are_listed_by_name(world: World) -> None:
    for name in ("charlie", "alice", "bob"):
        create(world, name)

    names = [user.username for user in world.services.users.list_users()]

    assert names == ["alice", "bob", "charlie"]


def test_an_update_replaces_role_state_and_access(world: World) -> None:
    create(world)

    updated = update(world, role=Role.ADMIN, source_access=AllSources())

    assert (updated.role, updated.source_access) == (Role.ADMIN, AllSources())
    assert world.services.users.get_user(TANAKA) == updated


def test_a_stale_version_is_rejected(world: World) -> None:
    create(world)

    with pytest.raises(VersionConflictError):
        update(world, expected_version=DocumentVersion(999, 1))


def test_an_update_between_the_read_and_the_write_is_a_conflict(world: World) -> None:
    create(world)
    record = world.user("tanaka")
    world.store.before_update.append(lambda: world.store.put_user(record))

    with pytest.raises(VersionConflictError):
        update(world, role=Role.ADMIN)


def test_disabling_invalidates_the_credentials_even_after_enabling_again(world: World) -> None:
    world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", PASSWORD).token

    update(world, enabled=False)
    update(world, enabled=True)

    assert world.authenticate(token) is None


def test_a_change_of_access_applies_to_the_next_request_without_a_login(world: World) -> None:
    world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", PASSWORD).token

    update(world, source_access=NO_SOURCES)

    assert world.authenticate(token).principal.source_access == NO_SOURCES


@pytest.mark.parametrize("changes", [{"role": Role.USER}, {"enabled": False}])
def test_an_admin_cannot_demote_or_disable_themselves(world: World, changes: dict) -> None:
    world.add_user("admin", role=Role.ADMIN)

    with pytest.raises(CannotModifySelfError):
        update(world, "admin", **changes)


def test_an_admin_can_change_their_own_access(world: World) -> None:
    world.add_user("admin", role=Role.ADMIN)

    assert update(world, "admin", source_access=NO_SOURCES).source_access == NO_SOURCES


def test_a_temporary_password_requires_a_change_and_invalidates_credentials(world: World) -> None:
    world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", PASSWORD).token

    account = world.services.users.set_temporary_password(
        TANAKA, password="temporary-password", acting_username="admin"
    )

    assert account.password_change_required
    assert account == world.services.users.get_user(TANAKA)
    assert world.authenticate(token) is None
    assert world.services.sessions.login("tanaka", "temporary-password")


def test_a_temporary_password_wins_over_a_concurrent_change(world: World) -> None:
    record = world.add_user("tanaka")
    edited = dataclasses.replace(record, role=Role.ADMIN)
    world.store.before_update.append(lambda: world.store.put_user(edited))

    account = world.services.users.set_temporary_password(
        TANAKA, password="temporary-password", acting_username="admin"
    )

    assert account.role is Role.ADMIN
    assert world.user("tanaka").password_hash == world.hasher.hash("temporary-password")


def test_an_admin_cannot_set_their_own_temporary_password(world: World) -> None:
    world.add_user("admin", role=Role.ADMIN)

    with pytest.raises(CannotModifySelfError):
        world.services.users.set_temporary_password(
            Username("admin"), password="temporary-password", acting_username="admin"
        )


def test_an_unknown_user_is_not_found(world: World) -> None:
    with pytest.raises(UserNotFoundError):
        world.services.users.get_user(TANAKA)
    with pytest.raises(UserNotFoundError):
        world.services.users.set_temporary_password(
            TANAKA, password="temporary-password", acting_username="admin"
        )


def test_a_reregistered_source_is_removed_from_every_user(world: World) -> None:
    world.add_user("tanaka", source_access=SelectedSources(frozenset({"hr", "dev"})))
    world.add_user("suzuki", source_access=SelectedSources(frozenset({"dev"})))
    world.add_user("admin", source_access=AllSources())

    world.services.users.remove_source_from_all_users("hr")

    assert world.store.calls[0] == "refresh_users"
    assert world.user("tanaka").source_access == SelectedSources(frozenset({"dev"}))
    assert world.user("suzuki").source_access == SelectedSources(frozenset({"dev"}))
    assert world.user("admin").source_access == AllSources()
    assert world.store.calls.count("update_user") == 1


def test_a_removal_keeps_a_concurrent_change(world: World) -> None:
    record = world.add_user("tanaka", source_access=SelectedSources(frozenset({"hr"})))
    edited = dataclasses.replace(record, source_access=SelectedSources(frozenset({"hr", "new"})))
    world.store.before_update.append(lambda: world.store.put_user(edited))

    world.services.users.remove_source_from_all_users("hr")

    assert world.user("tanaka").source_access == SelectedSources(frozenset({"new"}))


@pytest.mark.parametrize("operation", ["refresh_users", "list_users", "update_user"])
def test_a_removal_that_fails_is_reported(world: World, operation: str) -> None:
    world.add_user("tanaka", source_access=SelectedSources(frozenset({"hr"})))
    world.store.failing.add(operation)

    with pytest.raises(StoreUnavailableError):
        world.services.users.remove_source_from_all_users("hr")
