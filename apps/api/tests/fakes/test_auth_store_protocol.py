"""偽物と本物が、`AuthStore`・`PasswordHasher` と同じ形であること。"""

import pytest

from loreley_api.identity import Argon2PasswordHasher, PasswordHasher
from loreley_api.infrastructure.auth_store import AuthStore, OpenSearchAuthStore
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.protocol_conformance import assert_same_methods_as_protocol, public_methods


def test_the_protocols_have_methods() -> None:
    assert len(public_methods(AuthStore)) >= 10
    assert set(public_methods(PasswordHasher)) == {"hash", "verify"}


@pytest.mark.parametrize("implementation", [InMemoryAuthStore, OpenSearchAuthStore])
def test_the_auth_stores_have_the_protocol_methods(implementation: type) -> None:
    assert_same_methods_as_protocol(implementation, AuthStore, label=implementation.__name__)


@pytest.mark.parametrize("implementation", [FakePasswordHasher, Argon2PasswordHasher])
def test_the_password_hashers_have_the_protocol_methods(implementation: type) -> None:
    assert_same_methods_as_protocol(implementation, PasswordHasher, label=implementation.__name__)
