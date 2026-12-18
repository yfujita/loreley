"""`WebSettings`(Web 設計書 3.3)。既定値と、項目ごとの範囲(境界の内側・外側)と型。"""

import dataclasses
from ipaddress import IPv4Network, IPv6Network, ip_network
from typing import Any

import pytest

from loreley_crawler.connectors.web import WebSettings
from loreley_crawler.documents import DocumentsSettings

KIB = 1024
MIB = 1024 * KIB


def test_the_defaults_are_the_values_of_the_design() -> None:
    settings = WebSettings()

    assert settings.user_agent == "Loreley-Crawler/0.1"
    assert settings.connect_timeout_seconds == 10
    assert settings.read_timeout_seconds == 30
    assert settings.request_deadline_seconds == 120
    assert settings.dns_timeout_seconds == 10
    assert settings.max_redirects == 5
    assert settings.retry_max_attempts == 3
    assert settings.retry_backoff_initial_seconds == 1
    assert settings.retry_backoff_max_seconds == 30
    assert settings.retry_after_max_seconds == 120
    assert settings.enumeration_retry_budget == 100
    assert settings.crawl_delay_max_seconds == 30
    assert settings.robots_max_bytes == 512 * KIB
    assert settings.content_cache_max_bytes == 32 * MIB
    assert settings.ca_bundle_path is None
    assert settings.denied_networks == ()
    assert settings.require_self_in_denied_networks is False
    assert settings.max_pending_dns_threads == 4


def test_the_default_body_limit_is_the_default_max_raw_bytes_of_the_crawler() -> None:
    """`connectors` は `documents` に依存できないので値を持つ。ずれたらここで気づく。"""
    assert WebSettings().max_body_bytes == DocumentsSettings().max_raw_bytes


def test_the_settings_are_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        WebSettings().max_redirects = 1  # type: ignore[misc]


# (項目, 下限, 上限)。両端が通り、その外側が `ValueError` になる。
INTEGER_RANGES = [
    ("connect_timeout_seconds", 1, 60),
    ("read_timeout_seconds", 1, 300),
    ("request_deadline_seconds", 10, 600),
    ("dns_timeout_seconds", 1, 60),
    ("max_redirects", 0, 10),
    ("retry_max_attempts", 1, 5),
    ("retry_after_max_seconds", 1, 3600),
    ("enumeration_retry_budget", 0, 10_000),
    ("crawl_delay_max_seconds", 1, 600),
    ("robots_max_bytes", 64 * KIB, 4 * MIB),
    ("content_cache_max_bytes", 0, 512 * MIB),
    ("max_pending_dns_threads", 1, 32),
]
NUMBER_RANGES = [
    ("retry_backoff_initial_seconds", 0.1, 10),
    ("retry_backoff_max_seconds", 1, 120),
]


def reason_of(**overrides: Any) -> str:
    with pytest.raises(ValueError) as raised:
        WebSettings(**overrides)
    return str(raised.value)


@pytest.mark.parametrize(("name", "low", "high"), INTEGER_RANGES + NUMBER_RANGES)
def test_both_ends_of_each_range_are_accepted(name: str, low: float, high: float) -> None:
    assert getattr(WebSettings(**{name: low}), name) == low
    assert getattr(WebSettings(**{name: high}), name) == high


@pytest.mark.parametrize(("name", "low", "high"), INTEGER_RANGES)
def test_an_integer_outside_the_range_is_rejected_naming_the_item(
    name: str, low: int, high: int
) -> None:
    assert reason_of(**{name: low - 1}).startswith(f"{name} must be")
    assert reason_of(**{name: high + 1}).startswith(f"{name} must be")


@pytest.mark.parametrize(("name", "low", "high"), NUMBER_RANGES)
def test_a_number_outside_the_range_is_rejected_naming_the_item(
    name: str, low: float, high: float
) -> None:
    assert reason_of(**{name: low - 0.01}).startswith(f"{name} must be")
    assert reason_of(**{name: high + 0.01}).startswith(f"{name} must be")


