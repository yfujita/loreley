"""幅優先の列挙(Web 設計書 6.1・6.5。CW-P-14・20・61)。

`Completed` は「範囲内の到達できる文書を取りこぼさず返した」ことを表し、返さなかった文書は
期限で削除される。判定できないものが 1 つでもあれば列挙を失敗にし、どんな例外で抜けた後も、
続きから `Completed` に到達しないようにする。

URL の状態(すべて正規化後の URL):
- `discovered`: 見つけた URL。frontier は、そのうちまだ取り出していないもの
- `processed`: 応答を処理し終えた URL(リダイレクトの途中と最終を含む)

`DocumentRef` は URL を `processed` にするときにしか返さないので、同じ URL の文書を 2 回返さない。
"""

import hashlib
import logging
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from loreley_crawler.connectors.interface import Completed, DocumentRef, EnumerationStream
from loreley_crawler.connectors.web.cache import ContentCache
from loreley_crawler.connectors.web.classify import (
    PageOutcome,
    Refusal,
    RequestFailure,
    RequestRefused,
    discovered_limit_error,
    judge_enumeration_failure,
    judge_enumeration_status,
    page_limit_error,
    unparsable_html_error,
)
from loreley_crawler.connectors.web.config import WebConfig
from loreley_crawler.connectors.web.content import (
    HTML_MIME_TYPE,
    build_document,
    resolve_mime_type,
    size_hint_of,
)
from loreley_crawler.connectors.web.html_links import HtmlPage
from loreley_crawler.connectors.web.pacing import Interrupt, raise_if_interrupted
from loreley_crawler.connectors.web.redaction import to_display_url
from loreley_crawler.connectors.web.redirect import create_redirect_check
from loreley_crawler.connectors.web.retry import EnumerationRetrier, TransportError
from loreley_crawler.connectors.web.robots import (
    RobotsPolicy,
    RobotsUnavailable,
    to_request_target,
)
from loreley_crawler.connectors.web.transport import (
    BodyLimit,
    Response,
    ResponseHead,
    Transport,
)
from loreley_crawler.connectors.web.urls import Exclusion, find_exclusion, normalize_link

logger = logging.getLogger("loreley_crawler.connectors.web")

# 発見した URL の数の上限は `max_pages` の何倍か(frontier の膨張でメモリを使い切らないため)。
_DISCOVERED_URLS_PER_PAGE = 10
# 件数の重複を除くために覚える URL の数の上限(CW-P-61)。
_MAX_REMEMBERED_URLS = 10_000
_NOT_FOUND_STATUS_CODES = frozenset({404, 410})
_FORM_RULES = (Exclusion.URL_TOO_LONG, Exclusion.TOO_MANY_SEGMENTS, Exclusion.REPEATED_SEGMENT)


class DistinctUrlCounter:
    """理由ごとの URL の数を数える。同じ URL は、理由をまたいで 1 回だけ数える。

    覚える URL の数には上限があり、超えた後の新しい URL は重複を含めて数える(メモリの上限を優先
    する)。URL そのものではなく、短いハッシュを覚える。
    """

    def __init__(self, *, max_remembered: int = _MAX_REMEMBERED_URLS) -> None:
        self._max_remembered = max_remembered
        self._digests: set[bytes] = set()
        self.counts: Counter[Exclusion | None] = Counter()
        self.includes_duplicates = False

    def add(self, url: str, reason: Exclusion | None = None) -> None:
        digest = hashlib.sha256(url.encode()).digest()[:8]
        if digest in self._digests:
            return
        if len(self._digests) < self._max_remembered:
            self._digests.add(digest)
        else:
            self.includes_duplicates = True
        self.counts[reason] += 1


@dataclass
class _Summary:
    """列挙の終わりのログに出す件数。"""

    requested_urls: int = 0
    documents: int = 0
    robots_excluded: int = 0
    not_found: int = 0
    credential_excluded: DistinctUrlCounter = field(default_factory=DistinctUrlCounter)
    session_id_removed: DistinctUrlCounter = field(default_factory=DistinctUrlCounter)
    form_excluded: DistinctUrlCounter = field(default_factory=DistinctUrlCounter)


