"""`validate_config` の構造・型・値域・固定文・検査の順序(Web 設計書 3.1・3.2)。

URL の項目の規則は `test_config_urls.py`。
"""

import math
import socket

import pytest

from loreley_crawler.connectors.filesystem import FileSystemSettings
from loreley_crawler.connectors.filesystem.config import parse_config as parse_file_system_config
from loreley_crawler.connectors.interface import (
    ConnectorError,
    ErrorCategory,
    ErrorScope,
    RetryHint,
)
from loreley_crawler.connectors.web.config import WebConfig, parse_config

START = "https://wiki.example/docs/"
URL_LIST_LIMITS = [
    ("start_urls", 20),
    ("include_prefixes", 50),
    ("exclude_prefixes", 100),
    ("login_url_prefixes", 20),
]
ITEMS = [
    "start_urls",
    "include_prefixes",
    "exclude_prefixes",
    "login_url_prefixes",
    "request_interval_seconds",
    "max_pages",
    "obey_robots",
]


def config_with(**items: object) -> dict[str, object]:
    return {"start_urls": [START], **items}


def reason(connector_config: object) -> str:
    with pytest.raises(ConnectorError) as exc_info:
        parse_config(connector_config)
    error = exc_info.value
    assert error.category is ErrorCategory.CONFIG_INVALID
    assert error.scope is ErrorScope.SOURCE
    assert error.retry is RetryHint.PERMANENT
    return error.message


def numbered_urls(count: int) -> list[str]:
    return [f"{START}{number}/" for number in range(count)]


def test_a_minimal_config_uses_the_defaults() -> None:
    assert parse_config({"start_urls": [START]}) == WebConfig(
        start_urls=(START,),
        include_prefixes=(),
        exclude_prefixes=(),
        login_url_prefixes=(),
        request_interval_seconds=1.0,
        max_pages=10_000,
        obey_robots=True,
    )


def test_every_url_is_kept_normalized() -> None:
    config = parse_config(
        {
            "start_urls": ["HTTPS://Wiki.Example:443/docs/%7ea/../index.html"],
            "include_prefixes": ["https://WIKI.example/docs/"],
            "exclude_prefixes": ["https://wiki.example/docs/old/./"],
            "login_url_prefixes": ["HTTP://Login.Example:80"],
            "request_interval_seconds": 2,
            "max_pages": 50,
            "obey_robots": False,
        }
    )

    assert config == WebConfig(
        start_urls=("https://wiki.example/docs/index.html",),
        include_prefixes=("https://wiki.example/docs/",),
        exclude_prefixes=("https://wiki.example/docs/old/",),
        login_url_prefixes=("http://login.example/",),
        request_interval_seconds=2.0,
        max_pages=50,
        obey_robots=False,
    )


def test_an_empty_include_prefixes_is_the_same_as_omitting_it() -> None:
    omitted = parse_config({"start_urls": ["https://wiki.example/docs"]})
    empty = parse_config({"start_urls": ["https://wiki.example/docs"], "include_prefixes": []})

    assert empty == omitted
    assert empty.scope.include_prefixes == ("https://wiki.example/docs/",)
    assert empty.scope.start_urls_in_scope == {"https://wiki.example/docs"}


@pytest.mark.parametrize("connector_config", [None, [], "start_urls", 1, [START]])
def test_the_config_must_be_an_object(connector_config: object) -> None:
    assert reason(connector_config) == "connector_config: オブジェクトでない"


@pytest.mark.parametrize("key", ["auth", "proxy", "start_url", "SECRET-KEY"])
def test_an_unknown_key_is_rejected_without_echoing_the_key(key: str) -> None:
    assert reason(config_with(**{key: {}})) == "connector_config: 未知の項目がある"


def test_start_urls_is_required() -> None:
    assert reason({}) == "start_urls: 必須の項目がない"


@pytest.mark.parametrize(
    ("item", "violation"),
    [
        ("start_urls", "文字列の配列でない"),
        ("include_prefixes", "文字列の配列でない"),
        ("exclude_prefixes", "文字列の配列でない"),
        ("login_url_prefixes", "文字列の配列でない"),
        ("request_interval_seconds", "数値でない"),
        ("max_pages", "整数でない"),
        ("obey_robots", "真偽値でない"),
    ],
)
def test_null_is_a_type_violation(item: str, violation: str) -> None:
    assert reason(config_with(**{item: None})) == f"{item}: {violation}"


@pytest.mark.parametrize(("item", "limit"), URL_LIST_LIMITS)
def test_url_lists_must_be_arrays_of_strings(item: str, limit: int) -> None:
    for value in (START, {"a": "b"}, (START,)):
        assert reason(config_with(**{item: value})) == f"{item}: 文字列の配列でない"
    assert reason(config_with(**{item: [START, 1]})) == f"{item}[1]: 文字列でない"


