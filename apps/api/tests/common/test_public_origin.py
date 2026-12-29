"""`PUBLIC_ORIGIN` の正規化(認証・認可 設計書 9.1)。`chat` の単体テストと同じ表を使う。"""

import pytest

from loreley_api.common.public_origin import normalize_public_origin


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://loreley.example.com", "https://loreley.example.com"),
        ("https://Loreley.Example.com", "https://loreley.example.com"),
        ("HTTPS://loreley.example.com", "https://loreley.example.com"),
        ("https://loreley.example.com/", "https://loreley.example.com"),
        ("https://loreley.example.com:443", "https://loreley.example.com"),
        ("https://loreley.example.com:443/", "https://loreley.example.com"),
        ("https://loreley.example.com:8443", "https://loreley.example.com:8443"),
        ("https://xn--eckwd4c7c.example", "https://xn--eckwd4c7c.example"),
        ("https://192.0.2.1", "https://192.0.2.1"),
        ("https://[::1]:8443", "https://[::1]:8443"),
        ("https://[2001:DB8::1]", "https://[2001:db8::1]"),
    ],
)
def test_a_usable_origin_is_normalized(value: str, expected: str) -> None:
    assert normalize_public_origin(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://loreley.example.com",
        "loreley.example.com",
        "https://",
        "https://:443",
        "https://loreley.example.com/app",
        "https://loreley.example.com//",
        "https://loreley.example.com?",
        "https://loreley.example.com?a=1",
        "https://loreley.example.com#top",
        "https://user:pass@loreley.example.com",
        "https://@loreley.example.com",
        "https://loreley.example.com ",
        " https://loreley.example.com",
        "https://loreley\n.example.com",
        "https://*.example.com",
        "https://loreley.example.com:",
        "https://loreley.example.com:0",
        "https://loreley.example.com:65536",
        "https://loreley.example.com:abc",
        "https://ロアレイ.example",
        "https://\u212a.example",
        "https://[::1]x",
        "https://exa%6dple.com",
    ],
)
def test_an_unusable_origin_is_rejected_without_the_value_in_the_message(value: str) -> None:
    with pytest.raises(ValueError) as error_info:
        normalize_public_origin(value)

    assert "example" not in str(error_info.value)
