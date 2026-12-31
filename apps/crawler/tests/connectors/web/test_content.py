"""MIME・メタデータ・大きさ(Web 設計書 9.1〜9.4・9.6・13.1 の `content`)。"""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from loreley_crawler.connectors.interface import ConnectorError, ErrorCategory
from loreley_crawler.connectors.web.content import (
    BuiltDocument,
    build_document,
    declared_body_size,
    ensure_within_limit,
    parse_source_updated_at,
    resolve_mime_type,
    size_hint_of,
)

PAGE_URL = "https://wiki.example/docs/page"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
FETCHED_AT = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


def build(
    received: bytes,
    *,
    url: str = PAGE_URL,
    mime_type: str = "text/html",
    content_type: str | None = None,
    last_modified: str | None = None,
) -> BuiltDocument:
    return build_document(
        received,
        url=url,
        mime_type=mime_type,
        content_type=content_type,
        last_modified=last_modified,
        fetched_at=FETCHED_AT,
    )


# --- mime_type --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("content_type", "mime_type"),
    [
        ("text/html", "text/html"),
        ("TEXT/HTML; charset=Shift_JIS", "text/html"),
        ("application/xhtml+xml", "text/html"),
        ("text/plain", "text/plain"),
        ("text/markdown", "text/markdown"),
        ("text/x-markdown", "text/x-markdown"),
        (" application/pdf ; x=y", "application/pdf"),
        (DOCX, DOCX),
        (XLSX.upper(), XLSX),
        (f"{PPTX}; x=y", PPTX),
        ("text/csv", "text/csv"),
        ("TEXT/CSV; charset=Shift_JIS", "text/csv"),
        ("application/csv", "text/csv"),
        ("text/comma-separated-values", "text/csv"),
        ("text/tab-separated-values", "text/tab-separated-values"),
        ("application/zip", None),
        ("application/vnd.ms-excel", None),
        ("image/png", None),
        ("application/json", None),
        ("application/octet-stream", None),
        ("", None),
        (None, None),
    ],
)
def test_the_mime_type_of_a_content_type(content_type: str | None, mime_type: str | None) -> None:
    assert resolve_mime_type(content_type, url=PAGE_URL) == mime_type


@pytest.mark.parametrize("content_type", [None, "application/octet-stream", "text/plain"])
@pytest.mark.parametrize(
    ("name", "mime_type"),
    [
        ("a.md", "text/markdown"),
        ("a.MarkDown", "text/markdown"),
        ("a.pdf", "application/pdf"),
        ("a.html", "text/html"),
        ("a.HTM", "text/html"),
        ("a.txt", "text/plain"),
        ("a.docx", DOCX),
        ("a.XLSX", XLSX),
        ("a.pptx", PPTX),
        ("a.csv", "text/csv"),
        ("a.Tsv", "text/tab-separated-values"),
        ("a.tar.md", "text/markdown"),
        (".md", "text/markdown"),
    ],
)
def test_an_unspecific_content_type_is_corrected_by_the_extension(
    content_type: str | None, name: str, mime_type: str
) -> None:
    assert resolve_mime_type(content_type, url=f"https://wiki.example/d/{name}?v=1") == mime_type


@pytest.mark.parametrize("url", ["https://a.example/pdf", "https://a.example/x.pdf/y"])
def test_only_the_extension_of_the_last_segment_corrects_the_type(url: str) -> None:
    assert resolve_mime_type(None, url=url) is None
    assert resolve_mime_type("text/plain", url=url) == "text/plain"


def test_the_query_is_not_an_extension() -> None:
    assert resolve_mime_type(None, url="https://a.example/get?file=a.pdf") is None
    assert resolve_mime_type(None, url="https://a.example/get?file=a.csv") is None


@pytest.mark.parametrize(
    ("content_type", "name", "mime_type"),
    [
        ("text/html", "a.docx", "text/html"),  # ログイン画面・エラー画面は申告に従う
        ("application/zip", "a.docx", None),
        ("application/vnd.ms-excel", "a.csv", None),
    ],
)
def test_the_extension_does_not_override_a_specific_content_type(
    content_type: str, name: str, mime_type: str | None
) -> None:
    assert resolve_mime_type(content_type, url=f"https://a.example/{name}") == mime_type


def test_a_specific_content_type_is_not_corrected() -> None:
    assert resolve_mime_type("text/html", url="https://a.example/a.pdf") == "text/html"
    assert resolve_mime_type("image/png", url="https://a.example/a.pdf") is None


