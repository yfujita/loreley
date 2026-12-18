"""`transport` の TLS の結合テスト(Web 設計書 13.2)。

接続先は 127.0.0.1、ホスト名は `site.test`(名前解決は差し替える)。
"""

import gzip
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress

import pytest

from loreley_crawler.connectors.web.deadline import DeadlineGuard
from loreley_crawler.connectors.web.retry import FailureKind, TransportError
from loreley_crawler.connectors.web.transport import Transport
from tests.connectors.web.transport_support import (
    ServerPki,
    chunked,
    create_pki,
    fetch,
    loopback_net,
    new_transport,
    responds,
    response_bytes,
    serving,
)

BODY = b"<html>secret page</html>"


@pytest.fixture(scope="module")
def pki(tmp_path_factory: pytest.TempPathFactory) -> ServerPki:
    return create_pki(tmp_path_factory.mktemp("pki"))


def trusting_transport(pki: ServerPki, **settings: object) -> Transport:
    net = loopback_net({"site.test": ("127.0.0.1",), "other.test": ("127.0.0.1",)})
    return new_transport(net=net, ca_bundle_path=pki.ca_path, **settings)


def error_of(transport: Transport, url: str) -> TransportError:
    with pytest.raises(TransportError) as error:
        fetch(transport, url)
    return error.value


def test_connects_to_the_checked_address_and_verifies_the_original_host(pki: ServerPki) -> None:
    with serving(responds(response_bytes(BODY)), pki.server_context()) as server:
        response = fetch(trusting_transport(pki), server.url(host="site.test"))

    assert response.body == BODY
    assert server.server_names == ["site.test"]
    assert server.requests[0].headers["Host"] == f"site.test:{server.port}"


def test_fails_when_the_ca_is_not_added(pki: ServerPki) -> None:
    transport = new_transport(net=loopback_net({"site.test": ("127.0.0.1",)}))
    with serving(responds(response_bytes(BODY)), pki.server_context()) as server:
        error = error_of(transport, server.url(host="site.test"))

    assert error.kind is FailureKind.TLS_VERIFICATION
    assert server.requests == []


@pytest.mark.parametrize("host", ["other.test", "127.0.0.1"])
def test_fails_when_the_certificate_is_for_another_name(pki: ServerPki, host: str) -> None:
    with serving(responds(response_bytes(BODY)), pki.server_context()) as server:
        error = error_of(trusting_transport(pki), server.url(host=host))

    assert error.kind is FailureKind.TLS_VERIFICATION
    assert server.requests == []


@contextmanager
def accepting_once(serve: Callable[[socket.socket, threading.Event], None]) -> Iterator[str]:
    """TLS を話さないサーバ。1 つの接続を `serve` に渡し、その `https` の URL を返す。"""
    stopping = threading.Event()
    listener = socket.create_server(("127.0.0.1", 0))
    listener.settimeout(5)

    def run() -> None:
        connection, _ = listener.accept()
        with connection, suppress(OSError):
            connection.recv(65536)
            serve(connection, stopping)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        yield f"https://127.0.0.1:{listener.getsockname()[1]}/"
    finally:
        stopping.set()
        thread.join(timeout=5)
        listener.close()
        assert not thread.is_alive()


def test_an_answer_in_plain_text_to_the_handshake_is_a_connect_failure() -> None:
    def answer_in_plain_text(connection: socket.socket, stopping: threading.Event) -> None:
        connection.sendall(response_bytes(b"not tls"))
        stopping.wait(5)

    with accepting_once(answer_in_plain_text) as url:
        error = error_of(new_transport(), url)

    assert error.kind is FailureKind.CONNECT


def trickle_handshake(connection: socket.socket, stopping: threading.Event) -> None:
    """16 KiB のハンドシェイクのレコードが続くと宣言し、少しずつ送る。"""
    connection.sendall(b"\x16\x03\x03\x40\x00")
    for _ in range(160):
        if stopping.wait(0.05):
            return
        connection.sendall(b"\x00")


