"""取得(Web 設計書 6.6・8.3・9章)。Connector の中ではリトライしない(Crawler に任せる)。"""

from datetime import UTC, datetime

from loreley_crawler.connectors.interface import DocumentRef, FetchedDocument
from loreley_crawler.connectors.web.cache import ContentCache
from loreley_crawler.connectors.web.classify import (
    Refusal,
    RequestFailure,
    RequestRefused,
    ensure_fetched_document,
    fetch_failure_error,
    noindex_error,
)
from loreley_crawler.connectors.web.content import (
    build_document,
    ensure_within_limit,
    fetched_mime_type,
)
from loreley_crawler.connectors.web.html_links import RobotsDirectives
from loreley_crawler.connectors.web.retry import TransportError
from loreley_crawler.connectors.web.robots import (
    RobotsPolicy,
    RobotsUnavailable,
    to_request_target,
)
from loreley_crawler.connectors.web.transport import (
    BodyLimit,
    FollowRedirect,
    Response,
    ResponseHead,
    Transport,
)


def fetch_document(
    ref: DocumentRef,
    max_bytes: int,
    *,
    transport: Transport,
    robots: RobotsPolicy,
    follow: FollowRedirect,
    cache: ContentCache,
) -> FetchedDocument:
    """列挙で保持した内容があれば要求せずに返し、なければ取り直す。"""
    url = ref.external_id
    cached = cache.take(url)
    if cached is not None:
        ensure_within_limit(len(cached.content), max_bytes)
        return cached

    response = _request(url, max_bytes, transport=transport, robots=robots, follow=follow)
    ensure_fetched_document(response.status, final_url=response.target.url, external_id=url)
    content_type = response.header("content-type")
    built = build_document(
        response.body,
        url=url,
        mime_type=fetched_mime_type(content_type, url=url),
        content_type=content_type,
        last_modified=response.header("last-modified"),
        fetched_at=datetime.now(UTC),
    )
    meta_directives = RobotsDirectives() if built.html is None else built.html.robots
    if robots.page_directives(response.head, meta_directives).noindex:
        raise noindex_error(url)
    ensure_within_limit(len(built.document.content), max_bytes)
    return built.document


def _request(
    url: str,
    max_bytes: int,
    *,
    transport: Transport,
    robots: RobotsPolicy,
    follow: FollowRedirect,
) -> Response:
    def read_document_body(head: ResponseHead) -> BodyLimit | None:
        # 別の URL への転送は「見つからない」にするので、本文を読まない(大きさを先に判定しない)。
        is_document = head.status == 200 and head.url == url
        return BodyLimit(max_bytes) if is_document else None

    failure: RequestFailure
    try:
        if not robots.is_allowed(url):
            raise RequestRefused(Refusal.ROBOTS_DENIED)
        return transport.request(
            to_request_target(url), follow=follow, body_policy=read_document_body
        )
    except (TransportError, RequestRefused, RobotsUnavailable) as error:
        failure = error
    # `except` の外で送出する(元の例外を連鎖に残さない)。
    raise fetch_failure_error(failure, url)
