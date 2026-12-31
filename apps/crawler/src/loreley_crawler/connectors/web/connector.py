"""Web の `ConnectorType` と `Connector`(Web 設計書 8.1・11.3・11.5・12.4)。"""

import time
from collections.abc import Callable
from functools import partial

from loreley_crawler.common.retry import Sleep
from loreley_crawler.connectors.interface import (
    Connector,
    ConnectorError,
    ConnectorType,
    DocumentRef,
    EnumerationSession,
    ErrorCategory,
    ErrorScope,
    FetchedDocument,
    FindVisited,
)
from loreley_crawler.connectors.web.address_guard import WebNet
from loreley_crawler.connectors.web.cache import ContentCache
from loreley_crawler.connectors.web.config import WebConfig, parse_config
from loreley_crawler.connectors.web.enumeration import WebEnumerationSession
from loreley_crawler.connectors.web.fetch import fetch_document
from loreley_crawler.connectors.web.pacing import Interrupt, Pacer
from loreley_crawler.connectors.web.redirect import create_redirect_check
from loreley_crawler.connectors.web.retry import EnumerationRetrier
from loreley_crawler.connectors.web.robots import RobotsPolicy
from loreley_crawler.connectors.web.settings import WebSettings
from loreley_crawler.connectors.web.transport import Transport


class WebConnector(Connector):
    """ペーシング・robots.txt・保持した内容を、列挙と取得で共有する。

    通信は要求ごとに閉じるので、`close` で閉じる接続はない。
    """

    def __init__(
        self,
        *,
        config: WebConfig,
        settings: WebSettings,
        net: WebNet | None,
        interrupt: Interrupt | None,
        sleep: Sleep,
    ) -> None:
        self._config = config
        self._settings = settings
        self._interrupt = interrupt
        self._sleep = sleep
        pacer = Pacer(
            config.request_interval_seconds,
            crawl_delay_max_secs=settings.crawl_delay_max_seconds,
            retry_after_max_secs=settings.retry_after_max_seconds,
            interrupt=interrupt,
            sleep=sleep,
        )
        self._transport = Transport(settings, pacer=pacer, net=net)
        self._robots = RobotsPolicy(
            self._transport,
            pacer=pacer,
            max_bytes=settings.robots_max_bytes,
            obey=config.obey_robots,
        )
        self._cache = ContentCache(
            max_bytes=settings.content_cache_max_bytes,
            max_document_bytes=settings.max_body_bytes,
        )
        self._follow_for_fetch = create_redirect_check(
            scope=config.scope,
            login_url_prefixes=config.login_url_prefixes,
            robots=self._robots,
        )
        self._session: WebEnumerationSession | None = None
        self._is_closed = False

    def open_enumeration(self, *, find_visited: FindVisited, resumed: bool) -> EnumerationSession:
        # 前の列挙で読んだ内容を、この列挙の後の取得で返さない。
        self._cache.clear()
        self._session = WebEnumerationSession(
            config=self._config,
            transport=self._transport,
            robots=self._robots,
            cache=self._cache,
            retrier=EnumerationRetrier(
                self._settings, interrupt=self._interrupt, sleep=self._sleep
            ),
            max_body_bytes=self._settings.max_body_bytes,
            interrupt=self._interrupt,
            ensure_connector_open=partial(self._ensure_open, ErrorScope.SOURCE),
            find_visited=find_visited,
        )
        if resumed:
            # 確定済みの起点は調べ直さないので、サイトが止まったまま続けないように、ここで確かめる。
            self._session.ensure_source_available()
        return self._session

    def fetch(self, ref: DocumentRef, max_bytes: int) -> FetchedDocument:
        self._ensure_open(ErrorScope.DOCUMENT)
        return fetch_document(
            ref,
            max_bytes,
            transport=self._transport,
            robots=self._robots,
            follow=self._follow_for_fetch,
            cache=self._cache,
        )

    def close(self) -> None:
        self._is_closed = True
        self._cache.clear()
        if self._session is not None:
            self._session.release()

    def _ensure_open(self, scope: ErrorScope) -> None:
        if self._is_closed:
            raise ConnectorError.of(
                ErrorCategory.CONNECTOR_INTERNAL_ERROR, "閉じた Connector は使えない", scope=scope
            )


class WebConnectorType(ConnectorType):
    """`net` は通信の部品の差し替え、`sleep` はペーシングとリトライの待ち(テスト用)。"""

    def __init__(
        self,
        settings: WebSettings | None = None,
        net: WebNet | None = None,
        *,
        sleep: Sleep = time.sleep,
    ) -> None:
        self._settings = settings if settings is not None else WebSettings()
        self._net = net
        self._sleep = sleep

    def validate_config(self, connector_config: object) -> None:
        parse_config(connector_config)

    def create(
        self,
        source_id: str,
        connector_config: object,
        *,
        interrupt: Callable[[], bool] | None = None,
    ) -> Connector:
        """通信しない。起点の確認は列挙で行う(8.1。CW-P-7)。`source_id` は使わない。"""
        return WebConnector(
            config=parse_config(connector_config),
            settings=self._settings,
            net=self._net,
            interrupt=interrupt,
            sleep=self._sleep,
        )