@pytest.mark.parametrize(("item", "limit"), URL_LIST_LIMITS)
def test_url_count_boundary(item: str, limit: int) -> None:
    # `include_prefixes` は起点を含まないと通らないので、1 件目を起点にする。
    urls = (
        [START, *numbered_urls(limit - 1)] if item == "include_prefixes" else numbered_urls(limit)
    )

    assert len(getattr(parse_config(config_with(**{item: urls})), item)) == limit
    too_many = reason(config_with(**{item: numbered_urls(limit + 1)}))
    assert too_many == f"{item}: {limit} 件を超えている"


def test_start_urls_must_not_be_empty() -> None:
    assert reason({"start_urls": []}) == "start_urls: 空の配列"


@pytest.mark.parametrize("value", [0.5, 1, 1.5, 60, 60.0])
def test_request_interval_accepts_numbers_in_range(value: float) -> None:
    config = parse_config(config_with(request_interval_seconds=value))

    assert config.request_interval_seconds == value
    assert type(config.request_interval_seconds) is float


@pytest.mark.parametrize(
    ("value", "violation"),
    [
        (True, "数値でない"),
        ("1", "数値でない"),
        ([1], "数値でない"),
        (0.49, "範囲外"),
        (60.01, "範囲外"),
        (0, "範囲外"),
        (-1, "範囲外"),
        (math.nan, "範囲外"),
        (math.inf, "範囲外"),
        (10**400, "範囲外"),
    ],
)
def test_invalid_request_intervals(value: object, violation: str) -> None:
    assert reason(config_with(request_interval_seconds=value)) == (
        f"request_interval_seconds: {violation}"
    )


@pytest.mark.parametrize("value", [1, 100_000])
def test_max_pages_accepts_the_boundaries(value: int) -> None:
    assert parse_config(config_with(max_pages=value)).max_pages == value


@pytest.mark.parametrize(
    ("value", "violation"),
    [
        (True, "整数でない"),
        (1.0, "整数でない"),
        (1.5, "整数でない"),
        ("10", "整数でない"),
        (0, "範囲外"),
        (100_001, "範囲外"),
    ],
)
def test_invalid_max_pages(value: object, violation: str) -> None:
    assert reason(config_with(max_pages=value)) == f"max_pages: {violation}"


@pytest.mark.parametrize("value", [True, False])
def test_obey_robots_accepts_booleans(value: bool) -> None:
    assert parse_config(config_with(obey_robots=value)).obey_robots is value


@pytest.mark.parametrize("value", [0, 1, "true", "false", [], {}])
def test_obey_robots_rejects_other_types(value: object) -> None:
    assert reason(config_with(obey_robots=value)) == "obey_robots: 真偽値でない"


# 3.2 の固定文の表の全行。UI デザイン仕様(`sources-v0.4.md` 2.3.4)が完全一致で照合する。
@pytest.mark.parametrize(
    ("connector_config", "message"),
    [
        (None, "connector_config: オブジェクトでない"),
        (config_with(extra=1), "connector_config: 未知の項目がある"),
        ({}, "start_urls: 必須の項目がない"),
        ({"start_urls": [1]}, "start_urls[0]: 文字列でない"),
        ({"start_urls": START}, "start_urls: 文字列の配列でない"),
        (config_with(obey_robots=1), "obey_robots: 真偽値でない"),
        ({"start_urls": [START] * 21}, "start_urls: 20 件を超えている"),
        ({"start_urls": []}, "start_urls: 空の配列"),
        (config_with(request_interval_seconds="1"), "request_interval_seconds: 数値でない"),
        (config_with(max_pages=1.5), "max_pages: 整数でない"),
        (config_with(max_pages=0), "max_pages: 範囲外"),
        ({"start_urls": [START + "a" * 2048]}, "start_urls[0]: 2048 バイトを超えている"),
        ({"start_urls": ["https://"]}, "start_urls[0]: URL の形式でない"),
        ({"start_urls": ["ftp://wiki.example/"]}, "start_urls[0]: http または https でない"),
        ({"start_urls": ["https://u@wiki.example/"]}, "start_urls[0]: ユーザー情報を含む"),
        ({"start_urls": [START + "#a"]}, "start_urls[0]: フラグメントを含む"),
        (config_with(exclude_prefixes=[START + "?a=1"]), "exclude_prefixes[0]: クエリを含む"),
        (
            {"start_urls": [START + "?token=x"]},
            "start_urls[0]: 秘密情報を含みうるパラメータを含む",
        ),
        ({"start_urls": [START + "?sid=x"]}, "start_urls[0]: セッション ID を含む"),
        ({"start_urls": ["http://localhost/"]}, "start_urls[0]: 接続できないホスト"),
        ({"start_urls": [START, START]}, "start_urls[1]: 重複している"),
        ({"start_urls": [START + "a.png"]}, "start_urls[0]: 範囲の外にある"),
    ],
)
def test_every_fixed_message(connector_config: object, message: str) -> None:
    assert reason(connector_config) == message


