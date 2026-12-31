"""1 つの URL を調べる列挙(Web 設計書 6.1・6.5・6.8・6.10。CW-P-14・61・82・98)。

URL の待ち行列、発見済み・処理済みの管理、`max_pages` の打ち切りと完了の判定は `crawl` が行う
(幅優先の順)。ここは 1 つの URL を要求し、範囲内のリンクと文書かどうかを返す。起点以外のページを
判定できなければ、`EnumerationSkip` で申告して続ける(interface 3.3 の 2b)。起点の失敗などは列挙を
失敗にし、どんな例外で抜けた後も、続きを返さない。

「探索が完了した」は「範囲内の到達できる文書を取りこぼさず返した」ことを表し、返さなかった文書は
期限で削除される。打ち切りは、要求した URL の数が `max_pages` に達したときだけ(上限の外の文書が
削除されうることは、許容されている。CW-K-39)。

処理済み(応答を見て扱いを決めた URL)は、`TargetExplored.visited` で申告し、`find_visited` で
問い合わせる。転送先が処理済みなら、二重には文書にしない。応答を得てからスキップにした最終 URL は
理由を申告し、そこへ転送する別のページも、同じ理由のスキップにする(処理済みとして黙って捨てると、
件数に残らず、連続の件数も戻ってしまうため)。
"""

import hashlib
import logging
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial

