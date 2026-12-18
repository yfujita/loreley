"""robots.txt の取得と保持、ページごとの指定(Web 設計書 6.3。CW-K-30、CW-P-16)。

robots.txt はオリジンごとに、最初に必要になったときに取得し、同じ Connector インスタンスの間は
保持する。取得できないときは「全部許可」にも「全部拒否」にもせず、`RobotsUnavailable` にする
(全部拒否にすると全ページが範囲外になり、0 件の完了で削除が進むため)。
"""

from collections.abc import Iterable
from urllib.parse import urlsplit

from protego import Protego

from loreley_crawler.connectors.web.html_links import RobotsDirectives, parse_robots_directives
from loreley_crawler.connectors.web.pacing import Origin, Pacer
from loreley_crawler.connectors.web.redaction import to_display_url
from loreley_crawler.connectors.web.retry import EnumerationRetrier, FailureKind, TransportError
from loreley_crawler.connectors.web.transport import (
    BodyLimit,
    RequestTarget,
    Response,
    ResponseHead,
    Transport,
)
from loreley_crawler.connectors.web.urls import has_credential_parameter, normalize_link

# robots.txt のグループと、`X-Robots-Tag` の UA 名の照合に使う。`User-Agent` の設定値を変えても
# 変わらない。
PRODUCT_TOKEN = "Loreley-Crawler"

_MAX_REDIRECTS = 5
# 4xx は「制限なし」だが、この 2 つは一時的な失敗として扱う。
_TEMPORARY_CLIENT_ERRORS = frozenset({408, 429})
# `名前: 値` の形を持つ指定。`:` の前が UA 名ではない。
_VALUED_DIRECTIVES = frozenset(
    {"unavailable_after", "max-snippet", "max-image-preview", "max-video-preview"}
)
_DEFAULT_PORTS = {"http": 80, "https": 443}
_OUT_OF_ORIGIN = "同じオリジンの外への転送"
_NO_DIRECTIVES = RobotsDirectives()