@pytest.mark.parametrize(
    ("file_system_config", "web_config"),
    [
        (None, None),
        ({"root": "/mnt", "extra": 1}, config_with(extra=1)),
        ({}, {}),
        ({"root": "/mnt", "include_patterns": "a"}, {"start_urls": "a"}),
        ({"root": "/mnt", "include_patterns": [1]}, {"start_urls": [1]}),
        ({"root": "/mnt", "follow_symlinks": 1}, config_with(obey_robots=1)),
        ({"root": "/mnt", "include_patterns": ["a"] * 101}, {"start_urls": [START] * 21}),
    ],
)
def test_common_messages_are_the_same_as_the_file_system_connector(
    file_system_config: object, web_config: object
) -> None:
    with pytest.raises(ConnectorError) as exc_info:
        parse_file_system_config(file_system_config, FileSystemSettings())
    file_system_violation = exc_info.value.message.split(": ", 1)[1]
    web_violation = reason(web_config).split(": ", 1)[1]

    # 件数の上限の数値だけは、項目ごとに違う。
    assert web_violation == file_system_violation.replace("100 件", "20 件")


def test_keys_are_checked_before_the_required_item_and_the_values() -> None:
    assert reason({"extra": 1}) == "connector_config: 未知の項目がある"
    assert reason({"max_pages": "x"}) == "start_urls: 必須の項目がない"


@pytest.mark.parametrize("position", range(len(ITEMS)))
def test_items_are_checked_in_the_order_of_the_design(position: int) -> None:
    # `position` より前の項目は正しく、以降の項目はすべて違反にする。
    valid = {item: getattr(parse_config({"start_urls": [START]}), item) for item in ITEMS}
    valid |= {item: list(value) for item, value in valid.items() if isinstance(value, tuple)}
    config = {
        item: valid[item] if index < position else "invalid" for index, item in enumerate(ITEMS)
    }

    assert reason(config).startswith(f"{ITEMS[position]}:")


def test_the_array_type_and_count_are_checked_before_the_elements() -> None:
    assert reason({"start_urls": [1] * 21}) == "start_urls: 20 件を超えている"


def test_elements_are_checked_in_the_order_of_the_index() -> None:
    assert reason({"start_urls": [START, "ftp://a/", 1]}) == (
        "start_urls[1]: http または https でない"
    )


def test_duplicates_are_reported_after_every_item_was_checked() -> None:
    assert reason({"start_urls": [START, START], "max_pages": 0}) == "max_pages: 範囲外"


def test_duplicates_are_compared_after_normalization() -> None:
    urls = [START, "https://wiki.example/other", "HTTPS://WIKI.EXAMPLE:443/docs/"]

    assert reason({"start_urls": urls}) == "start_urls[2]: 重複している"


@pytest.mark.parametrize(
    "urls",
    [
        ["https://wiki.example/docs", "https://wiki.example/docs/"],
        ["https://wiki.example/a?x=1&y=2", "https://wiki.example/a?y=2&x=1"],
    ],
)
def test_urls_that_stay_different_after_normalization_are_not_duplicates(
    urls: list[str],
) -> None:
    assert parse_config({"start_urls": urls}).start_urls == tuple(urls)


def test_duplicates_are_reported_before_the_scope() -> None:
    urls = [START + "a.png", START, START]

    assert reason({"start_urls": urls}) == "start_urls[2]: 重複している"


@pytest.mark.parametrize(
    "items",
    [
        {"exclude_prefixes": [START]},
        {"exclude_prefixes": ["https://wiki.example/"]},
        {"include_prefixes": ["https://wiki.example/other/"]},
        {"include_prefixes": ["https://other.example/docs/"]},
    ],
)
def test_a_start_url_outside_the_scope_is_rejected(items: dict[str, object]) -> None:
    assert reason(config_with(**items)) == "start_urls[0]: 範囲の外にある"


@pytest.mark.parametrize(
    "path",
    [
        "a.png",  # 対象外の拡張子
        "a.ZIP",
        "a/a/a/a/",  # 同じセグメントの繰り返し
        "/".join(f"s{number}" for number in range(33)),  # セグメントが多すぎる
    ],
)
def test_a_start_url_that_the_scope_rules_exclude_is_rejected(path: str) -> None:
    assert reason({"start_urls": [START + path]}) == "start_urls[0]: 範囲の外にある"


def test_the_scope_is_checked_in_the_order_of_the_index() -> None:
    urls = [START, START + "a.png", START + "b.png"]

    assert reason({"start_urls": urls}) == "start_urls[1]: 範囲の外にある"


def test_a_start_url_outside_the_derived_prefix_of_another_one_is_accepted() -> None:
    urls = ["https://wiki.example/docs", "https://other.example/a/index.html"]

    assert parse_config({"start_urls": urls}).start_urls == tuple(urls)


def test_validation_does_no_name_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise AssertionError("名前解決をした")

    monkeypatch.setattr(socket, "getaddrinfo", fail)

    parse_config(
        {
            "start_urls": ["https://wiki.example/", "http://10.0.0.1/", "http://127.1/"],
            "include_prefixes": ["https://wiki.example/", "http://10.0.0.1/", "http://127.1/"],
        }
    )
    assert reason({"start_urls": ["http://127.0.0.1/"]}) == "start_urls[0]: 接続できないホスト"