@pytest.mark.parametrize(("name", "low", "high"), INTEGER_RANGES + NUMBER_RANGES)
@pytest.mark.parametrize("bad", ["10", None, [], True, False])
def test_a_value_of_the_wrong_type_is_rejected(
    name: str, low: float, high: float, bad: object
) -> None:
    assert reason_of(**{name: bad}).startswith(f"{name} must be")


def test_the_float_items_accept_integers_and_reject_nan_and_infinity() -> None:
    assert WebSettings(retry_backoff_initial_seconds=2).retry_backoff_initial_seconds == 2
    for bad in (float("nan"), float("inf"), float("-inf")):
        assert reason_of(retry_backoff_initial_seconds=bad).startswith(
            "retry_backoff_initial_seconds must be"
        )
        assert reason_of(retry_backoff_max_seconds=bad).startswith(
            "retry_backoff_max_seconds must be"
        )


@pytest.mark.parametrize("bad", [1.5, 10.0])
def test_an_integer_item_rejects_a_float(bad: float) -> None:
    assert reason_of(max_redirects=bad).startswith("max_redirects must be")


def test_max_body_bytes_must_be_positive_and_has_no_upper_limit() -> None:
    assert WebSettings(max_body_bytes=1).max_body_bytes == 1
    assert WebSettings(max_body_bytes=2**40).max_body_bytes == 2**40
    assert reason_of(max_body_bytes=0) == "max_body_bytes must be at least 1"
    assert reason_of(max_body_bytes=-1) == "max_body_bytes must be at least 1"
    assert reason_of(max_body_bytes=1.5) == "max_body_bytes must be at least 1"


# --- user_agent ---


@pytest.mark.parametrize(
    "user_agent",
    ["a", "Loreley-Crawler/1.2 (+https://wiki.example/bot)", "x" * 200, " ", "~"],
)
def test_a_user_agent_of_1_to_200_printable_ascii_characters_is_accepted(user_agent: str) -> None:
    assert WebSettings(user_agent=user_agent).user_agent == user_agent


@pytest.mark.parametrize(
    "user_agent",
    [
        "",
        "x" * 201,
        "日本語",
        "bot\r\nX-Injected: 1",
        "bot\n",
        "bot\t",
        "bot\x7f",
        "caf\u00e9",
        None,
        1,
    ],
)
def test_a_user_agent_outside_the_range_is_rejected_without_echoing_it(user_agent: Any) -> None:
    reason = reason_of(user_agent=user_agent)

    assert reason == "user_agent must be 1 to 200 printable ASCII characters"


# --- ca_bundle_path ---


def test_an_absolute_ca_bundle_path_is_accepted() -> None:
    assert WebSettings(ca_bundle_path="/etc/ssl/corp-ca.pem").ca_bundle_path == (
        "/etc/ssl/corp-ca.pem"
    )


@pytest.mark.parametrize("path", ["", "ca.pem", "./ca.pem", "certs/ca.pem", 1, b"/ca.pem"])
def test_a_relative_or_non_string_ca_bundle_path_is_rejected(path: Any) -> None:
    assert reason_of(ca_bundle_path=path) == "ca_bundle_path must be an absolute path"


# --- denied_networks ---


def test_denied_networks_accept_ipv4_and_ipv6_networks() -> None:
    networks = (ip_network("10.0.0.0/8"), ip_network("fd00::/8"))

    settings = WebSettings(denied_networks=networks)

    assert settings.denied_networks == networks
    assert isinstance(networks[0], IPv4Network)
    assert isinstance(networks[1], IPv6Network)


def test_at_most_100_denied_networks_are_accepted() -> None:
    hundred = tuple(ip_network(f"10.{i}.0.0/16") for i in range(100))

    assert len(WebSettings(denied_networks=hundred).denied_networks) == 100
    assert reason_of(denied_networks=(*hundred, ip_network("11.0.0.0/8"))) == (
        "denied_networks must have at most 100 networks"
    )


@pytest.mark.parametrize(
    "bad", [["10.0.0.0/8"], "10.0.0.0/8", ("10.0.0.0/8",), (1,), (None,), ((ip_network("::/0")), 1)]
)
def test_denied_networks_must_be_a_tuple_of_network_objects(bad: object) -> None:
    assert reason_of(denied_networks=bad) == "denied_networks must be a tuple of networks"
