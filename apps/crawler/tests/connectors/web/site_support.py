"""列挙と取得のテストの支援: パスごとの応答を持つサイトと、`WebConnector` の組み立て。

サイトは 127.0.0.1 の上の `site.test`(名前解決は `WebNet` の注入)。ループバックの IP リテラルは
設定の検証で拒否されるので、名前を使う。表にないパスは 404。
"""

import logging
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass

from loreley_crawler.connectors.interface import (
    Connector,
    ConnectorError,
    DocumentRef,
    EnumerationSkip,
)
from loreley_crawler.connectors.web import WebConnectorType
from tests.connectors.web.transport_support import (
    Exchange,
    Handler,
    LocalServer,
    loopback_net,
    response_bytes,
    serving,
    short_settings,
)
from tests.fakes.session_stream import Completed, SessionStream, open_stream, without_stage

HOST = "site.test"
LOGGER_NAME = "loreley_crawler.connectors.web"

# 起点 `/` か `/docs/` の範囲で、転送先にできないパス。認証値・除外接頭辞(`/docs/skip/`)・拡張子・
# 形の規則(同じセグメントの繰り返し)に 1 つずつ当たる。
REFUSED_REDIRECT_TARGETS = (
    "/docs/x?token=S3CRET",
    "/docs/skip/x",
    "/docs/a.png",
    "/docs/r/r/r/r",
)


def reply(
    body: str | bytes = b"",
    *,
    status: str = "200 OK",
    content_type: str | None = "text/html; charset=utf-8",
    headers: tuple[str, ...] = (),
    content_length: bool = True,
) -> Handler:
    payload = body.encode() if isinstance(body, str) else body
    if content_type is not None:
        headers = (f"Content-Type: {content_type}", *headers)
    data = response_bytes(payload, status=status, headers=headers, content_length=content_length)
    return lambda exchange: exchange.send(data)


def html(*links: str, head: str = "", headers: tuple[str, ...] = ()) -> Handler:
    anchors = "".join(f'<a href="{link}">link</a>' for link in links)
    return reply(f"<html><head>{head}</head><body>{anchors}</body></html>", headers=headers)


def redirect(location: str, *, status: str = "302 Found") -> Handler:
    return reply(status=status, content_type=None, headers=(f"Location: {location}",))


def error_status(status: str, *, headers: tuple[str, ...] = ()) -> Handler:
    return reply(status=status, content_type="text/html", headers=headers)


def in_turn(*handlers: Handler) -> Handler:
    """要求のたびに次の応答を返す。最後の応答はその後も繰り返す。"""
    lock = threading.Lock()
    remaining = list(handlers)

    def handler(exchange: Exchange) -> None:
        with lock:
            current = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        current(exchange)

    return handler


@dataclass(frozen=True)
class Site:
    server: LocalServer
    pages: dict[str, Handler]

    def url(self, path: str = "/", host: str = HOST) -> str:
        return self.server.url(path, host=host)

    @property
    def requested_paths(self) -> list[str]:
        """robots.txt を除く、受け取った要求のパス(順)。"""
        return [request.path for request in self.server.requests if request.path != "/robots.txt"]

    @property
    def all_requested_paths(self) -> list[str]:
        return [request.path for request in self.server.requests]


@contextmanager
def site(pages: Mapping[str, Handler]) -> Iterator[Site]:
    table = dict(pages)
    not_found = error_status("404 Not Found")

    def handler(exchange: Exchange) -> None:
        table.get(exchange.request.path, not_found)(exchange)

    with serving(handler) as server:
        yield Site(server, table)


def connector_type(
    *, sleep: Callable[[float], None] = lambda _secs: None, **settings: object
) -> WebConnectorType:
    """待ち(ペーシング・リトライ)をせず、期限の短い `WebConnectorType`。"""
    values = {"request_deadline_seconds": 5, "read_timeout_seconds": 5} | settings
    net = loopback_net(
        {
            HOST: ("127.0.0.1",),
            "other.test": ("127.0.0.1",),
            "denied.test": ("169.254.169.254",),  # 固定の拒否範囲
        }
    )
    return WebConnectorType(short_settings(**values), net, sleep=sleep)


def create_connector(
    web_site: Site,
    *start_paths: str,
    interrupt: Callable[[], bool] | None = None,
    sleep: Callable[[float], None] = lambda _secs: None,
    settings: Mapping[str, object] | None = None,
    **config: object,
) -> Connector:
    """`start_paths`(省略時は `/`)を起点にする。`config` は `connector_config` の残りの項目。"""
    start_urls = [web_site.url(path) for path in start_paths or ("/",)]
    web_type = connector_type(sleep=sleep, **(settings or {}))
    return web_type.create("src-web", {"start_urls": start_urls, **config}, interrupt=interrupt)


def drain_all(
    stream: SessionStream,
) -> tuple[list[DocumentRef], list[EnumerationSkip], Completed | ConnectorError]:
    """終端(`Completed` か列挙の失敗)まで `next()` を呼ぶ。"""
    refs: list[DocumentRef] = []
    skips: list[EnumerationSkip] = []
    while True:
        try:
            item = stream.next()
        except ConnectorError as error:
            return refs, skips, error
        if isinstance(item, Completed):
            return refs, skips, item
        if isinstance(item, EnumerationSkip):
            skips.append(item)
        else:
            refs.append(item)


def drain(stream: SessionStream) -> tuple[list[DocumentRef], Completed | ConnectorError]:
    """`drain_all` のうち、スキップがないことも確かめる(スキップを期待しないテスト用)。"""
    refs, skips, terminal = drain_all(stream)
    assert skips == [], skips
    return refs, terminal


def paths_of(web_site: Site, refs: list[DocumentRef]) -> list[str]:
    """`external_id` からサイトの origin を除いたもの(列挙の順)。"""
    origin = web_site.url("")
    assert all(ref.external_id.startswith(origin) for ref in refs), refs
    return [ref.external_id.removeprefix(origin) for ref in refs]


def enumerate_paths(web_site: Site, connector: Connector) -> list[str]:
    """列挙が `Completed` で終わることを確かめて、文書のパスを返す。"""
    refs, terminal = drain(open_stream(connector))
    assert isinstance(terminal, Completed), terminal
    return paths_of(web_site, refs)


def enumeration_failure(connector: Connector) -> ConnectorError:
    refs, terminal = drain(open_stream(connector))
    assert isinstance(terminal, ConnectorError), (refs, terminal)
    return terminal


def web_log_messages(records: list[logging.LogRecord], level: int = logging.INFO) -> list[str]:
    return [
        without_stage(record.getMessage())
        for record in records
        if record.name == LOGGER_NAME and record.levelno == level
    ]
