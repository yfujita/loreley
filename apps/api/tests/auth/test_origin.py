import pytest
from starlette.datastructures import Headers

from loreley_api.auth.origin import is_allowed_origin


@pytest.mark.parametrize(
    ("host", "origin"),
    [
        ("127.0.0.1:8090", "http://127.0.0.1:8090"),
        ("127.0.0.1", "http://127.0.0.1"),
        ("localhost:3000", "http://localhost:3000"),
        ("[::1]:8090", "http://[::1]:8090"),
    ],
)
def test_the_local_configuration_accepts_the_same_loopback_origin(host: str, origin: str) -> None:
    assert is_allowed_origin(Headers({"host": host, "origin": origin}), None)


@pytest.mark.parametrize(
    ("host", "origin"),
    [
        ("127.0.0.1:8090", None),
        ("127.0.0.1:8090", "null"),
        ("127.0.0.1:8090", "http://127.0.0.1:8091"),
        ("127.0.0.1:8090", "https://127.0.0.1:8090"),
        ("127.0.0.1:8090", "http://localhost:8090"),
        ("loreley.example.com", "http://loreley.example.com"),
        ("127.0.0.1.evil.example", "http://127.0.0.1.evil.example"),
        ("192.168.0.10:8090", "http://192.168.0.10:8090"),
    ],
)
def test_the_local_configuration_refuses_other_origins(host: str, origin: str | None) -> None:
    headers = {"host": host} if origin is None else {"host": host, "origin": origin}

    assert not is_allowed_origin(Headers(headers), None)


@pytest.mark.parametrize(
    ("origin", "expected"),
    [
        ("https://loreley.example.com", True),
        ("https://loreley.example.com:8443", False),
        ("http://loreley.example.com", False),
        ("https://LORELEY.example.com", False),
        ("http://127.0.0.1:8090", False),
        ("null", False),
    ],
)
def test_the_public_configuration_accepts_only_the_exact_origin(
    origin: str, expected: bool
) -> None:
    headers = Headers({"host": "127.0.0.1:8090", "origin": origin})

    assert is_allowed_origin(headers, "https://loreley.example.com") is expected
