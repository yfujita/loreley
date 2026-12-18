"""HTML からの抽出と、解析の失敗の検知(Web 設計書 6.1・6.3・13.1 の `html_links`)。"""

import pytest

from loreley_crawler.connectors.web.html_links import (
    HtmlPage,
    RobotsDirectives,
    parse_html,
    parse_robots_directives,
)

# libxml2(`huge_tree` 無効)の上限の境界(スパイク CW-U-28 の実測)。
TEXT_BYTES_OVER_THE_LIMIT = 10_000_000
TEXT_BYTES_WITHIN_THE_LIMIT = 9_999_900
# `html`・`body` を含めて深さ 256 までは解析できる。
NESTED_ELEMENTS_WITHIN_THE_LIMIT = 254


def parse(html: str) -> HtmlPage:
    return parse_html(html.encode())


def between_links(middle: str) -> str:
    return f'<html><body><a href="/first">f</a>{middle}<a href="/after">a</a></body></html>'


# --- リンクと base ----------------------------------------------------------------------------


def test_the_links_of_the_target_elements_are_returned_in_document_order() -> None:
    page = parse(
        '<html><head><link rel="next" href="/link-next">'
        '<meta http-equiv="refresh" content="5; url=/refresh"></head><body>'
        '<a href="/a">a</a><map><area href="/area"></map>'
        '<iframe src="/iframe"></iframe><a href="/a">again</a></body></html>'
    )

    assert page.links == ("/link-next", "/refresh", "/a", "/area", "/iframe", "/a")
    assert not page.parse_failed


def test_frames_are_links() -> None:
    assert parse('<frameset><frame src="/f1"><frame src="/f2"></frameset>').links == ("/f1", "/f2")


@pytest.mark.parametrize(
    ("relations", "is_followed"),
    [
        ("next", True),
        ("PREV", True),
        ("alternate", True),
        ("alternate nofollow", True),
        ("stylesheet", False),
        ("canonical", False),
        ("nextpage", False),
        ("", False),
    ],
)
def test_link_elements_are_followed_only_for_some_relations(
    relations: str, is_followed: bool
) -> None:
    page = parse(f'<head><link rel="{relations}" href="/x"></head>')

    assert page.links == (("/x",) if is_followed else ())


def test_attribute_values_are_returned_as_written() -> None:
    page = parse(
        '<a HREF="../a.html?x=1&amp;y=2#top">a</a><a href="  /sp\t ">b</a>'
        '<a href="..\\w.html">c</a><a href="//other.example/日本">d</a><a href="">e</a>'
        '<a name="no-href">f</a><a rel="nofollow" href="/nofollow">g</a>'
    )

    assert page.links == (
        "../a.html?x=1&y=2#top",
        "  /sp\t ",
        "..\\w.html",
        "//other.example/日本",
        "",
        "/nofollow",
    )


@pytest.mark.parametrize(
    "href",
    [
        "javascript:void(0)",
        "JavaScript:alert(1)",
        "  javascript:x",
        "java\tscript:x",
        "&#x1;javascript:x",
        "mailto:a@example.com",
        "data:text/html,x",
        "tel:0312345678",
        "ftp://example.com/",
    ],
)
def test_other_schemes_than_http_are_dropped(href: str) -> None:
    assert parse(f'<a href="{href}">x</a>').links == ()


@pytest.mark.parametrize(
    "href", ["http://a.example/", "HTTPS://a.example/", "a/b:c", "?q=a:b", "#a:b"]
)
def test_http_urls_and_relative_references_are_kept(href: str) -> None:
    assert parse(f'<a href="{href}">x</a>').links == (href,)


@pytest.mark.parametrize(
    ("content", "url"),
    [
        ("0; url=/n", "/n"),
        ("0;URL='/n'", "/n"),
        ('5 , Url = "/n" ', "/n"),
        ("0.5 url=/n  ", "/n"),
        ("url=/n", "/n"),
        ("0; url='/n' junk", "/n"),
        ("0; url=/n?url=/m", "/n?url=/m"),
    ],
)
def test_the_url_of_a_meta_refresh_is_a_link(content: str, url: str) -> None:
    attribute = content.replace('"', "&quot;")

    assert parse(f'<meta HTTP-EQUIV="Refresh" content="{attribute}">').links == (url,)


