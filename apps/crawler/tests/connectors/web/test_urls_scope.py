"""範囲の判定・既定の接頭辞・形の規則・対象外の拡張子(Web 設計書 4.1・6.2・6.5)。"""

import pytest

from loreley_crawler.connectors.web.urls import (
    CrawlScope,
    Exclusion,
    create_scope,
    derive_default_prefix,
    find_exclusion,
    normalize_url,
)

BASE = "https://wiki.example/docs/"


def scope_of(
    include: list[str] | None = None,
    exclude: list[str] | None = None,
    start_urls: list[str] | None = None,
) -> CrawlScope:
    return create_scope(
        start_urls=start_urls or [BASE],
        include_prefixes=include or [],
        exclude_prefixes=exclude or [],
    )


# 設計書 4.1 の表の全行。
@pytest.mark.parametrize(
    ("start_url", "prefix"),
    [
        ("https://wiki.example/docs/index.html", "https://wiki.example/docs/"),
        ("https://wiki.example/docs/", "https://wiki.example/docs/"),
        ("https://wiki.example/docs", "https://wiki.example/docs/"),
        ("https://wiki.example/docs?x=1", "https://wiki.example/docs/"),
        ("https://wiki.example/", "https://wiki.example/"),
        ("https://wiki.example/docs/v1.2", "https://wiki.example/docs/"),
        ("https://wiki.example/wiki/Main_Page", "https://wiki.example/wiki/Main_Page/"),
    ],
)
def test_derive_default_prefix(start_url: str, prefix: str) -> None:
    assert derive_default_prefix(start_url) == prefix
    assert find_exclusion(start_url, scope_of(start_urls=[start_url])) is None


@pytest.mark.parametrize(
    ("url", "exclusion"),
    [
        ("https://wiki.example/docs", None),  # 起点そのもの
        ("https://wiki.example/docs/a", None),
        ("https://wiki.example/docs?x=1", Exclusion.NOT_INCLUDED),
        ("https://wiki.example/docsx", Exclusion.NOT_INCLUDED),
        ("https://wiki.example/Docs/a", Exclusion.NOT_INCLUDED),
        ("https://wiki.example/", Exclusion.NOT_INCLUDED),
        ("http://wiki.example/docs/a", Exclusion.NOT_INCLUDED),
        ("https://wiki.example:8443/docs/a", Exclusion.NOT_INCLUDED),
        ("https://wiki.example./docs/a", Exclusion.NOT_INCLUDED),
        ("https://wiki.example.evil.example/docs/a", Exclusion.NOT_INCLUDED),
    ],
)
def test_derived_scope(url: str, exclusion: Exclusion | None) -> None:
    scope = scope_of(start_urls=["https://wiki.example/docs"])

    assert find_exclusion(url, scope) is exclusion


def test_each_start_url_adds_its_prefix() -> None:
    scope = scope_of(start_urls=[BASE, "https://other.example/a/b.html"])

    assert find_exclusion("https://other.example/a/c", scope) is None
    assert find_exclusion(f"{BASE}c", scope) is None


def test_include_prefixes_replace_the_derived_ones() -> None:
    scope = scope_of(include=["https://wiki.example/wiki/"])

    assert find_exclusion("https://wiki.example/wiki/a", scope) is None
    # 起点そのものも、指定した接頭辞の外なら範囲外。
    assert find_exclusion(BASE, scope) is Exclusion.NOT_INCLUDED


def test_exclude_prefixes_win_over_include_and_start_urls() -> None:
    scope = scope_of(exclude=[BASE])

    assert find_exclusion(BASE, scope) is Exclusion.EXCLUDED_PREFIX
    assert find_exclusion(f"{BASE}a", scope) is Exclusion.EXCLUDED_PREFIX


def test_exclude_prefix_matches_from_the_head() -> None:
    scope = scope_of(exclude=[f"{BASE}old/"])

    assert find_exclusion(f"{BASE}old/a", scope) is Exclusion.EXCLUDED_PREFIX
    assert find_exclusion(f"{BASE}older", scope) is None


