"""HTTP 通信(`transport` ほか)のテストの支援: ローカルのサーバ・証明書・組み立て。

サーバは 127.0.0.1 の自動で割り当てるポートで待ち受け、応答をバイト列で直接書く(壊れた応答、
途中で閉じる、少しずつ送る、を作るため)。外部のサイトと名前解決には依存しない。

証明書は、テストの実行のたびに `openssl` コマンドで作る(秘密鍵をリポジトリに置かない)。
"""

import socket
import ssl
import subprocess
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from loreley_crawler.connectors.web.address_guard import PendingDnsThreads, WebNet
from loreley_crawler.connectors.web.pacing import Interrupt, Pacer
from loreley_crawler.connectors.web.settings import WebSettings
from loreley_crawler.connectors.web.transport import (
    BodyLimit,
    RequestTarget,
    Response,
    ResponseHead,
    Transport,
)

# 遅い応答を送り続ける長さの上限。期限が効かないときに、テストが終わらなくならないようにする。
TRICKLE_MAX_SECS = 8.0
MAX_BYTES = 1024 * 1024


def short_settings(**overrides: object) -> WebSettings:
    """短い期限の設定。`request_deadline_seconds` の下限(10 秒)より短くするため、検査を通さない。"""
    settings = WebSettings()
    for name, value in overrides.items():
        assert hasattr(settings, name), name
        object.__setattr__(settings, name, value)
    return settings


def resolver(hosts: Mapping[str, tuple[str, ...]]) -> Callable:
    """`hosts` だけを解決する `getaddrinfo` の代わり。"""

    def resolve(host: str, port: int) -> list:
        if host not in hosts:
            raise socket.gaierror(socket.EAI_NONAME, "unknown test host")
        return [(None, None, None, "", (address, port)) for address in hosts[host]]

    return resolve


def loopback_net(hosts: Mapping[str, tuple[str, ...]] | None = None) -> WebNet:
    return WebNet(
        resolve=resolver(hosts or {}),
        allow_loopback=True,
        pending_dns_threads=PendingDnsThreads(),
    )


def new_pacer(interrupt: Interrupt | None = None, **overrides: object) -> Pacer:
    values: dict = {
        "interval_secs": 0.0,
        "crawl_delay_max_secs": 30,
        "retry_after_max_secs": 120,
        "interrupt": interrupt,
    } | overrides
    return Pacer(values.pop("interval_secs"), **values)


def new_transport(
    *, net: WebNet | None = None, pacer: Pacer | None = None, **settings: object
) -> Transport:
    values = {"request_deadline_seconds": 5, "read_timeout_seconds": 5} | settings
    return Transport(
        short_settings(**values),
        pacer=pacer or new_pacer(),
        net=net or loopback_net(),
    )


def target(url: str) -> RequestTarget:
    parts = urlsplit(url)
    default_port = 443 if parts.scheme == "https" else 80
    path = parts.path or "/"
    return RequestTarget(
        url=url,
        scheme=parts.scheme,
        host=parts.hostname or "",
        port=parts.port or default_port,
        request_target=f"{path}?{parts.query}" if parts.query else path,
    )


def follow_any(current: RequestTarget, location: str) -> RequestTarget:
    return target(urljoin(current.url, location))


def read_all(head: ResponseHead) -> BodyLimit:
    return BodyLimit(MAX_BYTES)


def fetch(transport: Transport, url: str, **options: object) -> Response:
    options = {"follow": follow_any, "body_policy": read_all} | options
    return transport.request(target(url), **options)


def response_bytes(
    body: bytes = b"",
    *,
    status: str = "200 OK",
    headers: tuple[str, ...] = (),
    content_length: bool = True,
) -> bytes:
    lines = [f"HTTP/1.1 {status}", *headers]
    if content_length:
        lines.append(f"Content-Length: {len(body)}")
    return "\r\n".join(lines).encode("latin-1") + b"\r\n\r\n" + body


def chunked(data: bytes) -> bytes:
    return b"%x\r\n%s\r\n0\r\n\r\n" % (len(data), data)


@dataclass(frozen=True)
class ReceivedRequest:
    request_line: str
    headers: dict[str, str]

    @property
    def path(self) -> str:
        return self.request_line.split(" ")[1]


class Exchange:
    """1 つの接続への応答。"""

    def __init__(
        self, sock: socket.socket, request: ReceivedRequest, stopping: threading.Event
    ) -> None:
        self.request = request
        self._sock = sock
        self._stopping = stopping

    def send(self, data: bytes) -> None:
        self._sock.sendall(data)

    def trickle(self, data: bytes, interval_secs: float = 0.05) -> None:
        """1 バイトずつ送る。サーバを閉じるか、上限の時間が過ぎたらやめる。"""
        for index in range(min(len(data), int(TRICKLE_MAX_SECS / interval_secs))):
            if self._stopping.wait(interval_secs):
                return
            self._sock.sendall(data[index : index + 1])

    def send_close_notify(self) -> None:
        """TLS の正常な終わりを送る(`SSLSocket.close` だけでは close_notify は送られない)。"""
        assert isinstance(self._sock, ssl.SSLSocket)
        self._sock.unwrap()

    def wait(self, secs: float = TRICKLE_MAX_SECS) -> None:
        """接続を開いたまま、何も送らずに待つ。"""
        self._stopping.wait(secs)