def test_a_meta_refresh_with_a_long_run_of_spaces_is_read_in_linear_time() -> None:
    padding = " " * 100_000

    assert parse(f'<meta http-equiv="refresh" content="{padding}x">').links == ()


@pytest.mark.parametrize(
    "content", ["5", "", "0; url=", "0; url=''", "0; /n?myurl=/m", "0; url=javascript:x"]
)
def test_a_meta_refresh_without_a_followable_url_is_not_a_link(content: str) -> None:
    assert parse(f'<meta http-equiv="refresh" content="{content}">').links == ()


def test_only_the_first_base_with_href_is_used() -> None:
    page = parse('<head><base target="_blank"><base href="/b1/"><base href="/b2/"></head>')

    assert page.base_href == "/b1/"
    assert page.links == ()


def test_without_base_there_is_no_base_href() -> None:
    assert parse("<p>x</p>").base_href is None


@pytest.mark.parametrize(
    "html",
    [
        '<html></html><a href="/l">x</a>',
        '<html><body></body></html><!-- c --><a href="/l">x</a>',
        '<!-- c --><html></html>text<a href="/l">x</a>',
    ],
)
def test_links_after_the_closing_html_tag_are_not_lost(html: str) -> None:
    """libxml2 はこれらを根の兄弟の木に置く。"""
    page = parse(html)

    assert page.links == ("/l",)
    assert not page.parse_failed


def test_links_before_and_after_the_closing_html_tag_keep_the_document_order() -> None:
    page = parse('<a href="/1">1</a></html><!-- c --><html><a href="/2">2</a>')

    assert page.links == ("/1", "/2")


def test_a_page_with_many_elements_is_processed_in_linear_time() -> None:
    """要素数の 2 乗の時間がかかる辿り方だと、この件数は終わらない(実測で数十分以上)。"""
    elements = '<a href="/a">x</a><link rel="next" href="/b"><iframe src="/c"></iframe>' * 100_000

    page = parse(f"<body>{elements}</body></html><a href='/last'>z</a>")

    assert len(page.links) == 300_001
    assert page.links[-1] == "/last"


# --- title と meta robots ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("html", "title"),
    [
        ("<title>  a\n\t b　c  </title>", "a b c"),
        ("<title>A &amp; B</title>", "A & B"),
        ("<title>a <b>x</b></title>", "a <b>x</b>"),
        ("<title>first</title><title>second</title>", "first"),
        ("<title></title><title>second</title>", None),
        ("<title>   </title>", None),
        ("<p>no title</p>", None),
    ],
)
def test_the_title(html: str, title: str | None) -> None:
    assert parse(html).title == title


@pytest.mark.parametrize(
    ("value", "noindex", "nofollow"),
    [
        ("noindex", True, False),
        ("nofollow", False, True),
        ("none", True, True),
        (" NoIndex , NOFOLLOW ", True, True),
        ("index, follow", False, False),
        ("noarchive", False, False),
        ("", False, False),
    ],
)
def test_robots_directives(value: str, noindex: bool, nofollow: bool) -> None:
    assert parse_robots_directives(value) == RobotsDirectives(noindex, nofollow)


@pytest.mark.parametrize("name", ["robots", "ROBOTS", "Loreley-Crawler"])
def test_meta_robots_addressed_to_all_or_to_this_crawler(name: str) -> None:
    page = parse(f'<meta name="{name}" content="noindex">')

    assert page.robots == RobotsDirectives(noindex=True)


def test_meta_robots_addressed_to_another_crawler_is_ignored() -> None:
    assert parse('<meta name="googlebot" content="none">').robots == RobotsDirectives()


def test_multiple_meta_robots_are_combined() -> None:
    page = parse(
        '<meta name="robots" content="noindex"><meta name="loreley-crawler" content="nofollow">'
    )

    assert page.robots == RobotsDirectives(noindex=True, nofollow=True)


