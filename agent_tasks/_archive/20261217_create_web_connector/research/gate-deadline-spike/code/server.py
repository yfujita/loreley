"""検証用サーバ(標準ライブラリのみ。127.0.0.1)。

- HTTP サーバ / HTTPS サーバ(SNI を記録。site.test の証明書。ハンドシェイクはハンドラのスレッドで行う)
- TLS ハンドシェイクを 1 バイトずつ遅く返すプロキシ(本物の HTTPS サーバへの中継。サーバ → クライアントの方向だけを遅らせる)
- 何も返さない TCP サーバ(ハンドシェイクの停止用)
遅い応答の経路(/trickle-header, /trickle-body, /trickle-gzip)は secs で最長の長さを決める(対照実験で、サーバが自分で終わる時間を測るため)。
"""
import gzip
import json
import random
import socket
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SNI_LOG: list[str] = []
INTERVAL_DEFAULT = 0.2
_GZ: dict = {}


def gzip_body() -> bytes:
    if "b" not in _GZ:
        rnd = random.Random(1)
        raw = bytes(rnd.choice(b"abcdefghijklmnopqrstuvwxyz \n") for _ in range(256 * 1024))
        _GZ["b"] = gzip.compress(raw)
    return _GZ["b"]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    tls_ctx: ssl.SSLContext | None = None

    def setup(self):
        if self.tls_ctx is not None:
            try:
                self.request = self.tls_ctx.wrap_socket(self.request, server_side=True)
            except (ssl.SSLError, OSError):
                self.request.close()
                raise
        self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        super().setup()

    def handle(self):
        try:
            super().handle()
        except (ssl.SSLError, OSError):
            self.close_connection = True

    def log_message(self, *a):
        pass

    def _trickle(self, payload_iter, secs, interval):
        t0 = time.monotonic()
        for piece in payload_iter:
            if time.monotonic() - t0 >= secs:
                break
            self.wfile.write(piece)
            self.wfile.flush()
            time.sleep(interval)
        self.close_connection = True

    def do_GET(self):  # noqa: N802
        from urllib.parse import parse_qs, urlparse
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        secs = float(q.get("secs", "60"))
        interval = float(q.get("interval", str(INTERVAL_DEFAULT)))
        try:
            if u.path == "/ok":
                body = json.dumps({"host": self.headers.get("Host")}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif u.path == "/trickle-header":
                self.wfile.write(b"HTTP/1.1 200 OK\r\n")
                def pieces():
                    yield b"X-Slow: "
                    while True:
                        yield b"a"
                self._trickle(pieces(), secs, interval)
            elif u.path == "/trickle-body":
                self.send_response(200)
                self.send_header("Content-Length", str(10**9))
                self.end_headers()
                self._trickle((b"x" for _ in iter(int, 1)), secs, interval)
            elif u.path == "/trickle-gzip":
                body = gzip_body()
                self.send_response(200)
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self._trickle((body[i:i + 1] for i in range(len(body))), secs, interval)
            else:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
        except (BrokenPipeError, ConnectionResetError, ssl.SSLError, OSError):
            self.close_connection = True


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def handle_error(self, request, client_address):
        pass  # 期限で切られたクライアントの切断・ハンドシェイクの失敗は想定内


def make_tls_ctx(certdir: Path, host: str = "site.test") -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certdir / f"{host}.pem", certdir / f"{host}.key")

    def sni(_sslobj, name, _ctx):
        SNI_LOG.append(name)

    ctx.sni_callback = sni
    return ctx


def trickle_proxy(listen_sock: socket.socket, upstream_port: int, interval: float, max_secs: float):
    """クライアント → サーバは即時に中継し、サーバ → クライアントは 1 バイトずつ interval 秒おきに送る。"""
    def serve(client: socket.socket):
        try:
            upstream = socket.create_connection(("127.0.0.1", upstream_port))
            client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            client.close()
            return
        t0 = time.monotonic()

        def c2s():
            try:
                while (data := client.recv(65536)):
                    upstream.sendall(data)
            except OSError:
                pass
            finally:
                try:
                    upstream.shutdown(socket.SHUT_WR)
                except OSError:
                    pass

        threading.Thread(target=c2s, daemon=True).start()
        try:
            while time.monotonic() - t0 < max_secs:
                data = upstream.recv(1)
                if not data:
                    break
                client.sendall(data)
                time.sleep(interval)
        except OSError:
            pass
        finally:
            for s in (client, upstream):
                try:
                    s.shutdown(socket.SHUT_RDWR)  # c2s のスレッドが recv 中でも接続を閉じるため
                except OSError:
                    pass
                try:
                    s.close()
                except OSError:
                    pass

    while True:
        try:
            c, _ = listen_sock.accept()
        except OSError:
            return
        threading.Thread(target=serve, args=(c,), daemon=True).start()


def silent_server(listen_sock: socket.socket, hold_secs: float):
    """接続を受けて何も返さない(ハンドシェイクが進まない)。"""
    def hold(c):
        time.sleep(hold_secs)
        c.close()
    while True:
        try:
            c, _ = listen_sock.accept()
        except OSError:
            return
        threading.Thread(target=hold, args=(c,), daemon=True).start()


def _listen() -> socket.socket:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", 0))
    s.listen(64)
    return s


def start_servers(certdir: Path) -> dict:
    ctx = make_tls_ctx(certdir)

    class HttpsHandler(Handler):
        tls_ctx = ctx

    http = Server(("127.0.0.1", 0), Handler)
    https = Server(("127.0.0.1", 0), HttpsHandler)
    for s in (http, https):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    https_port = https.server_address[1]
    proxy_slow, proxy_ctrl, silent = _listen(), _listen(), _listen()
    threading.Thread(target=trickle_proxy, args=(proxy_slow, https_port, INTERVAL_DEFAULT, 120), daemon=True).start()
    threading.Thread(target=trickle_proxy, args=(proxy_ctrl, https_port, INTERVAL_DEFAULT, 8), daemon=True).start()
    threading.Thread(target=silent_server, args=(silent, 60), daemon=True).start()
    return {
        "http": http.server_address[1],
        "https": https_port,
        "tls_trickle": proxy_slow.getsockname()[1],
        "tls_trickle_ctrl8s": proxy_ctrl.getsockname()[1],
        "tls_silent": silent.getsockname()[1],
    }


if __name__ == "__main__":
    ports = start_servers(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(ports))
    while True:
        time.sleep(3600)