class WebEnumerationStream(EnumerationStream):
    """列挙 1 回分。`ensure_connector_open` は、`Connector` が閉じていれば例外を送出する。"""

    def __init__(
        self,
        *,
        config: WebConfig,
        transport: Transport,
        robots: RobotsPolicy,
        cache: ContentCache,
        retrier: EnumerationRetrier,
        max_body_bytes: int,
        interrupt: Interrupt | None,
        ensure_connector_open: Callable[[], None],
    ) -> None:
        self._scope = config.scope
        self._max_pages = config.max_pages
        self._transport = transport
        self._robots = robots
        self._cache = cache
        self._retrier = retrier
        self._max_body_bytes = max_body_bytes
        self._interrupt = interrupt
        self._ensure_connector_open = ensure_connector_open
        self._follow = create_redirect_check(
            scope=self._scope,
            login_url_prefixes=config.login_url_prefixes,
            robots=robots,
            retrier=retrier,
        )

        self._start_indexes = {url: index for index, url in enumerate(config.start_urls)}
        self._frontier = deque(config.start_urls)
        self._discovered = set(config.start_urls)
        self._processed: set[str] = set()

        self._summary = _Summary()
        self._is_summary_logged = False
        self._completed: Completed | None = None
        self._failure: BaseException | None = None
        self._is_closed = False
        logger.info(
            "列挙を始める: 起点=%d max_pages=%d obey_robots=%s",
            len(config.start_urls),
            config.max_pages,
            config.obey_robots,
        )

    def next(self) -> DocumentRef | Completed:
        if self._is_closed:
            raise RuntimeError("enumeration stream is closed")
        self._ensure_connector_open()
        if self._failure is not None:
            raise self._failure
        if self._completed is not None:
            return self._completed
        try:
            item = self._advance()
        except BaseException as error:
            # 取り出し済みの URL は処理し直せないので、中断や想定外の例外の後も続けない。
            self._failure = error
            self._log_summary(type(error).__name__)
            raise
        if isinstance(item, Completed):
            self._completed = item
            self._log_summary("Completed")
        return item

    def close(self) -> None:
        self._is_closed = True
        self.release()

    def release(self) -> None:
        """覚えている URL を手放す。呼んだ後は、`close` するか `Connector` を閉じること。"""
        self._log_summary("closed")
        self._frontier.clear()
        self._discovered.clear()
        self._processed.clear()

    def _advance(self) -> DocumentRef | Completed:
        while True:
            raise_if_interrupted(self._interrupt)
            if not self._frontier:
                return Completed(
                    secret_url_excluded_count=self._summary.credential_excluded.counts.total()
                )
            document = self._visit(self._frontier.popleft())
            if document is not None:
                return document

    def _visit(self, url: str) -> DocumentRef | None:
        """frontier から取り出した URL を処理し、文書なら返す。"""
        if url in self._processed:  # 別の URL の転送先として処理済み
            return None
        # 起点の表と範囲内のページの表は、転送の前の要求した URL で選ぶ。
        start_index = self._start_indexes.get(url)
        response = self._request(url, start_index)
        if response is None:
            return None

        for passed in response.redirected_from:
            self._discover(passed.url)
            self._processed.add(passed.url)
        final_url = response.target.url
        if final_url in self._processed:  # 結果は、先に処理したときに決まっている
            return None
        self._discover(final_url)
        self._processed.add(final_url)
        return self._judge(response, url, start_index)

    def _request(self, url: str, start_index: int | None) -> Response | None:
        """`url` の応答を返す。要求しないと決まった(robots の拒否)ときは None。"""
        failure: RequestFailure
        try:
            if not self._robots.is_allowed(url, retrier=self._retrier):
                raise RequestRefused(Refusal.ROBOTS_DENIED)
            self._count_requested_url(url)
            target = to_request_target(url)
            return self._retrier.run(
                lambda: self._transport.request(
                    target, follow=self._follow, body_policy=self._read_html_body
                ),
                display_url=to_display_url(url),
            )
        except (TransportError, RequestRefused, RobotsUnavailable) as error:
            failure = error
        # `except` の外で判定する(元の例外を連鎖に残さない)。返るのは robots の拒否だけ。
        judge_enumeration_failure(failure, url, start_index=start_index)
        self._summary.robots_excluded += 1
        return None

    def _count_requested_url(self, url: str) -> None:
        # 打ち切って完了にすると、上限の外の文書が削除されるので、失敗にする。
        if self._summary.requested_urls >= self._max_pages:
            raise page_limit_error(url)
        self._summary.requested_urls += 1

    def _read_html_body(self, head: ResponseHead) -> BodyLimit | None:
        """列挙で本文を読むのは、リンクを抽出する HTML だけ(6.6)。"""
        # 処理済みの URL の応答は捨てるので、読まない(途中切断などで列挙を失敗させない)。
        if head.status != 200 or head.url in self._processed:
            return None
        if resolve_mime_type(head.header("content-type"), url=head.url) != HTML_MIME_TYPE:
            return None
        return BodyLimit(self._max_body_bytes)

    def _judge(self, response: Response, url: str, start_index: int | None) -> DocumentRef | None:
        """応答を分類し、文書なら返す。判定できなければ `ConnectorError`。"""
        outcome = judge_enumeration_status(response.status, url, start_index=start_index)
        if outcome is not PageOutcome.HAS_CONTENT:
            if response.status in _NOT_FOUND_STATUS_CODES:
                self._summary.not_found += 1
            if outcome is PageOutcome.NOT_DOCUMENT_WITH_WARNING:
                logger.warning(
                    "文書にしない(HTTP %d): %s",
                    response.status,
                    to_display_url(response.target.url),
                )
            return None

        mime_type = resolve_mime_type(response.header("content-type"), url=response.target.url)
        if mime_type is None:
            return None
        if mime_type == HTML_MIME_TYPE:
            return self._judge_html(response, url, start_index)
        if self._robots.page_directives(response.head).noindex:
            return None
        return self._document_ref(response, mime_type, cached_num_bytes=None)

    def _judge_html(
        self, response: Response, url: str, start_index: int | None
    ) -> DocumentRef | None:
        final_url = response.target.url
        built = build_document(
            response.body,
            url=final_url,
            mime_type=HTML_MIME_TYPE,
            content_type=response.header("content-type"),
            last_modified=response.header("last-modified"),
            fetched_at=datetime.now(UTC),
        )
        # 打ち切られた先のリンクは分からないので、完了にできない。
        if built.html.parse_failed:
            raise unparsable_html_error(url, start_index=start_index)
        directives = self._robots.page_directives(response.head, built.html.robots)
        if not directives.nofollow:
            self._enqueue_links(built.html, final_url)
        if directives.noindex:
            return None
        is_cached = self._cache.put(final_url, built.document)
        cached_num_bytes = len(built.document.content) if is_cached else None
        return self._document_ref(response, HTML_MIME_TYPE, cached_num_bytes=cached_num_bytes)

    def _document_ref(
        self, response: Response, mime_type: str, *, cached_num_bytes: int | None
    ) -> DocumentRef:
        url = response.target.url
        # ヘッダの値ではなく、通信の層が本文の区切りに使う値を渡す(chunked の応答に付いた
        # `Content-Length` で大きく見積もると、取得せずに原本サイズ超過になる)。
        content_length = response.head.content_length
        size_hint = size_hint_of(
            mime_type,
            cached_num_bytes=cached_num_bytes,
            content_encoding=response.header("content-encoding"),
            content_length=None if content_length is None else str(content_length),
        )
        self._summary.documents += 1
        return DocumentRef(external_id=url, locator=url, size_hint=size_hint)

    def _enqueue_links(self, page: HtmlPage, page_url: str) -> None:
        base_url = _base_url_of(page, page_url)
        for reference in page.links:
            link = normalize_link(base_url, reference)
            if link is None:
                continue
            if link.removed_session_id:
                self._summary.session_id_removed.add(link.url)
            if link.url in self._discovered:
                continue
            exclusion = find_exclusion(link.url, self._scope)
            if exclusion is None:
                self._discover(link.url)
                self._frontier.append(link.url)
            elif exclusion is Exclusion.CREDENTIAL_PARAMETER:
                self._summary.credential_excluded.add(link.url, exclusion)
            elif exclusion in _FORM_RULES:
                self._summary.form_excluded.add(link.url, exclusion)

    def _discover(self, url: str) -> None:
        self._discovered.add(url)
        if len(self._discovered) > self._max_pages * _DISCOVERED_URLS_PER_PAGE:
            raise discovered_limit_error(url)

    def _log_summary(self, outcome: str) -> None:
        """終わり方(`Completed`・例外の型名・`closed`)によらず、1 回だけ出す。URL は出さない。"""
        if self._is_summary_logged:
            return
        self._is_summary_logged = True
        summary = self._summary
        form_counts = summary.form_excluded.counts
        logger.info(
            "列挙を終えた(%s): 要求した URL=%d 文書=%d robots で除外=%d 404・410=%d "
            "認証値で範囲外=%d セッション ID を除去=%d "
            "長さで範囲外=%d セグメント数で範囲外=%d 繰り返しで範囲外=%d%s リトライ=%d",
            outcome,
            summary.requested_urls,
            summary.documents,
            summary.robots_excluded,
            summary.not_found,
            summary.credential_excluded.counts.total(),
            summary.session_id_removed.counts.total(),
            form_counts[Exclusion.URL_TOO_LONG],
            form_counts[Exclusion.TOO_MANY_SEGMENTS],
            form_counts[Exclusion.REPEATED_SEGMENT],
            "(上限後は重複を含む)" if summary.form_excluded.includes_duplicates else "",
            self._retrier.retries_used,
        )


def _base_url_of(page: HtmlPage, page_url: str) -> str:
    """相対リンクの基準。`<base href>` が使えなければ、ページの URL。"""
    if page.base_href is None:
        return page_url
    base = normalize_link(page_url, page.base_href)
    # `ftp:` などの基準で解決した先は、どれも対象外になる。相対リンクを捨てずにページの URL で
    # 解決すると、余分な要求が出るだけで、ブラウザが辿れる文書を落とすことはない。
    return page_url if base is None else base.url
