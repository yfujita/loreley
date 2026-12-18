"""Web Connector の結合テスト用の HTTP サーバ(Python の標準ライブラリだけ)。

サイトの中身は固定で持たない。テストが `PUT /_control/pages` でページと応答を定義し、Crawler が
それを巡回する。受けた要求は記録して、`GET /_control/requests?contains=<語>` で返す。

ページのキーは「パス(クエリを含んでよい)」か「ホスト名 + パス」(例 `robots-site/robots.txt`)。
1 つのキーには応答を複数定義でき、要求のたびに先頭から順に使い、最後の応答は繰り返す
(「1 回目だけ 503」を `[503, 200]` で表す)。定義がないキーは 404。

応答の項目(すべて省略できる):
    status                 状態コード(既定 200)
    headers                追加する応答ヘッダ
    body_base64            本文
    delay_secs             応答を返す前に待つ秒数
    truncate               True なら `Content-Length` より短い本文を送って閉じる
    trickle_interval_secs  指定すると、終わらない応答ヘッダをこの間隔で 1 バイトずつ送り続ける
    replace_session_id     True なら、本文の `__SESSION__` を要求ごとに違う値に置き換える
"""

import base64
import json
import secrets
import select
import socket
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

_PORT = 80
_CONTROL_PREFIX = "/_control/"
# クライアントが切断しない不具合があっても、テストを超えて送り続けないための上限。
_MAX_TRICKLE_SECS = 120.0
_SESSION_PLACEHOLDER = b"__SESSION__"


class Site:
    """ページの定義と、受けた要求の記録。要求ごとのスレッドが共有するので、ロックで守る。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._responses_by_key: dict[str, list[dict[str, Any]]] = {}
        self._served_counts: dict[str, int] = {}
        self._requests: list[dict[str, Any]] = []

    def define(self, pages: dict[str, list[dict[str, Any]]]) -> None:
        with self._lock:
            self._responses_by_key.update(pages)
            for key in pages:
                self._served_counts[key] = 0

    def next_response(self, host_name: str, target: str) -> dict[str, Any]:
        path = urlsplit(target).path
        with self._lock:
            for key in (f"{host_name}{target}", target, f"{host_name}{path}", path):
                responses = self._responses_by_key.get(key)
                if responses is None:
                    continue
                served_count = self._served_counts[key]
                self._served_counts[key] = served_count + 1
                return responses[min(served_count, len(responses) - 1)]
        return {"status": HTTPStatus.NOT_FOUND}

    def record(self, request: dict[str, Any]) -> None:
        with self._lock:
            self._requests.append(request)

    def requests_containing(self, text: str) -> list[dict[str, Any]]:
        with self._lock:
            return [
                dict(request)
                for request in self._requests
                if text in request["target"] or text in request["host"]
            ]


SITE = Site()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        self.close_connection = True
        if self.path.startswith(_CONTROL_PREFIX):
            self._handle_control_get()
            return

        host = self.headers.get("Host", "")
        request = {
            "host": host,
            "target": self.path,
            "received_at_secs": time.monotonic(),
            # trickle の応答で、クライアントが切断するまでの秒数
            "closed_after_secs": None,
        }
        SITE.record(request)
        response = SITE.next_response(host.partition(":")[0].lower(), self.path)
        time.sleep(response.get("delay_secs", 0))
        try:
            if "trickle_interval_secs" in response:
                self._trickle_headers(response["trickle_interval_secs"], request)
            else:
                self._send(response)
        except (BrokenPipeError, ConnectionResetError):
            # Crawler は、本文を読まない応答(列挙での HTML 以外など)を途中で閉じる。
            pass

    def do_PUT(self) -> None:
        self.close_connection = True
        if self.path != f"{_CONTROL_PREFIX}pages":
            self._send({"status": HTTPStatus.NOT_FOUND})
            return
        length = int(self.headers["Content-Length"])
        SITE.define(json.loads(self.rfile.read(length)))
        self._send_json({"defined": True})

    def _handle_control_get(self) -> None:
        parts = urlsplit(self.path)
        if parts.path == f"{_CONTROL_PREFIX}health":
            self._send_json({"status": "ok"})
        elif parts.path == f"{_CONTROL_PREFIX}requests":
            text = parse_qs(parts.query)["contains"][0]
            self._send_json(SITE.requests_containing(text))
        else:
            self._send({"status": HTTPStatus.NOT_FOUND})

    def _send_json(self, value: object) -> None:
        self._send(
            {
                "headers": {"Content-Type": "application/json"},
                "body_base64": base64.b64encode(json.dumps(value).encode()).decode(),
            }
        )

    def _send(self, response: dict[str, Any]) -> None:
        body = base64.b64decode(response.get("body_base64", ""))
        if response.get("replace_session_id"):
            body = body.replace(_SESSION_PLACEHOLDER, secrets.token_hex(16).encode())

        self.send_response(response.get("status", HTTPStatus.OK))
        for name, value in response.get("headers", {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        sent_body = body[: len(body) // 2] if response.get("truncate") else body
        self.wfile.write(sent_body)

    def _trickle_headers(self, interval_secs: float, request: dict[str, Any]) -> None:
        started_at = time.monotonic()
        self.connection.sendall(b"HTTP/1.1 200 OK\r\nX-Slow: ")
        while time.monotonic() - started_at < _MAX_TRICKLE_SECS:
            if self._is_closed_by_client(wait_secs=interval_secs):
                request["closed_after_secs"] = time.monotonic() - started_at
                return
            self.connection.sendall(b"a")

    def _is_closed_by_client(self, *, wait_secs: float) -> bool:
        """`wait_secs` 待つ間に、クライアントが接続を閉じたか。

        閉じた後の最初の書き込みは成功することがあるので、書き込みの失敗ではなく FIN を見る。
        """
        readable, _, _ = select.select([self.connection], [], [], wait_secs)
        if not readable:
            return False
        return self.connection.recv(1, socket.MSG_PEEK) == b""


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", _PORT), Handler).serve_forever()
