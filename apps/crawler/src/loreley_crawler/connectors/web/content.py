"""応答のヘッダと本文から、原本とメタデータを作る(Web 設計書 9.1〜9.4・9.6)。

URL は正規化済みの最終 URL(`external_id`)を受け取る。
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import unquote_to_bytes, urlsplit

from loreley_crawler.connectors.interface import DocumentMetadata, FetchedDocument
from loreley_crawler.connectors.web.charset import convert_to_utf8
from loreley_crawler.connectors.web.classify import oversize_error
from loreley_crawler.connectors.web.html_links import HtmlPage, parse_html

HTML_MIME_TYPE = "text/html"
_PDF_MIME_TYPE = "application/pdf"
_CSV_MIME_TYPE = "text/csv"
_TSV_MIME_TYPE = "text/tab-separated-values"
_OFFICE_MIME_TYPES_BY_EXTENSION = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}
_MIME_TYPES_BY_CONTENT_TYPE = {
    "text/html": HTML_MIME_TYPE,
    "application/xhtml+xml": HTML_MIME_TYPE,
    "text/plain": "text/plain",
    "text/markdown": "text/markdown",
    "text/x-markdown": "text/x-markdown",
    "application/pdf": _PDF_MIME_TYPE,
    **{mime_type: mime_type for mime_type in _OFFICE_MIME_TYPES_BY_EXTENSION.values()},
    "text/csv": _CSV_MIME_TYPE,
    "application/csv": _CSV_MIME_TYPE,
    "text/comma-separated-values": _CSV_MIME_TYPE,
    "text/tab-separated-values": _TSV_MIME_TYPE,
}
_MIME_TYPES_BY_EXTENSION = {
    "md": "text/markdown",
    "markdown": "text/markdown",
    "pdf": _PDF_MIME_TYPE,
    "html": HTML_MIME_TYPE,
    "htm": HTML_MIME_TYPE,
    "txt": "text/plain",
    **_OFFICE_MIME_TYPES_BY_EXTENSION,
    "csv": _CSV_MIME_TYPE,
    "tsv": _TSV_MIME_TYPE,
}
# サーバが種類を判別できないときに返しがちな値。このときだけ拡張子で補正する。
_UNSPECIFIC_CONTENT_TYPES = frozenset({"", "application/octet-stream", "text/plain"})
# UTF-8 に変換する MIME(9.5)。
_TEXT_MIME_TYPES = frozenset(
    {
        HTML_MIME_TYPE,
        "text/plain",
        "text/markdown",
        "text/x-markdown",
        _CSV_MIME_TYPE,
        _TSV_MIME_TYPE,
    }
)
# 受信したバイト列がそのまま原本になる MIME。`Content-Length` を原本の大きさの見積もりに使える。
_BINARY_MIME_TYPES = frozenset({_PDF_MIME_TYPE, *_OFFICE_MIME_TYPES_BY_EXTENSION.values()})

_TITLE_MAX_CHARS = 512
# これより前は、サーバの既定値や誤設定(1970-01-01 など)とみなす。閾値を変えると、既存の文書の
# `source_updated_at` が変わり、次のクロールで更新扱いになる。
_OLDEST_SOURCE_UPDATED_AT = datetime(1980, 1, 1, tzinfo=UTC)
# サーバの時計のずれとタイムゾーンの誤設定を許す幅。
_FUTURE_TOLERANCE = timedelta(days=1)


@dataclass(frozen=True)
class BuiltDocument:
    """`html` は HTML のときだけ。リンクの抽出と `parse_failed` の確認に使う。"""

    document: FetchedDocument
    html: HtmlPage | None


def resolve_mime_type(content_type: str | None, *, url: str) -> str | None:
    """`Content-Type`(と拡張子)から文書の MIME を決める。対象外なら None。本文は見ない。"""
    base_type = _base_type_of(content_type)
    if base_type in _UNSPECIFIC_CONTENT_TYPES:
        by_extension = _MIME_TYPES_BY_EXTENSION.get(_extension_of(url))
        if by_extension is not None:
            return by_extension
    return _MIME_TYPES_BY_CONTENT_TYPE.get(base_type)


def fetched_mime_type(content_type: str | None, *, url: str) -> str:
    """取得した文書の MIME。列挙の後に対象外に変わっていても返す(4.1。Indexer が判断する)。"""
    in_scope_type = resolve_mime_type(content_type, url=url)
    return in_scope_type or _base_type_of(content_type) or "application/octet-stream"


def build_document(
    received: bytes,
    *,
    url: str,
    mime_type: str,
    content_type: str | None,
    last_modified: str | None,
    fetched_at: datetime,
) -> BuiltDocument:
    """本文の全体から原本(テキスト系は UTF-8 に変換)とメタデータを作る。

    `received` は `Content-Encoding` を展開した後のバイト列、`mime_type` は `resolve_mime_type`
    か `fetched_mime_type` の結果。原本の大きさの上限は、返した `content` に対して呼び出し側が
    確かめる。
    """
    content = received
    html = None
    if mime_type in _TEXT_MIME_TYPES:
        converted = convert_to_utf8(
            received,
            http_charset=_charset_of(content_type),
            is_html=mime_type == HTML_MIME_TYPE,
        )
        if converted is not None:
            content = converted
        if mime_type == HTML_MIME_TYPE:
            # 復号できない HTML も、リンクは ASCII の部分から取り出せる。
            html = parse_html(
                converted
                if converted is not None
                else received.decode("utf-8", errors="replace").encode("utf-8")
            )

    metadata = DocumentMetadata(
        title=_title_of(url, None if html is None else html.title),
        mime_type=mime_type,
        source_updated_at=parse_source_updated_at(last_modified, fetched_at=fetched_at),
        url=url,
    )
    return BuiltDocument(FetchedDocument(content, metadata), html)


def parse_source_updated_at(last_modified: str | None, *, fetched_at: datetime) -> datetime | None:
    """`Last-Modified` の UTC の時刻。ない・読めない・妥当でないときは None。"""
    if last_modified is None:
        return None
    try:
        modified = parsedate_to_datetime(last_modified)
    # 桁の大きすぎる年は `OverflowError` になる。
    except (ValueError, TypeError, OverflowError):
        return None
    if modified.utcoffset() is None:
        return None
    # 範囲を確かめてから UTC に変える(表せる範囲の端の値は、変換で `OverflowError` になる)。
    if not _OLDEST_SOURCE_UPDATED_AT <= modified <= fetched_at + _FUTURE_TOLERANCE:
        return None
    return modified.astimezone(UTC)


def declared_body_size(*, content_encoding: str | None, content_length: str | None) -> int | None:
    """本文を読む前に分かる原本のバイト数。圧縮されている・申告がないときは None。"""
    if content_encoding is not None or content_length is None:
        return None
    if not (content_length.isascii() and content_length.isdigit()):
        return None
    return int(content_length)


def size_hint_of(
    mime_type: str,
    *,
    cached_num_bytes: int | None,
    content_encoding: str | None,
    content_length: str | None,
) -> int | None:
    """`DocumentRef.size_hint`。原本の大きさを超えて見積もらない値だけを返す。

    `cached_num_bytes` は、保持できた(変換後の)内容の大きさ。保持していなければ None。
    超えて見積もると、取得せずに原本サイズ超過になる。テキストは変換で小さくなりうるので、
    `Content-Length` は、変換しない PDF と Office 文書だけで使う。
    """
    if cached_num_bytes is not None:
        return cached_num_bytes
    if mime_type not in _BINARY_MIME_TYPES:
        return None
    return declared_body_size(content_encoding=content_encoding, content_length=content_length)


def ensure_within_limit(num_bytes: int, max_bytes: int) -> None:
    """原本(変換後)か、読む前に分かる大きさが上限を超えたら `oversize`。"""
    if num_bytes > max_bytes:
        raise oversize_error()


def _base_type_of(content_type: str | None) -> str:
    return (content_type or "").partition(";")[0].strip().lower()


def _extension_of(url: str) -> str:
    """パスの最後のセグメントの、最後の `.` より後(小文字)。`.` がなければ空。"""
    _, dot, extension = urlsplit(url).path.rpartition("/")[2].rpartition(".")
    return extension.lower() if dot else ""


def _charset_of(content_type: str | None) -> str | None:
    for parameter in (content_type or "").split(";")[1:]:
        name, _, value = parameter.partition("=")
        if name.strip().lower() == "charset":
            return value.strip().strip("\"'")
    return None


def _title_of(url: str, html_title: str | None) -> str:
    """HTML の `<title>`、なければ URL のパスの最後のセグメント、それもなければホスト名。"""
    title = html_title or _last_path_segment(url) or urlsplit(url).hostname or url
    return title[:_TITLE_MAX_CHARS]


def _last_path_segment(url: str) -> str:
    """パーセント符号化を戻した最後の空でないセグメント。UTF-8 にできなければ符号化のまま。"""
    segments = [segment for segment in urlsplit(url).path.split("/") if segment]
    if not segments:
        return ""
    try:
        decoded = unquote_to_bytes(segments[-1]).decode("utf-8")
    except UnicodeDecodeError:
        return segments[-1]
    return " ".join(decoded.split())
