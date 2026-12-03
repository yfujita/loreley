"""`FakeRequestRelay`・`OpenSearchRequestRelay` が、`RequestRelay`(Protocol)と同じ形であること。

`test_fake_crawler_client_protocol.py` と同じ流儀(Protocol を自動で列挙し、メソッド・引数・
同期/非同期・操作名の過不足を確かめる)。
"""

import pytest

from loreley_api.infrastructure.opensearch import OpenSearchRequestRelay, ports
from tests.api_config import make_api_config
from tests.fakes.fake_request_relay import OPERATIONS, FakeRequestRelay
from tests.fakes.protocol_conformance import (
    assert_same_methods_as_protocol,
    protocols_defined_in,
    public_methods,
)

# Reader の Protocol は `test_in_memory_readers_protocols.py` が確かめる。
NON_READER_PROTOCOLS = {"RequestRelay"}


def test_the_ports_define_exactly_the_one_non_reader_protocol() -> None:
    """Reader でない Protocol を足したのに、偽物の検査に足し忘れる、を防ぐ。"""
    names = set(protocols_defined_in(ports))

    assert {name for name in names if not name.endswith("Reader")} == NON_READER_PROTOCOLS


def test_the_fake_has_every_protocol_method_with_the_same_parameters() -> None:
    assert_same_methods_as_protocol(FakeRequestRelay(), ports.RequestRelay, label="fake")


def test_the_http_relay_has_every_protocol_method_with_the_same_parameters() -> None:
    relay = OpenSearchRequestRelay(make_api_config().opensearch, ca_certs=None)
    try:
        assert_same_methods_as_protocol(relay, ports.RequestRelay, label="http")
    finally:
        relay.close()


def test_the_operation_names_of_the_fake_are_exactly_the_protocol_methods() -> None:
    assert set(public_methods(ports.RequestRelay)) == OPERATIONS


@pytest.mark.parametrize("operation", ["post", "request", "send"])
def test_an_unknown_operation_name_is_rejected_instead_of_silently_accepted(
    operation: str,
) -> None:
    behavior = FakeRequestRelay().behavior

    with pytest.raises(ValueError, match="unknown operation"):
        behavior.inject(operation, None)
    with pytest.raises(ValueError, match="unknown operation"):
        behavior.before(operation, lambda: None)
    with pytest.raises(ValueError, match="unknown operation"):
        behavior.calls_of(operation)