# --- source_updated_at ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("last_modified", "expected"),
    [
        ("Wed, 21 Oct 2025 07:28:00 GMT", datetime(2025, 10, 21, 7, 28, tzinfo=UTC)),
        ("Wed, 21 Oct 2025 16:28:00 +0900", datetime(2025, 10, 21, 7, 28, tzinfo=UTC)),
        ("Tue, 01 Jan 1980 00:00:00 GMT", datetime(1980, 1, 1, tzinfo=UTC)),
        ("Sat, 19 Dec 2026 12:00:00 GMT", FETCHED_AT + timedelta(days=1)),
    ],
    ids=["gmt", "offset", "oldest", "latest"],
)
def test_a_valid_last_modified_is_converted_to_utc(last_modified: str, expected: datetime) -> None:
    parsed = parse_source_updated_at(last_modified, fetched_at=FETCHED_AT)

    assert parsed == expected
    assert parsed.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "last_modified",
    [
        None,
        "",
        "yesterday",
        "Wed, 32 Oct 2025 07:28:00 GMT",
        "Wed, 21 Oct 2025 07:28:00",  # タイムゾーンがない
        "Wed, 21 Oct 2025 07:28:00 -0000",  # 同上(UTC からの差が分からない)
        "Thu, 01 Jan 1970 00:00:00 GMT",
        "Mon, 31 Dec 1979 23:59:59 GMT",
        "Sat, 19 Dec 2026 12:00:01 GMT",
        "Thu, 01 Jan 99999999999 00:00:00 GMT",  # OverflowError
        "Fri, 31 Dec 9999 23:59:59 -2300",  # UTC にすると表せない
        "Thu, 01 Jan 2020 00:00:00 +99999999",
    ],
)
def test_a_missing_or_implausible_last_modified_is_none(last_modified: str | None) -> None:
    assert parse_source_updated_at(last_modified, fetched_at=FETCHED_AT) is None


def test_the_upper_bound_follows_the_time_of_the_fetch_in_any_timezone() -> None:
    fetched_at = FETCHED_AT.astimezone(timezone(timedelta(hours=9)))

    assert parse_source_updated_at("Sat, 19 Dec 2026 12:00:00 GMT", fetched_at=fetched_at)
    assert parse_source_updated_at("Sat, 19 Dec 2026 12:00:01 GMT", fetched_at=fetched_at) is None


# --- 原本とメタデータ -------------------------------------------------------------------------


def test_the_metadata_of_an_html_page() -> None:
    received = '<title>手順書</title><a href="/next">n</a>'.encode("cp932")

    built = build(
        received,
        content_type='text/html; charset="Shift_JIS"',
        last_modified="Wed, 21 Oct 2025 07:28:00 GMT",
    )

    assert built.document.content == '<title>手順書</title><a href="/next">n</a>'.encode()
    assert built.document.metadata.title == "手順書"
    assert built.document.metadata.mime_type == "text/html"
    assert built.document.metadata.source_updated_at == datetime(2025, 10, 21, 7, 28, tzinfo=UTC)
    assert built.document.metadata.url == PAGE_URL
    assert built.document.metadata.path is None
    assert built.html is not None
    assert built.html.links == ("/next",)


def test_the_charset_of_the_content_type_is_used() -> None:
    built = build(
        b"\xa4\xa4", mime_type="text/plain", content_type="text/plain; a=b; Charset=EUC-JP"
    )

    assert built.document.content == "い".encode()


@pytest.mark.parametrize("mime_type", ["text/plain", "text/markdown", "text/x-markdown"])
def test_text_is_converted_and_is_not_parsed_as_html(mime_type: str) -> None:
    built = build("<title>x</title>日本".encode("cp932"), mime_type=mime_type)

    assert built.document.content == "<title>x</title>日本".encode()
    assert built.html is None
    assert built.document.metadata.title == "page"


@pytest.mark.parametrize("mime_type", ["text/csv", "text/tab-separated-values"])
@pytest.mark.parametrize("encoding", ["cp932", "utf-16", "utf-8-sig"])
def test_delimited_text_is_converted_to_utf8(mime_type: str, encoding: str) -> None:
    built = build("名前,部署\r\n山田,営業\r\n".encode(encoding), mime_type=mime_type)

    assert built.document.content == "名前,部署\r\n山田,営業\r\n".encode()
    assert built.html is None
    assert built.document.metadata.title == "page"