def url_of_length(length: int) -> str:
    return BASE + "a" * (length - len(BASE))


@pytest.mark.parametrize(
    ("url", "exclusion"),
    [
        (url_of_length(2048), None),
        (url_of_length(2049), Exclusion.URL_TOO_LONG),
        # `docs` を含めて 32 セグメント。末尾の `/` と `//` の空は数えない。
        (BASE + "".join(f"s{i}/" for i in range(31)), None),
        (BASE + "/".join(f"s{i}" for i in range(31)) + "//", None),
        (BASE + "/".join(f"s{i}" for i in range(32)), Exclusion.TOO_MANY_SEGMENTS),
        (BASE + "a/a/a/b", None),
        (BASE + "a/a/a/a", Exclusion.REPEATED_SEGMENT),
        (BASE + "a/b/a/b/a/b/a/b", Exclusion.REPEATED_SEGMENT),
        (BASE + "a////b", None),
    ],
)
def test_form_rules(url: str, exclusion: Exclusion | None) -> None:
    assert find_exclusion(url, scope_of()) is exclusion


# 設計書 6.2 の一覧。見比べやすいように、空白区切りのまま持つ。
EXCLUDED_EXTENSIONS = (  # noqa: SIM905
    ".png .jpg .jpeg .gif .svg .webp .ico .bmp .tif .tiff .css .js .mjs .map "
    ".woff .woff2 .ttf .otf .eot .zip .gz .tgz .tar .7z .rar .exe .dmg .iso .jar "
    ".mp4 .mov .avi .webm .mp3 .wav .ogg"
).split()


@pytest.mark.parametrize("extension", EXCLUDED_EXTENSIONS)
def test_excluded_extension(extension: str) -> None:
    for url in [f"{BASE}a{extension}", f"{BASE}a{extension.upper()}?v=1"]:
        assert find_exclusion(url, scope_of()) is Exclusion.EXTENSION


@pytest.mark.parametrize(
    "path",
    [
        "a.pdf",
        "a.txt",
        "a.md",
        "a.html",
        "png",
        "a.png/",
        "a.png/b",
        "view?file=a.png",
        "a.json",
    ],
)
def test_extension_that_is_requested(path: str) -> None:
    assert find_exclusion(BASE + path, scope_of()) is None


@pytest.mark.parametrize(
    ("url", "exclusion"),
    [
        ("https://other.example/a.png?token=x", Exclusion.NOT_INCLUDED),
        (f"{BASE}old/a.png?token=x", Exclusion.EXCLUDED_PREFIX),
        (f"{BASE}a/a/a/a.png?token=x", Exclusion.CREDENTIAL_PARAMETER),
        (url_of_length(2049) + "/a/a/a/a.png", Exclusion.URL_TOO_LONG),
        (BASE + "a/" * 32 + "a.png", Exclusion.TOO_MANY_SEGMENTS),
        (BASE + "a/a/a/a/a.png", Exclusion.REPEATED_SEGMENT),
    ],
)
def test_the_first_matching_rule_is_reported(url: str, exclusion: Exclusion) -> None:
    assert find_exclusion(url, scope_of(exclude=[f"{BASE}old/"])) is exclusion


# 符号化やセッション ID で隠れた `..` が、接頭辞の照合をすり抜けないこと(5.2 の規則 6 の順序)。
@pytest.mark.parametrize(
    "path",
    ["%2e%2e/c", "%2E%2E/c", "..;jsessionid=x/c", ".%2e/c"],
)
def test_hidden_parent_segment_leaves_the_prefix(path: str) -> None:
    normalized = normalize_url(f"https://wiki.example/a/b/{path}")
    assert normalized is not None

    scope = scope_of(include=["https://wiki.example/a/b/"])

    assert normalized.url == "https://wiki.example/a/c"
    assert find_exclusion(normalized.url, scope) is Exclusion.NOT_INCLUDED
