"""ローカルの HTTP スタブ(D 7.2)。`crawler_client`・`probes`・`request_relay` を実 HTTP で確かめる。

127.0.0.1 の一時ポートで待ち受け、台本どおりの応答を返す。受けた**生のリクエスト行**(パスの
エンコードがそのまま見える)・ヘッダ・本文・回数・接続の数を記録する。

台本は `enqueue`(1 回分ずつ、順に消費)と `default_reply`(台本が尽きたときの応答)で決める。
応答の振る舞いは `StubReply` で、遅延・接続を閉じる(応答なし)・本文の途中で切る・リダイレクトなどを
表せる。接続拒否は、このスタブを止めた後のポート(`closed_port`)で再現する。
応答は既定で接続を閉じる(`Connection: close`)。接続の使い回しを確かめるときだけ、`keep_alive=True`
にする(受け付けた接続の数 `connection_count` で、使い回したかが分かる)。`chunked=True` なら、
`Content-Length` を付けず、チャンク転送(`Transfer-Encoding: chunked`)で本文を送る。
`local_http_server(tls_context=...)` で、HTTPS のサーバーにできる(TLS の検証の確認用)。
"""

import contextlib
import socket
import ssl
import sys
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Literal

# `normal`: 通常の応答。`drop`: 要求を受けた後、何も返さずに接続を閉じる。
# `truncate`: 本文を `Content-Length` の長さより短く送って接続を閉じる(不完全な応答)。
ReplyMode = Literal["normal", "drop", "truncate"]


@dataclass(frozen=True)
class StubReply:
    status: int = 200
    body: bytes = b""
    headers: Mapping[str, str] = field(default_factory=dict)
    delay_seconds: float = 0.0
    mode: ReplyMode = "normal"
    # True なら、応答の後も接続を開けておく(`normal` のときだけ。本文の長さは正確に宣言する)。
    keep_alive: bool = False
    # True なら、`Content-Length` を付けず、本文を 64 KiB ずつのチャンクで送る(`normal` のとき)。
    chunked: bool = False


@dataclass(frozen=True)
class ReceivedRequest:
    request_line: str  # `POST /jobs/%2E%2E/cancel HTTP/1.1`(生のまま)
    method: str
    # リクエスト行のパス。ただし http.server が、先頭の `//` を `/` に直す(Python 3.12。送信側が
    # `//` を送ったかは、`request_line` で確かめる)。
    path: str
    headers: Mapping[str, str]  # 名前は小文字
    body: bytes


CHUNK_BYTES = 64 * 1024


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: "_StubServer"

    def do_GET(self) -> None:
        self._handle()

    do_POST = do_PUT = do_DELETE = do_HEAD = do_GET

    def log_message(self, format: str, *args: object) -> None:
        """標準エラーに出さない。"""

    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else b""
        self.server.record(
            ReceivedRequest(
                request_line=self.requestline,
                method=self.command,
                path=self.path,
                headers={name.lower(): value for name, value in self.headers.items()},
                body=body,
            )
        )
        reply = self.server.next_reply()
        # 台本の遅延は、サーバーを止めるときに打ち切れるよう、イベントで待つ。
        self.server.stopping.wait(reply.delay_seconds)
        if reply.mode == "drop":
            self.close_connection = True
            return
        self.send_response(reply.status)
        for name, value in reply.headers.items():
            self.send_header(name, value)
        is_chunked = reply.chunked and reply.mode == "normal"
        if is_chunked:
            self.send_header("Transfer-Encoding", "chunked")
        else:
            self.send_header("Content-Length", str(len(reply.body) + _missing_bytes(reply)))
        keeps_connection = reply.keep_alive and reply.mode == "normal"
        if not keeps_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = not keeps_connection
        # HEAD の応答には本文を付けない(`Content-Length` は GET と同じ値を宣言する)。
        if self.command == "HEAD":
            return
        # 受け手が本文を読み切る前に接続を閉じること(上限で読み止めたとき)は、異常ではない。
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            if is_chunked:
                self._write_chunked(reply.body)
            else:
                self.wfile.write(reply.body)

    def _write_chunked(self, body: bytes) -> None:
        for start in range(0, len(body), CHUNK_BYTES):
            chunk = body[start : start + CHUNK_BYTES]
            self.wfile.write(f"{len(chunk):x}\r\n".encode() + chunk + b"\r\n")
        self.wfile.write(b"0\r\n\r\n")


def _missing_bytes(reply: StubReply) -> int:
    """`truncate` のとき、宣言した長さと実際に送る長さの差(送らない分)。"""
    return 100 if reply.mode == "truncate" else 0


class _StubServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, tls_context: ssl.SSLContext | None = None) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.is_tls = tls_context is not None
        if tls_context is not None:
            # ハンドシェイクは、受け付けのスレッドでなく、接続ごとのスレッドで行う(最初の読み取り)。
            # クライアントが証明書を拒否しても、受け付けのループが止まらない。
            self.socket = tls_context.wrap_socket(
                self.socket, server_side=True, do_handshake_on_connect=False
            )
        self.stopping = threading.Event()
        self._lock = threading.Lock()
        self._requests: list[ReceivedRequest] = []
        self._replies: list[StubReply] = []
        self.default_reply = StubReply()
        self.connection_count = 0

    def handle_error(self, request: object, client_address: object) -> None:
        # 受け手が接続を閉じること(`keep_alive` の接続・本文を読み切らずに閉じる)、TLS の検証に
        # 失敗したクライアントがハンドシェイクを打ち切ることは、異常ではない。
        if isinstance(sys.exc_info()[1], ConnectionResetError | BrokenPipeError | ssl.SSLError):
            return
        super().handle_error(request, client_address)  # type: ignore[arg-type]

    def get_request(self) -> tuple[socket.socket, tuple[str, int]]:
        accepted = super().get_request()
        with self._lock:
            self.connection_count += 1
        return accepted

    def record(self, request: ReceivedRequest) -> None:
        with self._lock:
            self._requests.append(request)

    def next_reply(self) -> StubReply:
        with self._lock:
            return self._replies.pop(0) if self._replies else self.default_reply

    def add_reply(self, reply: StubReply) -> None:
        with self._lock:
            self._replies.append(reply)

    def snapshot_requests(self) -> list[ReceivedRequest]:
        with self._lock:
            return list(self._requests)


class LocalHttpServer:
    """`with local_http_server() as server:` で使う。"""

    def __init__(self, server: _StubServer) -> None:
        self._server = server

    @property
    def url(self) -> str:
        host, port = self._server.server_address[:2]
        scheme = "https" if self._server.is_tls else "http"
        return f"{scheme}://{host}:{port}"

    @property
    def requests(self) -> list[ReceivedRequest]:
        return self._server.snapshot_requests()

    @property
    def connection_count(self) -> int:
        """受け付けた TCP 接続の数(接続を使い回していないことの確認用)。"""
        return self._server.connection_count

    def enqueue(self, *replies: StubReply) -> None:
        for reply in replies:
            self._server.add_reply(reply)

    def set_default_reply(self, reply: StubReply) -> None:
        self._server.default_reply = reply


@contextmanager
def local_http_server(tls_context: ssl.SSLContext | None = None) -> Iterator[LocalHttpServer]:
    server = _StubServer(tls_context)
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
    )
    thread.start()
    try:
        yield LocalHttpServer(server)
    finally:
        server.stopping.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def closed_port() -> int:
    """誰も待ち受けていないポート(接続拒否の再現用)。確保してすぐ閉じる。"""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])