from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.connectors.interface import (
    ConnectorError,
    ConnectorInterrupted,
    DocumentRef,
    EnumerationSession,
    EnumerationSkip,
    ErrorScope,
    ExplorationOrder,
    FindVisited,
    FoundTarget,
    TargetExplored,
    VisitedTarget,
    to_connector_error,
)
from loreley_crawler.connectors.web.cache import ContentCache
from loreley_crawler.connectors.web.classify import (
    PageFailure,
    PageOutcome,
    PageSkipped,
    Refusal,
    RequestFailure,
    RequestRefused,
    judge_enumeration_failure,
    judge_enumeration_status,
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
from loreley_crawler.connectors.web.urls import Exclusion, find_exclusion, link_base_of

logger = ContextLogger(logging.getLogger("loreley_crawler.connectors.web"))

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
    """列挙の終わりのログに出す件数(このジョブで調べた分)。"""

    requested_urls: int = 0
    documents: int = 0
    robots_excluded: int = 0
    not_found: int = 0
    skipped: int = 0
    credential_excluded: DistinctUrlCounter = field(default_factory=DistinctUrlCounter)
    session_id_removed: DistinctUrlCounter = field(default_factory=DistinctUrlCounter)
    form_excluded: DistinctUrlCounter = field(default_factory=DistinctUrlCounter)


def _read_no_body(head: ResponseHead) -> BodyLimit | None:
    return None


class WebEnumerationSession(EnumerationSession):
    """列挙 1 回分。`ensure_connector_open` は、`Connector` が閉じていれば例外を送出する。"""

    order = ExplorationOrder.OLDEST_FIRST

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
        find_visited: FindVisited,
    ) -> None:
        self._scope = config.scope
        self.max_counted_targets = config.max_pages
        self._transport = transport
        self._robots = robots
        self._cache = cache
        self._retrier = retrier
        self._follow_policy = partial(
            create_redirect_check,
            scope=config.scope,
            login_url_prefixes=config.login_url_prefixes,
            robots=robots,
        )
        self._max_body_bytes = max_body_bytes
        self._interrupt = interrupt
        self._ensure_connector_open = ensure_connector_open
        self._find_visited = find_visited
        self._follow = self._follow_policy(retrier=retrier)

        self._start_urls = tuple(config.start_urls)
        self._start_indexes = {url: index for index, url in enumerate(config.start_urls)}
        # サイトから正常に読めたことが確かな応答で 0 に戻す(Web 6.9)。
        self._consecutive_skips = 0
        # 調べている URL が、前にスキップしたものの調べ直し(そのスキップは数えない)。
        self._is_retry = False
        # 処理中の URL。列挙が失敗したときに、どこで失敗したかをログに出すためにも使う。
        self._visiting_url: str | None = None
        # 処理中の URL の間だけ覚える、`find_visited` の結果。
        self._known_visits: dict[str, VisitedTarget | None] = {}

        self._summary = _Summary()
        self._is_summary_logged = False
        self._failure: BaseException | None = None
        self._is_closed = False
        logger.info(
            "列挙を始める: 起点=%d max_pages=%d obey_robots=%s",
            len(config.start_urls),
            config.max_pages,
            config.obey_robots,
        )

    def start_targets(self) -> tuple[str, ...]:
        return self._start_urls

    def explore(
        self, target: str, *, is_retry: bool = False
    ) -> Iterator[FoundTarget | DocumentRef | EnumerationSkip | TargetExplored]:
        self._ensure_usable()
        self._is_retry = is_retry
        items = self._explore(target)
        while True:
            try:
                item = next(items, None)
            except BaseException as error:
                # 調べかけの URL は続きから処理できないので、中断や想定外の例外の後も続けない。
                self._failure = error
                self._log_failure(error)
                self._log_summary(type(error).__name__)
                raise
            if item is None:
                return
            yield item
            self._ensure_usable()

    def ensure_source_available(self) -> None:
        """起点を要求する。通常の列挙と同じく、起点の失敗は `ConnectorError`。

        確定済みの起点は調べ直さないので、サイト全体の停止は、ここでしか分からない。本文は読まず、
        リンクもたどらない。列挙の再試行で総数を使い切った後でも、一時的な失敗 1 回でクロールを
        失敗させないように、再試行の総数は呼び出しごとに数え直す。
        """
        self._ensure_usable()
        retrier = self._retrier.with_unused_budget()
        for url, start_index in self._start_indexes.items():
            raise_if_interrupted(self._interrupt)
            self._check_start_url(url, start_index, retrier)

    def _check_start_url(self, url: str, start_index: int, retrier: EnumerationRetrier) -> None:
        follow = self._follow_policy(retrier=retrier)
        failure: RequestFailure
        try:
            if not self._robots.is_allowed(url, retrier=retrier):
                raise RequestRefused(Refusal.ROBOTS_DENIED)
            target = to_request_target(url)
            response = retrier.run(
                lambda: self._transport.request(target, follow=follow, body_policy=_read_no_body),
                display_url=to_display_url(url),
            )
        except (TransportError, RequestRefused, RobotsUnavailable) as error:
            failure = error
        else:
            judge_enumeration_status(response.status, url, start_index=start_index)
            return
        judge_enumeration_failure(failure, url, start_index=start_index)

    def finish_exploration(self, *, truncated: bool) -> None:
        self._log_summary("Completed", page_limit=self.max_counted_targets if truncated else None)

    def close(self) -> None:
        self._is_closed = True
        self.release()

    def release(self) -> None:
        """終わりの件数を出し、覚えている URL を手放す。"""
        self._log_summary("closed")
        self._known_visits.clear()

    def _ensure_usable(self) -> None:
        if self._is_closed:
            raise RuntimeError("enumeration session is closed")
        self._ensure_connector_open()
        if self._failure is not None:
            raise self._failure

    def _explore(
        self, url: str
    ) -> Iterator[FoundTarget | DocumentRef | EnumerationSkip | TargetExplored]:
        raise_if_interrupted(self._interrupt)
        self._known_visits.clear()
        self._visiting_url = url
        num_requested_before = self._summary.requested_urls
        num_secret_before = self._summary.credential_excluded.counts.total()
        visited: list[VisitedTarget] = []
        try:
            yield from self._visit(url, visited)
        except PageSkipped as skipped:
            yield self._skip(skipped)
        self._visiting_url = None
        # 中断が求められた後は、調べ終えたことにしない。
        raise_if_interrupted(self._interrupt)
        yield TargetExplored(
            visited=tuple(visited),
            counted=self._summary.requested_urls > num_requested_before,
            secret_url_excluded_count=(
                self._summary.credential_excluded.counts.total() - num_secret_before
            ),
        )

    def _skip(self, skipped: PageSkipped) -> EnumerationSkip:
        self._summary.skipped += 1
        if not self._is_retry:
            self._consecutive_skips += 1
        return EnumerationSkip(
            reason=skipped.failure.reason,
            message=skipped.failure.message_for(skipped.url),
            display_name=to_display_url(skipped.url),
            consecutive_count=self._consecutive_skips,
            is_retry=self._is_retry,
        )

    def _visit(self, url: str, visited: list[VisitedTarget]) -> Iterator[FoundTarget | DocumentRef]:
        """`url` を要求して判定し、リンクと文書を返す。処理済みにした URL は `visited` に足す。"""
        # 起点の表と範囲内のページの表は、転送の前の要求した URL で選ぶ。
        start_index = self._start_indexes.get(url)
        response = self._request(url, start_index)
        if response is None:
            return

        visited.extend(VisitedTarget(passed.url) for passed in response.redirected_from)
        links, document = self._settle(response, url, start_index, visited)
        # その他の 4xx では戻さない(広く 4xx を返し始めた状態を、正常とみなさないため)。
        if 200 <= response.status < 300 or response.status in _NOT_FOUND_STATUS_CODES:
            self._consecutive_skips = 0
        yield from links
        if document is not None:
            yield document

    def _settle(
        self,
        response: Response,
        url: str,
        start_index: int | None,
        visited: list[VisitedTarget],
    ) -> tuple[list[FoundTarget], DocumentRef | None]:
        """応答の最終 URL の扱いを決め、リンクと文書を返す。飛ばすときは `PageSkipped`。"""
        final_url = response.target.url
        earlier = None if final_url == url else self._look_up_visited(final_url)
        if earlier is not None:
            if earlier.failure is not None:
                raise PageSkipped(PageFailure.from_text(earlier.failure), url)
            # 文書にするかは先に処理したときに決まっているが、今回の応答の状態は判定する
            # (途中からエラーを返し始めた転送先を、正常とみなさないため)。
            outcome = judge_enumeration_status(response.status, url, start_index=start_index)
            if outcome is PageOutcome.NOT_DOCUMENT_WITH_WARNING:
                _warn_not_document(response)
            return [], None
        try:
            judged = self._judge(response, url, start_index)
        except PageSkipped as skipped:
            visited.append(VisitedTarget(final_url, skipped.failure.to_text()))
            raise
        visited.append(VisitedTarget(final_url))
        return judged

    def _look_up_visited(self, url: str) -> VisitedTarget | None:
        if url not in self._known_visits:
            self._known_visits[url] = self._find_visited(url)
        return self._known_visits[url]

    def _request(self, url: str, start_index: int | None) -> Response | None:
        """`url` の応答を返す。要求しないと決まった(robots の拒否)ときは None。

        応答が得られなければ、起点は `ConnectorError`、起点以外は `PageSkipped`。
        """
        failure: RequestFailure
        try:
            if not self._robots.is_allowed(url, retrier=self._retrier):
                raise RequestRefused(Refusal.ROBOTS_DENIED)
            self._summary.requested_urls += 1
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

    def _read_html_body(self, head: ResponseHead) -> BodyLimit | None:
        """列挙で本文を読むのは、リンクを抽出する HTML だけ(6.6)。"""
        if head.status != 200:
            return None
        # 処理済みの URL の本文は使わないので、読まない(途中切断などをスキップに数えない)。
        if head.url != self._visiting_url and self._look_up_visited(head.url) is not None:
            return None
        if resolve_mime_type(head.header("content-type"), url=head.url) != HTML_MIME_TYPE:
            return None
        return BodyLimit(self._max_body_bytes)

    def _judge(
        self, response: Response, url: str, start_index: int | None
    ) -> tuple[list[FoundTarget], DocumentRef | None]:
        """応答を分類し、リンクと文書を返す。判定できなければ `ConnectorError` か `PageSkipped`。"""
        outcome = judge_enumeration_status(response.status, url, start_index=start_index)
        if outcome is not PageOutcome.HAS_CONTENT:
            if response.status in _NOT_FOUND_STATUS_CODES:
                self._summary.not_found += 1
            if outcome is PageOutcome.NOT_DOCUMENT_WITH_WARNING:
                _warn_not_document(response)
            return [], None

        mime_type = resolve_mime_type(response.header("content-type"), url=response.target.url)
        if mime_type is None:
            return [], None
        if mime_type == HTML_MIME_TYPE:
            return self._judge_html(response, url, start_index)
        if self._robots.page_directives(response.head).noindex:
            return [], None
        return [], self._document_ref(response, mime_type, cached_num_bytes=None)

    def _judge_html(
        self, response: Response, url: str, start_index: int | None
    ) -> tuple[list[FoundTarget], DocumentRef | None]:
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
        links = [] if directives.nofollow else self._links_in_scope(built.html, final_url)
        if directives.noindex:
            return links, None
        is_cached = self._cache.put(final_url, built.document)
        cached_num_bytes = len(built.document.content) if is_cached else None
        document = self._document_ref(response, HTML_MIME_TYPE, cached_num_bytes=cached_num_bytes)
        return links, document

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
        return DocumentRef(
            external_id=url, locator=url, size_hint=size_hint, display_name=to_display_url(url)
        )

    def _links_in_scope(self, page: HtmlPage, page_url: str) -> list[FoundTarget]:
        base = link_base_of(page_url, page.base_href)
        # 1 ページの中の重複だけを除く(見つけた順)。発見済みかどうかは `crawl` が判定する。
        found: dict[str, None] = {}
        for reference in page.links:
            link = base.resolve(reference)
            if link is None:
                continue
            if link.removed_session_id:
                self._summary.session_id_removed.add(link.url)
            if link.url in found:
                continue
            exclusion = find_exclusion(link.url, self._scope)
            if exclusion is None:
                found[link.url] = None
            elif exclusion is Exclusion.CREDENTIAL_PARAMETER:
                self._summary.credential_excluded.add(link.url, exclusion)
            elif exclusion in _FORM_RULES:
                self._summary.form_excluded.add(link.url, exclusion)
        return [FoundTarget(url) for url in found]

    def _log_failure(self, error: BaseException) -> None:
        """列挙を失敗させた理由を出す。中断は失敗ではないので出さない。"""
        if isinstance(error, ConnectorInterrupted) or not isinstance(error, Exception):
            return
        if not isinstance(error, ConnectorError):
            # 例外のメッセージは出さず、型名と errno 名だけにする。
            error = to_connector_error(error, ErrorScope.SOURCE)
        logger.warning(
            "列挙に失敗した: url=%s reason=%s detail=%s",
            "-" if self._visiting_url is None else to_display_url(self._visiting_url),
            error.category.value,
            error.message,
        )

    def _log_summary(self, outcome: str, *, page_limit: int | None = None) -> None:
        """終わり方(`Completed`・例外の型名・`closed`)によらず、1 回だけ出す。URL は出さない。"""
        if self._is_summary_logged:
            return
        self._is_summary_logged = True
        summary = self._summary
        form_counts = summary.form_excluded.counts
        logger.info(
            "列挙を終えた(%s): 要求した URL=%d 文書=%d robots で除外=%d 404・410=%d "
            "エラーでスキップ=%d 認証値で範囲外=%d セッション ID を除去=%d "
            "長さで範囲外=%d セグメント数で範囲外=%d 繰り返しで範囲外=%d%s リトライ=%d "
            "上限で打ち切り=%s",
            outcome,
            summary.requested_urls,
            summary.documents,
            summary.robots_excluded,
            summary.not_found,
            summary.skipped,
            summary.credential_excluded.counts.total(),
            summary.session_id_removed.counts.total(),
            form_counts[Exclusion.URL_TOO_LONG],
            form_counts[Exclusion.TOO_MANY_SEGMENTS],
            form_counts[Exclusion.REPEATED_SEGMENT],
            "(上限後は重複を含む)" if summary.form_excluded.includes_duplicates else "",
            self._retrier.retries_used,
            "なし" if page_limit is None else f"max_pages={page_limit}",
        )


def _warn_not_document(response: Response) -> None:
    logger.warning(
        "文書にしない(HTTP %d): %s", response.status, to_display_url(response.target.url)
    )