class RobotsUnavailable(Exception):
    """robots.txt を取得できないので、そのオリジンの URL を要求してよいか判定できない。

    `detail` は状態コードや例外の型名などで、URL・応答の内容を含まない。`failure_kind` は、
    通信の失敗が原因のときだけ。
    """

    def __init__(self, detail: str, *, failure_kind: FailureKind | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.failure_kind = failure_kind


class _UnfollowableRedirect(Exception):
    """辿らない転送。メッセージは、`RobotsUnavailable.detail` にする固定文。"""


class RobotsPolicy:
    """`obey=False`(`obey_robots`)のときは、robots.txt を取得せず、ページの指定も無視する。"""

    def __init__(
        self, transport: Transport, *, pacer: Pacer, max_bytes: int, obey: bool = True
    ) -> None:
        self._transport = transport
        self._pacer = pacer
        self._max_bytes = max_bytes
        self._obey = obey
        self._rules_by_origin: dict[Origin, Protego] = {}

    def is_allowed(self, url: str, *, retrier: EnumerationRetrier | None = None) -> bool:
        """正規化した URL を要求してよいか。robots.txt がまだなら取得する。

        列挙では `retrier` を渡す(`fetch` はリトライしないので渡さない)。取得できなければ
        `RobotsUnavailable`。失敗は保持しないので、次の呼び出しで取り直す。
        """
        if not self._obey:
            return True
        origin = to_request_target(url).origin
        rules = self._rules_by_origin.get(origin)
        if rules is None:
            rules = self._load_rules(url, retrier)
            self._rules_by_origin[origin] = rules
        return rules.can_fetch(url, PRODUCT_TOKEN)

    def page_directives(
        self, head: ResponseHead, meta: RobotsDirectives = _NO_DIRECTIVES
    ) -> RobotsDirectives:
        """応答の `X-Robots-Tag` と `<meta name="robots">`(`meta`)を合わせた、従うべき指定。"""
        if not self._obey:
            return _NO_DIRECTIVES
        # `head.header()` は同じ名前のヘッダを `, ` でつなぐので、UA 名の指定がどのヘッダに
        # 付いたものか分からなくなる。ヘッダごとの値を読む。
        return meta | parse_x_robots_tag(head.header_values("x-robots-tag"))

    def _load_rules(self, url: str, retrier: EnumerationRetrier | None) -> Protego:
        parts = urlsplit(url)
        robots = to_request_target(f"{parts.scheme}://{parts.netloc}/robots.txt")

        def request() -> Response:
            return self._transport.request(
                robots,
                follow=_follow_within_origin,
                body_policy=self._read_successful_body,
                max_redirects=_MAX_REDIRECTS,
            )

        try:
            if retrier is None:
                response = request()
            else:
                response = retrier.run(request, display_url=to_display_url(robots.url))
        except TransportError as error:
            raise RobotsUnavailable(str(error), failure_kind=error.kind) from None
        except _UnfollowableRedirect as error:
            raise RobotsUnavailable(str(error)) from None

        rules = Protego.parse(_rules_text(response))
        crawl_delay_secs = rules.crawl_delay(PRODUCT_TOKEN)
        if crawl_delay_secs is not None:
            self._pacer.set_crawl_delay(robots.origin, crawl_delay_secs)
            # `transport` が予約した次の時刻は、`Crawl-delay` を知る前のもの。直後の要求から空ける。
            self._pacer.finished(robots.origin)
        return rules

    def _read_successful_body(self, head: ResponseHead) -> BodyLimit | None:
        if 200 <= head.status < 300:
            return BodyLimit(self._max_bytes, truncate=True)
        return None


def to_request_target(url: str) -> RequestTarget:
    """正規化した URL を、`Transport.request` の宛先にする。"""
    parts = urlsplit(url)
    return RequestTarget(
        url=url,
        scheme=parts.scheme,
        host=parts.hostname or "",
        port=parts.port or _DEFAULT_PORTS[parts.scheme],
        request_target=f"{parts.path}?{parts.query}" if parts.query else parts.path,
    )


def parse_x_robots_tag(values: Iterable[str]) -> RobotsDirectives:
    """`X-Robots-Tag` のヘッダごとの値から、この Crawler に当たる指定を読む。

    `googlebot: noindex, nofollow` のように、UA 名はそのヘッダの次の UA 名まで効く。名前の前の
    指定は全クローラ宛て。
    """
    applicable: list[str] = []
    for value in values:
        is_addressed_to_us = True
        for item in value.split(","):
            prefix, colon, rest = item.partition(":")
            name = prefix.strip().lower()
            # 日付の中の `:`(`25 Jun 2010 15:00`)は、空白があるので UA 名にならない。
            if colon and name.split() == [name] and name not in _VALUED_DIRECTIVES:
                is_addressed_to_us = name == PRODUCT_TOKEN.lower()
                item = rest
            if is_addressed_to_us:
                applicable.append(item)
    return parse_robots_directives(",".join(applicable))


def _follow_within_origin(current: RequestTarget, location: str) -> RequestTarget:
    link = normalize_link(current.url, location)
    if link is None:
        raise _UnfollowableRedirect(_OUT_OF_ORIGIN)
    if has_credential_parameter(link.url):
        raise _UnfollowableRedirect("秘密情報を含みうる URL への転送")
    next_target = to_request_target(link.url)
    if next_target.origin != current.origin:
        raise _UnfollowableRedirect(_OUT_OF_ORIGIN)
    return next_target


def _rules_text(response: Response) -> str:
    """解析する内容。空は「制限なし」。判定できない応答は `RobotsUnavailable`。"""
    status = response.status
    if 200 <= status < 300:
        body = response.body or b""
        if response.truncated:
            # 途中で切れた行は使わない(`Disallow: /private` が `Disallow: /` になりうる)。
            body = body[: max(body.rfind(b"\n"), body.rfind(b"\r")) + 1]
        # BOM を残すと、1 行目の `User-agent` が読めず、そのグループの規則がすべて無視される。
        return body.decode("utf-8-sig", errors="replace")
    if 400 <= status < 500 and status not in _TEMPORARY_CLIENT_ERRORS:
        return ""
    raise RobotsUnavailable(f"HTTP {status}")
