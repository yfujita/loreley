"""URL の正規化のゴールデンテスト(Web 設計書 5.2・13.1 の `urls`)。

入力と期待値は `test_urls_golden.json`。期待値が変わる変更は、既存の文書の `external_id` を
変えるので、`URL_RULE_VERSION` の扱いと合わせて判断する(5.1)。
"""

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from loreley_crawler.connectors.web import urls
from loreley_crawler.connectors.web.urls import (
    LinkBase,
    NormalizedUrl,
    link_base_of,
    normalize_link,
    normalize_url,
)
from loreley_crawler.documents import apply_external_id_rules

GOLDEN = json.loads((Path(__file__).parent / "test_urls_golden.json").read_text(encoding="utf-8"))
ABSOLUTE_CASES: list[dict[str, Any]] = GOLDEN["absolute"]
LINK_CASES: list[dict[str, Any]] = GOLDEN["links"]


def rule_of(case: dict[str, Any]) -> str:
    return case["rule"]


def expected_result(case: dict[str, Any]) -> NormalizedUrl | None:
    if case["expected"] is None:
        return None
    return NormalizedUrl(case["expected"], case.get("removed_session_id", False))


def normalized_outputs() -> list[str]:
    return [case["expected"] for case in ABSOLUTE_CASES + LINK_CASES if case["expected"]]


def test_the_golden_table_is_for_the_current_rule_version() -> None:
    assert GOLDEN["url_rule_version"] == urls.URL_RULE_VERSION == 1


@pytest.mark.parametrize("case", ABSOLUTE_CASES, ids=rule_of)
def test_normalize_url(case: dict[str, Any]) -> None:
    assert normalize_url(case["input"]) == expected_result(case)


@pytest.mark.parametrize("case", LINK_CASES, ids=rule_of)
def test_normalize_link(case: dict[str, Any]) -> None:
    assert normalize_link(case["base"], case["reference"]) == expected_result(case)


@pytest.mark.parametrize("output", normalized_outputs())
def test_normalization_is_idempotent(output: str) -> None:
    # セッション ID は 1 回目で除き終わっている。
    again = NormalizedUrl(output, removed_session_id=False)

    assert normalize_url(output) == again
    assert normalize_link("https://base.example/", output) == again


@pytest.mark.parametrize("output", normalized_outputs())
def test_normalized_url_passes_the_external_id_rules_unchanged(output: str) -> None:
    assert "\\" not in output
    assert apply_external_id_rules(output) == output


def test_urlsplit_alone_reads_a_backslash_differently_from_browsers() -> None:
    parts = urlsplit("http://a.example\\@b.example/")

    assert (parts.hostname, parts.username) == ("b.example", "a.example\\")


def test_backslash_is_replaced_before_the_host_is_decided() -> None:
    normalized = normalize_url("http://a.example\\@b.example/")

    assert normalized is not None
    assert urlsplit(normalized.url).hostname == "a.example"


def test_a_remaining_backslash_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    # 置き換えに誤りがあった場合の防御の重ね(5.2 の規則 1)。
    monkeypatch.setattr(urls, "replace_backslashes", lambda url: url)

    assert normalize_url("https://wiki.example/a\\b") is None


PAGE = "https://wiki.example/docs/page"
PAGE_BASE = LinkBase(PAGE)
NO_RELATIVE_LINKS = LinkBase(url=None)
ONLY_NETWORK_PATHS = LinkBase(url=None, network_path_scheme="https")


@pytest.mark.parametrize(
    ("base_href", "expected"),
    [
        (None, PAGE_BASE),
        ("/other/", LinkBase("https://wiki.example/other/")),
        (" \thttp://elsewhere.example/a\nb/ ", LinkBase("http://elsewhere.example/ab/")),
        # ブラウザが無視する値
        ("data:text/html,x", PAGE_BASE),
        (" \njava\tscript:void(0)", PAGE_BASE),
        ("JavaScript:void(0)", PAGE_BASE),
        ("https://[broken", PAGE_BASE),
        ("ftp://[broken", PAGE_BASE),
        ("https://wiki.example:abc/", PAGE_BASE),
        ("https://wiki.example:65536/", PAGE_BASE),
        ("https://a b.example/", PAGE_BASE),
        ("https://:443/", PAGE_BASE),
        # 解釈できるが、http・https でない
        ("ftp://files.example/manual/", NO_RELATIVE_LINKS),
        ("mailto:someone@example.com", NO_RELATIVE_LINKS),
        # 解釈できるが、正規化できない http・https
        ("https://bücher.example/", ONLY_NETWORK_PATHS),
        ("//bücher.example/", ONLY_NETWORK_PATHS),
        ("\\\\bücher.example\\x", ONLY_NETWORK_PATHS),
        ("https://user@wiki.example/", ONLY_NETWORK_PATHS),
        ("..;x=1/", ONLY_NETWORK_PATHS),
        ("http://bücher.example/", LinkBase(url=None, network_path_scheme="http")),
    ],
)
def test_link_base_of(base_href: str | None, expected: LinkBase) -> None:
    assert link_base_of(PAGE, base_href) == expected


@pytest.mark.parametrize(
    "reference", ["page.html", "", "#top", "?q=1", "/root", "https:page.html", "ftp://a.example/x"]
)
@pytest.mark.parametrize("base", [NO_RELATIVE_LINKS, ONLY_NETWORK_PATHS])
def test_an_unusable_base_takes_no_relative_reference(base: LinkBase, reference: str) -> None:
    assert base.resolve(reference) is None


@pytest.mark.parametrize("base", [NO_RELATIVE_LINKS, ONLY_NETWORK_PATHS])
def test_an_unusable_base_keeps_absolute_urls(base: LinkBase) -> None:
    resolved = base.resolve(" http://other.example/a\n;jsessionid=v ")

    assert resolved == NormalizedUrl("http://other.example/a", removed_session_id=True)


@pytest.mark.parametrize("reference", ["//other.example/x", "\\\\other.example\\x"])
def test_a_network_path_takes_the_scheme_of_the_base(reference: str) -> None:
    expected = NormalizedUrl("https://other.example/x", removed_session_id=False)

    assert ONLY_NETWORK_PATHS.resolve(reference) == expected
    assert NO_RELATIVE_LINKS.resolve(reference) is None