# --- 文字コード -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "meta",
    [
        '<meta charset="shift_jis">',
        '<meta http-equiv="Content-Type" content="text/html; charset=EUC-JP">',
    ],
)
def test_utf8_input_with_an_outdated_meta_charset_is_read_as_utf8(meta: str) -> None:
    page = parse(f'<html><head>{meta}<title>日本語</title></head><a href="/ページ">x</a></html>')

    assert page.title == "日本語"
    assert page.links == ("/ページ",)


# --- 解析の失敗の検知 -------------------------------------------------------------------------


def assert_truncated(html: str) -> None:
    page = parse(html)
    # 前提: 末尾のリンクが失われている(上限が変わったら、境界値を測り直す)
    assert "/after" not in page.links
    assert page.parse_failed


def assert_complete(html: str) -> None:
    page = parse(html)
    assert "/after" in page.links
    assert not page.parse_failed


@pytest.mark.parametrize(
    "middle",
    [
        "<p>{}</p>",
        "{}",
        "<script>{}</script>",
        "<!--{}-->",
        '<a title="{}">x</a>',
    ],
    ids=["paragraph", "body", "script", "comment", "attribute"],
)
def test_a_huge_text_fails_the_parse(middle: str) -> None:
    assert_truncated(between_links(middle.format("a" * TEXT_BYTES_OVER_THE_LIMIT)))


def test_a_text_within_the_limit_is_parsed() -> None:
    assert_complete(between_links(f"<p>{'a' * TEXT_BYTES_WITHIN_THE_LIMIT}</p>"))


@pytest.mark.parametrize("tag", ["div", "span", "b"])
def test_too_deep_nesting_fails_the_parse(tag: str) -> None:
    depth = NESTED_ELEMENTS_WITHIN_THE_LIMIT + 1

    assert_truncated(between_links(f"<{tag}>" * depth + "x" + f"</{tag}>" * depth))


def test_nesting_within_the_limit_is_parsed() -> None:
    depth = NESTED_ELEMENTS_WITHIN_THE_LIMIT

    assert_complete(between_links("<div>" * depth + "x" + "</div>" * depth))


def test_many_unclosed_elements_fail_the_parse() -> None:
    assert_truncated(between_links("<b>" * 300))


def test_a_truncation_after_many_ordinary_errors_is_still_detected() -> None:
    """libxml2 はエラーの記録を 100 件で打ち切るが、致命的なエラーは残る。"""
    ordinary_errors = "</p></b><foo></bar>" * 500

    assert_truncated(between_links(ordinary_errors + "<div>" * 300))


@pytest.mark.parametrize(
    "middle",
    [
        "<div><p>text<div><span>x",
        "<b><i>text</b></i>",
        "</div></p></span>text</b>" * 100,
        '<a href="/1"><a href="/2">x</a></a>',
        "<table><div>x</div><tr><td>y</table>",
        "<foo>x</foo><o:p>z</o:p>",
        "&#xZZ; &#0; &#99999999; &notanentity; &amp &lt &#xD800;",
        "a < b && c > d <3 <>",
        "<?php echo 1; ?><![CDATA[ x ]]>",
        "a\x00b\x01\x0b",
        "<p>x" * 1000,
        "<li>x" * 1000,
    ],
)
def test_ordinary_broken_html_is_not_a_failure(middle: str) -> None:
    assert_complete(between_links(middle))


def test_invalid_utf8_bytes_are_not_a_failure() -> None:
    page = parse_html(b'<a href="/x">\xff\xfe\xc3\x28</a>')

    assert page.links == ("/x",)
    assert not page.parse_failed


@pytest.mark.parametrize(
    "content",
    [b"", b" \n\t", b"<!DOCTYPE html>", b"<!-- c -->", b"<?xml version='1.0'?>", b"</p>"],
)
def test_a_page_without_any_element_is_an_empty_page_not_a_failure(content: bytes) -> None:
    assert parse_html(content) == HtmlPage(None, (), None, RobotsDirectives(), False)