@pytest.mark.parametrize("socket_timeout", ["bounded by the deadline", "longer than the deadline"])
def test_a_slow_tls_handshake_is_stopped_at_the_deadline(
    monkeypatch: pytest.MonkeyPatch, socket_timeout: str
) -> None:
    """CW-U-21。

    Python の SSL は、ソケットのタイムアウトをハンドシェイク全体の上限にするので、通常は期限と
    同時に切れる。2 つ目の場合はソケットのタイムアウトを長くして、`DeadlineGuard` の `shutdown`
    だけで止まることを確かめる。
    """
    deadline_secs = 1.0
    if socket_timeout == "longer than the deadline":
        monkeypatch.setattr(DeadlineGuard, "remaining_secs", lambda self: 100.0)
    with accepting_once(trickle_handshake) as url:
        transport = new_transport(request_deadline_seconds=deadline_secs)
        started_at = time.monotonic()
        error = error_of(transport, url)
        elapsed_secs = time.monotonic() - started_at

    assert error.kind is FailureKind.TIMEOUT
    if socket_timeout == "longer than the deadline":
        assert error.detail == "request deadline exceeded"
    assert deadline_secs - 0.1 <= elapsed_secs < deadline_secs + 1


def trickled_headers(exchange) -> None:
    exchange.send(b"HTTP/1.1 200 OK\r\nX-Slow: ")
    exchange.trickle(b"a" * 1000)


def trickled_body(exchange) -> None:
    exchange.send(b"HTTP/1.1 200 OK\r\nContent-Length: 100000\r\n\r\n")
    exchange.trickle(b"a" * 1000)


def trickled_gzip(exchange) -> None:
    exchange.send(b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: 100000\r\n\r\n")
    exchange.trickle(gzip.compress(BODY * 100))


@pytest.mark.parametrize("handler", [trickled_headers, trickled_body, trickled_gzip])
def test_the_deadline_stops_slow_responses_over_tls(pki: ServerPki, handler) -> None:
    deadline_secs = 1.0
    with serving(handler, pki.server_context()) as server:
        transport = trusting_transport(pki, request_deadline_seconds=deadline_secs)
        started_at = time.monotonic()
        error = error_of(transport, server.url(host="site.test"))
        elapsed_secs = time.monotonic() - started_at

    assert (error.kind, error.detail) == (FailureKind.TIMEOUT, "request deadline exceeded")
    assert deadline_secs - 0.1 <= elapsed_secs < deadline_secs + 1
    assert len(server.requests) == 1


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"HTTP/1.1 200 OK\r\nContent-Ty",
        b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nabc",
        b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n10\r\nabc",
    ],
    ids=["no response", "inside headers", "short of Content-Length", "inside a chunk"],
)
def test_truncation_over_tls(pki: ServerPki, payload: bytes) -> None:
    with serving(responds(payload), pki.server_context()) as server:
        error = error_of(trusting_transport(pki), server.url(host="site.test"))

    assert error.kind is FailureKind.TRUNCATED


CLOSE_DELIMITED = response_bytes(BODY, content_length=False)


def test_a_close_delimited_body_cut_without_close_notify_is_truncated(pki: ServerPki) -> None:
    with serving(responds(CLOSE_DELIMITED), pki.server_context()) as server:
        error = error_of(trusting_transport(pki), server.url(host="site.test"))

    assert error.kind is FailureKind.TRUNCATED


def test_a_close_delimited_body_ended_with_close_notify_is_accepted(pki: ServerPki) -> None:
    def send_and_end(exchange) -> None:
        exchange.send(CLOSE_DELIMITED)
        exchange.send_close_notify()

    with serving(send_and_end, pki.server_context()) as server:
        response = fetch(trusting_transport(pki), server.url(host="site.test"))

    assert response.body == BODY


@pytest.mark.parametrize(
    "payload",
    [
        response_bytes(BODY),
        response_bytes(
            chunked(BODY), headers=("Transfer-Encoding: chunked",), content_length=False
        ),
    ],
    ids=["Content-Length", "chunked"],
)
def test_a_delimited_body_does_not_need_close_notify(pki: ServerPki, payload: bytes) -> None:
    with serving(responds(payload), pki.server_context()) as server:
        response = fetch(trusting_transport(pki), server.url(host="site.test"))

    assert response.body == BODY


def test_the_ca_bundle_is_added_to_the_system_trust_store(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    system = create_pki(tmp_path_factory.mktemp("system"), ca_name="Loreley Test System CA")
    company = create_pki(tmp_path_factory.mktemp("company"), ca_name="Loreley Test Company CA")
    # OpenSSL は、システムの信頼ストアの場所をこの環境変数で差し替えられる。
    monkeypatch.setenv("SSL_CERT_FILE", system.ca_path)
    transport = trusting_transport(company)

    for pki in (system, company):
        with serving(responds(response_bytes(BODY)), pki.server_context()) as server:
            assert fetch(transport, server.url(host="site.test")).body == BODY
