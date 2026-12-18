"""判定表(Web 設計書 8章。CW-K-8・15・25、CW-P-19・35・55)。

列挙と取得で観測した事象を、`ConnectorError` か「文書にしない」にする。判定できたもの(存在しない・
範囲外)は列挙に影響させず、判定できないものは列挙を失敗にする(削除が進まないように)。

列挙の関数の `start_index` は、**要求した URL** が起点なら `start_urls` の添字、それ以外は None
(6.1 の規則 (4))。関数に渡す URL も要求した URL にする。転送の失敗で管理者が `exclude_prefixes`
に書くのは、転送元だから。

列挙の一時的な失敗は、`EnumerationRetrier` を尽くした後のものを渡すこと。
"""

from enum import Enum, auto

from loreley_crawler.common.display_text import format_display_text
from loreley_crawler.connectors.interface import ConnectorError, ErrorCategory
from loreley_crawler.connectors.web.redaction import to_display_url
from loreley_crawler.connectors.web.retry import (
    RETRYABLE_STATUS_CODES,
    FailureKind,
    TransportError,
)
from loreley_crawler.connectors.web.robots import RobotsUnavailable

# `failure_detail` の上限(architecture)。
_MESSAGE_MAX_CHARS = 512

_NOT_FOUND_STATUS_CODES = frozenset({404, 410})
_ACCESS_DENIED_STATUS_CODES = frozenset({401, 403, 407})
# 4xx のうち、「そのページはない」とは判定できないもの。
_UNDETERMINED_CLIENT_ERRORS = frozenset({408, 423, 425, 429})

_ROBOTS_DENIED = "robots.txt で拒否された"
_ACCESS_DENIED = "アクセスする権限がない"
_LOGIN_PAGE = "ログイン画面へ転送された"
_OUT_OF_SCOPE = "範囲外へ転送された"
_PHRASES_BY_FAILURE_KIND = {
    FailureKind.TLS_VERIFICATION: "TLS 証明書を検証できない",
    FailureKind.ADDRESS_DENIED: "接続できないアドレス",
    FailureKind.REDIRECT_LOOP: "リダイレクトがループした",
    FailureKind.TOO_MANY_REDIRECTS: "リダイレクトの回数が上限を超えた",
    FailureKind.BODY_TOO_LARGE: "HTML が上限を超えリンクを抽出できない",
}
_MOVED_FAILURE_KINDS = frozenset({FailureKind.REDIRECT_LOOP, FailureKind.TOO_MANY_REDIRECTS})


class Refusal(Enum):
    """要求しないと決めた理由。"""

    OUT_OF_SCOPE = auto()  # 転送先が範囲外
    LOGIN_PAGE = auto()  # 転送先が `login_url_prefixes`
    ROBOTS_DENIED = auto()  # 要求する URL か転送先が robots.txt で拒否


class RequestRefused(Exception):
    """リダイレクトの各段の検査から送出する(起点などを要求する前の robots の拒否にも使う)。"""

    def __init__(self, refusal: Refusal) -> None:
        super().__init__(refusal)
        self.refusal = refusal


type RequestFailure = TransportError | RequestRefused | RobotsUnavailable


class PageOutcome(Enum):
    """列挙を続けられるページの扱い。"""

    HAS_CONTENT = auto()  # 200。文書にするかは MIME と `noindex` で決まる
    NOT_DOCUMENT = auto()
    NOT_DOCUMENT_WITH_WARNING = auto()  # その他の 4xx。呼び出し側が警告を出す


