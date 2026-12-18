"""URL の表示形(Web 設計書 8.5・10.2・13.1 の `redaction`)。"""

import pytest

from loreley_crawler.connectors.web.redaction import to_display_url


@pytest.mark.parametrize(
    ("url", "displayed"),
    [
        ("https://wiki.example/docs/a", "https://wiki.example/docs/a"),
        ("https://wiki.example:8443/", "https://wiki.example:8443/"),
        ("http://[fd00::a]:8080/a", "http://[fd00::a]:8080/a"),
        ("https://wiki.example/a?token=abc&x=1", "https://wiki.example/a?…"),
        ("https://wiki.example/a?", "https://wiki.example/a"),
        ("https://wiki.example/a#secret", "https://wiki.example/a"),
        ("https://user:pw@wiki.example/a", "https://wiki.example/a"),
        ("https://user:p@w@wiki.example:8443/a", "https://wiki.example:8443/a"),
        ("https://wiki.example/a;jsessionid=abc;v=1/b;x", "https://wiki.example/a;…/b;…"),
    ],
)
def test_to_display_url(url: str, displayed: str) -> None:
    assert to_display_url(url) == displayed


@pytest.mark.parametrize(
    "url",
    [
        "/login?token=abc",
        "mailto:user@wiki.example",
        "javascript:alert('abc')",
        "http://[abc]/",
        "http://user:pa/ss@wiki.example/",
        "http://user:pa?ss@wiki.example/",
        # 正規化していない URL は、パラメータがホストの側に入ることがある。
        "https://wiki.example\\a;token=SECRET/x",
        "https://wiki.example;token=SECRET/x",
        "https://wiki.example%3Btoken=SECRET/x",
        "http://[fd00::a];token=SECRET/x",
        "",
    ],
)
def test_url_that_cannot_be_displayed_safely(url: str) -> None:
    assert to_display_url(url) == "(表示できない URL)"


def test_truncated_to_200_characters() -> None:
    url = "https://wiki.example/" + "a" * 300

    assert to_display_url(url) == url[:200]


def test_control_characters_and_surrogates_are_made_printable() -> None:
    displayed = to_display_url("https://wiki.example/a\x00\x1b\udc80")

    assert displayed == "https://wiki.example/a\\x00\\x1b�"


def test_escaped_result_stays_within_the_limit() -> None:
    url = "https://wiki.example/" + "\x00" * 100

    assert len(to_display_url(url)) <= 200
