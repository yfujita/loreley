"""`chat/completions` を返す、ローカルの HTTP スタブ(127.0.0.1 のみ。外部の LLM は呼ばない)。"""

import json
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

# 応答を止めたままのテストが失敗しても、サーバのスレッドが残り続けないための上限。
MAX_HOLD_SECONDS = 10.0


@dataclass(frozen=True)
class ChatReply:
    status: int = 200
    body: Any = None  # JSON にして返す
    raw: bytes | None = None  # 指定すると `body` の代わりに、この生のバイト列を返す
    headers: dict[str, str] = field(default_factory=dict)
    disconnect: bool = False  # 応答を返さずに接続を切る
    missing_bytes: int = 0  # `content-length` より、この分だけ少なく送って切る
    hold: threading.Event | None = None  # 立つまで応答を返さない
    hold_body: threading.Event | None = None  # ヘッダーを返した後、立つまで本文を返さない
    byte_interval_seconds: float = 0.0  # 正なら、本文をこの間隔で 1 バイトずつ送る


@dataclass(frozen=True)
class ReceivedRequest:
    path: str
    headers: dict[str, str]  # 名前は小文字
    body: Any


@dataclass
class ChatStub:
    base_url: str = ""
    requests: list[ReceivedRequest] = field(default_factory=list)


def completion_body(content: Any = "a summary", **overrides: Any) -> dict[str, Any]:
    """正常な応答の本文。`overrides` は最上位の項目を置き換える。"""
    choice = {"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
    return {"model": "stub-model-2026", "choices": [choice], **overrides}


@contextmanager
def chat_stub(respond: Callable[[], ChatReply]) -> Iterator[ChatStub]:
    """`respond()` の返す応答を、すべての POST に返すサーバを起動する。

    ブロックの中で作るクライアントが、開発環境のプロキシを経由しないようにする。
    """
    stub = ChatStub()
    released_at_exit: list[threading.Event] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            received = self.rfile.read(int(self.headers.get("content-length") or 0))
            headers = {name.lower(): value for name, value in self.headers.items()}
            stub.requests.append(ReceivedRequest(self.path, headers, json.loads(received)))
            reply = respond()
            if reply.hold is not None:
                released_at_exit.append(reply.hold)
                reply.hold.wait(MAX_HOLD_SECONDS)
            if reply.disconnect:
                self.close_connection = True
                return
            payload = reply.raw if reply.raw is not None else json.dumps(reply.body).encode()
            try:
                self.send_response(reply.status)
                for name, value in reply.headers.items():
                    self.send_header(name, value)
                self.send_header("content-length", str(len(payload) + reply.missing_bytes))
                self.end_headers()
                if reply.hold_body is not None:
                    released_at_exit.append(reply.hold_body)
                    reply.hold_body.wait(MAX_HOLD_SECONDS)
                if reply.byte_interval_seconds > 0:
                    for offset in range(len(payload)):
                        self.wfile.write(payload[offset : offset + 1])
                        time.sleep(reply.byte_interval_seconds)
                else:
                    self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError):
                pass  # クライアントが先に接続を閉じた

        def log_message(self, format: str, *args: Any) -> None:
            """標準エラーに出さない。"""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    stub.base_url = f"http://127.0.0.1:{server.server_port}/v1"
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    )
    thread.start()
    try:
        with pytest.MonkeyPatch.context() as environment:
            environment.setenv("NO_PROXY", "127.0.0.1")
            environment.setenv("no_proxy", "127.0.0.1")
            yield stub
    finally:
        for hold in released_at_exit:
            hold.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        assert not thread.is_alive(), "the stub server did not stop"