def judge_enumeration_status(status: int, url: str, *, start_index: int | None) -> PageOutcome:
    """列挙で得た応答の状態コードを判定する。列挙を失敗にするときは `ConnectorError`。

    起点は、200 でなければすべて失敗にする(起点の先が列挙されず、0 件の完了になるため)。
    """
    if status == 200:
        return PageOutcome.HAS_CONTENT
    is_start = start_index is not None
    details = (f"HTTP {status}",)
    if status in _NOT_FOUND_STATUS_CODES:
        if not is_start:
            return PageOutcome.NOT_DOCUMENT
        raise _enumeration_error(
            url,
            start_index,
            phrase="起点が存在しない",
            details=details,
            start_category=ErrorCategory.SOURCE_NOT_FOUND,
        )
    if status in _ACCESS_DENIED_STATUS_CODES:
        raise _enumeration_error(
            url,
            start_index,
            phrase=_ACCESS_DENIED,
            details=details,
            start_category=ErrorCategory.SOURCE_ACCESS_DENIED,
        )
    if not is_start and 200 < status < 300:
        return PageOutcome.NOT_DOCUMENT
    if not is_start and 400 <= status < 500 and status not in _UNDETERMINED_CLIENT_ERRORS:
        return PageOutcome.NOT_DOCUMENT_WITH_WARNING
    if status in RETRYABLE_STATUS_CODES:
        details += ("再試行の上限",)
    raise _enumeration_error(url, start_index, details=details)


def judge_enumeration_failure(
    failure: RequestFailure, url: str, *, start_index: int | None
) -> PageOutcome:
    """列挙で応答が得られなかった理由を判定する。

    起点でない URL の robots の拒否だけが `NOT_DOCUMENT`。ほかは `ConnectorError` を送出する。
    """
    match failure:
        case RequestRefused(refusal=Refusal.ROBOTS_DENIED):
            if start_index is None:
                return PageOutcome.NOT_DOCUMENT
            raise _enumeration_error(
                url,
                start_index,
                phrase=_ROBOTS_DENIED,
                start_category=ErrorCategory.SOURCE_ACCESS_DENIED,
            )
        case RequestRefused(refusal=Refusal.LOGIN_PAGE):
            raise _enumeration_error(
                url,
                start_index,
                phrase=_LOGIN_PAGE,
                start_category=ErrorCategory.SOURCE_ACCESS_DENIED,
            )
        case RequestRefused():
            raise _enumeration_error(url, start_index, phrase=_OUT_OF_SCOPE)
        case RobotsUnavailable(failure_kind=FailureKind.ADDRESS_DENIED):
            # 接続先の拒否は、robots.txt の取得で最初に現れても、接続先の拒否として示す。
            raise _enumeration_error(
                url,
                start_index,
                phrase=_PHRASES_BY_FAILURE_KIND[FailureKind.ADDRESS_DENIED],
                details=("robots.txt の取得",),
                start_category=ErrorCategory.SOURCE_ACCESS_DENIED,
            )
        case RobotsUnavailable():
            raise _enumeration_error(
                url, start_index, phrase="robots.txt を取得できない", details=(failure.detail,)
            )
        case TransportError(kind=kind):
            details = (str(failure),)
            if kind.is_retryable:
                details += ("再試行の上限",)
            start_category = ErrorCategory.SOURCE_UNREACHABLE
            if kind is FailureKind.ADDRESS_DENIED:
                start_category = ErrorCategory.SOURCE_ACCESS_DENIED
            raise _enumeration_error(
                url,
                start_index,
                phrase=_PHRASES_BY_FAILURE_KIND.get(kind),
                details=details,
                start_category=start_category,
            )


def unparsable_html_error(url: str, *, start_index: int | None) -> ConnectorError:
    """列挙で読んだ HTML の解析が打ち切られ、先のリンクを判定できない。"""
    return _enumeration_error(url, start_index, phrase="HTML を解析できない")


def page_limit_error(url: str) -> ConnectorError:
    """要求する URL の数が `max_pages` に達し、`url` 以降を判定できない。"""
    return _enumeration_error(url, None, phrase="ページ数の上限に達した")


def discovered_limit_error(url: str) -> ConnectorError:
    """発見した URL の数が上限を超えた(`url` は超えた 1 件)。"""
    return _enumeration_error(url, None, phrase="発見した URL の数が上限に達した")