def test_a_meta_charset_inside_a_csv_is_not_used() -> None:
    text = '<meta charset="euc-jp">,日本'

    built = build(text.encode("cp932"), mime_type="text/csv")

    assert built.document.content == text.encode()


@pytest.mark.parametrize("mime_type", ["application/pdf", DOCX, XLSX, PPTX])
def test_a_binary_document_is_not_converted(mime_type: str) -> None:
    received = "日本".encode("cp932")

    built = build(received, mime_type=mime_type)

    assert built.document.content == received
    assert built.html is None


def test_an_undecodable_page_keeps_the_received_bytes_and_still_yields_links() -> None:
    received = b'<title>t</title><p>\xff\x80\xfd</p><a href="/next">n</a>'

    built = build(received)

    assert built.document.content == received
    assert built.html is not None
    assert built.html.links == ("/next",)
    assert built.document.metadata.title == "t"


def test_the_parse_failure_is_reported_to_the_caller() -> None:
    built = build(b"<div>" * 300)

    assert built.html is not None
    assert built.html.parse_failed


def test_the_same_input_gives_the_same_document() -> None:
    received = "<title>日本語</title>".encode("cp932")

    assert build(received).document == build(received).document


@pytest.mark.parametrize(
    ("url", "title"),
    [
        ("https://wiki.example/docs/page", "page"),
        ("https://wiki.example/docs/dir/?x=a/b", "dir"),
        ("https://wiki.example/docs/%E6%89%8B%E9%A0%86.md", "手順.md"),
        ("https://wiki.example/docs/%93%FA.md", "%93%FA.md"),
        ("https://wiki.example/docs/a%0A%20b", "a b"),
        ("https://wiki.example/docs/%20", "wiki.example"),
        ("https://wiki.example:8443/", "wiki.example"),
    ],
)
def test_the_title_without_an_html_title(url: str, title: str) -> None:
    assert build(b"<p>x</p>", url=url).document.metadata.title == title


@pytest.mark.parametrize(
    ("received", "url"),
    [
        (f"<title>{'あ' * 600}</title>".encode(), PAGE_URL),
        (b"<p>x</p>", "https://wiki.example/" + "a" * 600),
    ],
    ids=["html-title", "path-segment"],
)
def test_the_title_is_cut_at_512_characters(received: bytes, url: str) -> None:
    assert len(build(received, url=url).document.metadata.title) == 512


# --- size_hint と上限 -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("content_encoding", "content_length", "size"),
    [
        (None, "0", 0),
        (None, "123", 123),
        ("gzip", "123", None),
        ("identity", "123", None),
        (None, None, None),
        (None, "-1", None),
        (None, "1.5", None),
        (None, "\uff11\uff12", None),  # 全角の数字
        (None, "1, 1", None),
    ],
)
def test_the_declared_body_size(
    content_encoding: str | None, content_length: str | None, size: int | None
) -> None:
    declared = declared_body_size(content_encoding=content_encoding, content_length=content_length)

    assert declared == size


def test_the_size_hint_of_a_cached_page_is_the_converted_size() -> None:
    hint = size_hint_of(
        "text/html", cached_num_bytes=30, content_encoding="gzip", content_length="7"
    )

    assert hint == 30


@pytest.mark.parametrize(
    ("mime_type", "content_encoding", "size_hint"),
    [
        ("application/pdf", None, 100),
        ("application/pdf", "gzip", None),
        (DOCX, None, 100),
        (XLSX, None, 100),
        (PPTX, None, 100),
        (DOCX, "gzip", None),
        ("text/csv", None, None),
        ("text/tab-separated-values", None, None),
        ("text/plain", None, None),
        ("text/markdown", None, None),
        ("text/html", None, None),  # 保持できなかった HTML
    ],
)
def test_the_size_hint_of_content_that_is_not_cached(
    mime_type: str, content_encoding: str | None, size_hint: int | None
) -> None:
    hint = size_hint_of(
        mime_type,
        cached_num_bytes=None,
        content_encoding=content_encoding,
        content_length="100",
    )

    assert hint == size_hint


def test_the_limit_applies_to_the_converted_size() -> None:
    received = ("ｱ" * 10).encode("cp932")  # 10 バイトが UTF-8 では 30 バイトになる

    content = build(received, mime_type="text/plain").document.content

    ensure_within_limit(len(content), 30)
    with pytest.raises(ConnectorError) as raised:
        ensure_within_limit(len(content), 29)
    assert raised.value.category is ErrorCategory.OVERSIZE
