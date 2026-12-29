import pytest

from loreley_api.identity import TokenLimitReachedError, TokenNotFoundError
from tests.identity.conftest import PASSWORD, World


def issue(world: World, authentication, name: str = "cli", days: int = 90):
    return world.services.api_tokens.issue_token(authentication, name=name, expires_in_days=days)


def test_tokens_are_listed_newest_first_and_deleted_by_id(world: World) -> None:
    world.add_user("tanaka")
    authentication = world.login()
    first = issue(world, authentication, "first")
    world.clock.advance(seconds=1)
    second = issue(world, authentication, "second")

    listed = world.services.api_tokens.list_tokens(authentication)
    assert listed == (second.info, first.info)
    assert second.token.startswith("lrly_") and second.token not in repr(second)

    world.services.api_tokens.revoke_token(authentication, first.info.token_id)

    assert world.services.api_tokens.list_tokens(authentication) == (second.info,)
    assert world.authenticate(first.token) is None


def test_another_users_token_cannot_be_seen_or_deleted(world: World) -> None:
    world.add_user("tanaka")
    world.add_user("suzuki")
    token = issue(world, world.login("tanaka"))
    other = world.login("suzuki")

    assert world.services.api_tokens.list_tokens(other) == ()
    with pytest.raises(TokenNotFoundError):
        world.services.api_tokens.revoke_token(other, token.info.token_id)
    assert world.authenticate(token.token) is not None


def test_only_valid_tokens_count_toward_the_limit(world: World) -> None:
    world.add_user("tanaka")
    authentication = world.login()
    issue(world, authentication, days=1)
    for _ in range(19):
        issue(world, authentication)
    with pytest.raises(TokenLimitReachedError):
        issue(world, authentication)

    world.clock.advance(seconds=86_400)
    authentication = world.login()
    issue(world, authentication)  # 期限切れの 1 個分が空く

    session = world.services.sessions.change_password(
        authentication, current_password=PASSWORD, new_password="a-new-long-password"
    )
    renewed = world.authenticate(session.token)
    assert world.services.api_tokens.list_tokens(renewed) == ()
    issue(world, renewed)