type Handler = Callable[[Exchange], None]


def responds(data: bytes) -> Handler:
    return lambda exchange: exchange.send(data)


def routes(table: Mapping[str, Handler]) -> Handler:
    return lambda exchange: table[exchange.request.path](exchange)


class LocalServer:
    """127.0.0.1(`address`)の 1 接続 1 応答のサーバ。`handler` が返ったら接続を閉じる。"""

    def __init__(
        self,
        handler: Handler,
        tls_context: ssl.SSLContext | None = None,
        *,
        address: str = "127.0.0.1",
    ) -> None:
        self.requests: list[ReceivedRequest] = []
        self.server_names: list[str | None] = []
        self.num_connections = 0
        self._handler = handler
        self._tls_context = tls_context
        if tls_context is not None:
            tls_context.sni_callback = lambda _sock, name, _context: self.server_names.append(name)
        self._stopping = threading.Event()
        self._connections: list[socket.socket] = []
        self._threads: list[threading.Thread] = []
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        self._listener = socket.create_server((address, 0), family=family)
        self._listener.settimeout(0.05)
        self.port = self._listener.getsockname()[1]
        self._acceptor = threading.Thread(target=self._accept, daemon=True)
        self._acceptor.start()

    def url(self, path: str = "/", host: str = "127.0.0.1") -> str:
        scheme = "http" if self._tls_context is None else "https"
        return f"{scheme}://{host}:{self.port}{path}"

    def close(self) -> None:
        self._stopping.set()
        self._acceptor.join(timeout=5)
        self._listener.close()
        for connection in self._connections:
            with suppress(OSError):
                connection.shutdown(socket.SHUT_RDWR)
        for thread in self._threads:
            thread.join(timeout=5)
        assert not any(thread.is_alive() for thread in (self._acceptor, *self._threads))

    def _accept(self) -> None:
        while not self._stopping.is_set():
            try:
                connection, _ = self._listener.accept()
            except TimeoutError:
                continue
            self.num_connections += 1
            connection.settimeout(TRICKLE_MAX_SECS)
            self._connections.append(connection)
            thread = threading.Thread(target=self._serve, args=(connection,), daemon=True)
            self._threads.append(thread)
            thread.start()

    def _serve(self, connection: socket.socket) -> None:
        try:
            if self._tls_context is not None:
                connection = self._tls_context.wrap_socket(connection, server_side=True)
                self._connections.append(connection)
            request = _read_request(connection)
            if request is not None:
                self.requests.append(request)
                self._handler(Exchange(connection, request, self._stopping))
        except OSError:
            # クライアントが先に閉じる・TLS の検証に失敗するのは、テストの想定内。
            pass
        finally:
            connection.close()


def _read_request(connection: socket.socket) -> ReceivedRequest | None:
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = connection.recv(4096)
        if not chunk:
            return None
        data += chunk
    request_line, *header_lines = data.split(b"\r\n\r\n")[0].decode("latin-1").split("\r\n")
    headers = dict(line.split(": ", 1) for line in header_lines)
    return ReceivedRequest(request_line, headers)


@contextmanager
def serving(
    handler: Handler,
    tls_context: ssl.SSLContext | None = None,
    *,
    address: str = "127.0.0.1",
) -> Iterator[LocalServer]:
    server = LocalServer(handler, tls_context, address=address)
    try:
        yield server
    finally:
        server.close()


@dataclass(frozen=True)
class ServerPki:
    """`site.test` だけを名前に持つサーバ証明書と、それに署名した CA。"""

    ca_path: str
    cert_path: str
    key_path: str

    def server_context(self) -> ssl.SSLContext:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(self.cert_path, self.key_path)
        return context


def create_pki(directory: Path, *, ca_name: str = "Loreley Test CA") -> ServerPki:
    config = directory / "openssl.cnf"
    config.write_text(
        "[req]\ndistinguished_name = name\n[name]\n"
        "[ca]\nbasicConstraints = critical,CA:TRUE\nkeyUsage = critical,keyCertSign\n"
        "subjectKeyIdentifier = hash\n"
        "[server]\nbasicConstraints = critical,CA:FALSE\n"
        "keyUsage = critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage = serverAuth\nsubjectAltName = DNS:site.test\n"
        "authorityKeyIdentifier = keyid\n"
    )

    def openssl(*args: str) -> None:
        subprocess.run(["openssl", *args], cwd=directory, check=True, capture_output=True)

    new_key = ("-newkey", "rsa:2048", "-nodes", "-config", str(config))
    openssl(
        *("req", "-x509", *new_key, "-extensions", "ca", "-days", "2"),
        *("-subj", f"/CN={ca_name}", "-keyout", "ca.key", "-out", "ca.pem"),
    )
    openssl(
        *("req", *new_key, "-subj", "/CN=site.test"),
        *("-keyout", "server.key", "-out", "server.csr"),
    )
    openssl(
        *("x509", "-req", "-in", "server.csr", "-CA", "ca.pem", "-CAkey", "ca.key"),
        *("-set_serial", "1", "-days", "2", "-extfile", str(config), "-extensions", "server"),
        *("-out", "server.pem"),
    )
    return ServerPki(
        ca_path=str(directory / "ca.pem"),
        cert_path=str(directory / "server.pem"),
        key_path=str(directory / "server.key"),
    )