def ensure_fetched_document(status: int, *, final_url: str, external_id: str) -> None:
    """取得で得た応答が、`external_id` の文書でなければ `ConnectorError`。"""
    if final_url != external_id:
        raise _document_error(
            ErrorCategory.FETCH_NOT_FOUND, "別の URL へ転送された", url=external_id
        )
    if status == 200:
        return
    if status in _ACCESS_DENIED_STATUS_CODES:
        category, phrase = ErrorCategory.FETCH_PERMISSION_DENIED, _ACCESS_DENIED
    elif 400 <= status < 500 and status not in _UNDETERMINED_CLIENT_ERRORS:
        category, phrase = ErrorCategory.FETCH_NOT_FOUND, "文書が見つからない"
    else:
        # 200 以外の 2xx や想定外の 3xx も、文書の有無を判定できないので一時的な失敗にする。
        category, phrase = ErrorCategory.FETCH_TRANSIENT, "文書を取得できない"
    raise _document_error(category, phrase, url=external_id, details=(f"HTTP {status}",))


def noindex_error(external_id: str) -> ConnectorError:
    """取り直した応答に `noindex` が指定されていた(列挙の後に付いた場合など)。"""
    return _document_error(
        ErrorCategory.FETCH_NOT_FOUND, "noindex が指定されている", url=external_id
    )


def fetch_failure_error(failure: RequestFailure, external_id: str) -> ConnectorError:
    """取得で応答が得られなかった理由の `ConnectorError`。"""
    match failure:
        case RequestRefused(refusal=Refusal.LOGIN_PAGE):
            category, phrase = ErrorCategory.FETCH_PERMISSION_DENIED, _LOGIN_PAGE
            details = ()
        case RequestRefused(refusal=refusal):
            category = ErrorCategory.FETCH_NOT_FOUND
            phrase = _ROBOTS_DENIED if refusal is Refusal.ROBOTS_DENIED else _OUT_OF_SCOPE
            details = ()
        case RobotsUnavailable():
            category, phrase = ErrorCategory.FETCH_TRANSIENT, "robots.txt を取得できない"
            details = (failure.detail,)
        case TransportError(kind=FailureKind.BODY_TOO_LARGE):
            return oversize_error()
        case TransportError(kind=kind):
            category = ErrorCategory.FETCH_TRANSIENT
            if kind in _MOVED_FAILURE_KINDS:
                category = ErrorCategory.FETCH_NOT_FOUND
            phrase = _PHRASES_BY_FAILURE_KIND.get(kind, "文書を取得できない")
            details = (str(failure),)
    return _document_error(category, phrase, url=external_id, details=details)


def oversize_error() -> ConnectorError:
    """原本が上限を超えた。説明文は、Crawler の共通処理の `oversize` と同じにする。"""
    return ConnectorError.of(ErrorCategory.OVERSIZE, "原本が上限を超えている")


def _enumeration_error(
    url: str,
    start_index: int | None,
    *,
    phrase: str | None = None,
    details: tuple[str, ...] = (),
    start_category: ErrorCategory = ErrorCategory.SOURCE_UNREACHABLE,
) -> ConnectorError:
    """列挙の失敗。起点は `start_category`、それ以外は `enumeration_incomplete`。"""
    if start_index is None:
        category = ErrorCategory.ENUMERATION_INCOMPLETE
        phrase = phrase or "範囲内のページを判定できない"
    else:
        category = start_category
        phrase = phrase or "起点を判定できない"
        details = (f"start_urls[{start_index}]", *details)
    return ConnectorError.of(category, _describe(phrase, url, details))


def _document_error(
    category: ErrorCategory, phrase: str, *, url: str, details: tuple[str, ...] = ()
) -> ConnectorError:
    return ConnectorError.of(category, _describe(phrase, url, details))


def _describe(phrase: str, url: str, details: tuple[str, ...]) -> str:
    """`{固定文}({詳細}): {URL の表示形}`(8.5)。"""
    note = f"({'、'.join(details)})" if details else ""
    return format_display_text(
        f"{phrase}{note}: {to_display_url(url)}", max_chars=_MESSAGE_MAX_CHARS
    )
