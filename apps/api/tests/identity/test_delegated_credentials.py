"""代理トークンの発行・照合・期限・掃除(認証・認可設計書 v0.3 13.1)。

結び付き先がまだ有効かの判定は `tests/auth/test_delegated_access.py`。
"""

import re
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from loreley_api.common.identifiers import CredentialId
from loreley_api.identity import Delegation, delegated_credentials
from loreley_api.identity.tokens import generate_delegated_token
from tests.identity.conftest import World
from tests.log_records import server_side_text

SESSION_ID = CredentialId("a" * 64)
OTHER_SESSION_ID = CredentialId("b" * 64)
ORIGINS = [pytest.param(None, id="guest"), pytest.param(SESSION_ID, id="session")]


@pytest.mark.parametrize("session_id", ORIGINS)
def test_a_delegated_credential_lasts_for_an_hour(
    world: World, session_id: CredentialId | None
) -> None:
    credentials = world.services.delegated_credentials
    issued = credentials.issue(session_id)

    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", issued.token)
    assert (issued.expires_at - world.clock.now()).total_seconds() == 3600
    world.clock.advance(seconds=3599)
    assert credentials.find(issued.token) == Delegation(session_id)
    world.clock.advance(seconds=1)
    assert credentials.find(issued.token) is None


@pytest.mark.parametrize("session_id", ORIGINS)
def test_the_same_value_is_returned_while_half_an_hour_remains(
    world: World, session_id: CredentialId | None
) -> None:
    credentials = world.services.delegated_credentials
    first = credentials.issue(session_id)

    world.clock.advance(seconds=1800)
    assert credentials.issue(session_id) == first

    world.clock.advance(seconds=1)
    second = credentials.issue(session_id)
    assert second.token != first.token
    # 切り替えた後も、前の値は期限まで使える。
    assert credentials.find(first.token) == Delegation(session_id)
    assert credentials.find(second.token) == Delegation(session_id)
    world.clock.advance(seconds=1799)
    assert credentials.find(first.token) is None
    assert credentials.find(second.token) == Delegation(session_id)


def test_each_origin_has_its_own_value(world: World) -> None:
    credentials = world.services.delegated_credentials
    origins = [None, SESSION_ID, OTHER_SESSION_ID]

    tokens = [credentials.issue(session_id).token for session_id in origins]

    assert len(set(tokens)) == 3
    assert [credentials.find(token) for token in tokens] == [Delegation(each) for each in origins]
    assert [credentials.issue(session_id).token for session_id in origins] == tokens


def test_expired_values_are_dropped_when_a_new_one_is_made(world: World) -> None:
    credentials = world.services.delegated_credentials
    credentials.issue(None)
    credentials.issue(SESSION_ID)
    world.clock.advance(seconds=3600)

    credentials.issue(OTHER_SESSION_ID)

    # 溜まり続けないことは、外からは見えないので中の件数で確かめる。
    assert (len(credentials._latest), len(credentials._issued)) == (1, 1)


@pytest.mark.parametrize("session_id", ORIGINS)
def test_concurrent_requests_get_one_value(
    world: World, monkeypatch: pytest.MonkeyPatch, session_id: CredentialId | None
) -> None:
    def generate_slowly() -> str:
        # 値がないと確かめてから覚えるまでを延ばし、ロックがなければ重ねて作られるようにする。
        time.sleep(0.05)
        return generate_delegated_token()

    monkeypatch.setattr(delegated_credentials, "generate_delegated_token", generate_slowly)
    credentials = world.services.delegated_credentials

    with ThreadPoolExecutor(max_workers=8) as executor:
        issued = list(executor.map(lambda _: credentials.issue(session_id), range(64)))

    assert len({credential.token for credential in issued}) == 1


@pytest.mark.parametrize("token", ["", "short", "A" * 43, "lrly_" + "A" * 43])
def test_a_value_that_was_not_issued_is_not_found(world: World, token: str) -> None:
    world.services.delegated_credentials.issue(None)

    assert world.services.delegated_credentials.find(token) is None


@pytest.mark.parametrize("session_id", ORIGINS)
def test_the_value_is_not_logged_or_stored(
    world: World, caplog: pytest.LogCaptureFixture, session_id: CredentialId | None
) -> None:
    caplog.set_level("DEBUG")

    issued = world.services.delegated_credentials.issue(session_id)

    logs = server_side_text(caplog.records)
    assert "delegated credential issued" in logs
    assert issued.token not in logs
    assert SESSION_ID.value not in logs
    assert issued.token not in repr(issued)
    assert world.store.calls == []
