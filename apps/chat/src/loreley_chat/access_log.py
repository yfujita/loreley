"""最も外側の ASGI の層: 要求ごとのログと、想定外の例外の記録・吸収(CAA 7.3)。

パスは固定のもの以外を `-` にする(生のパスに入力値が入りうる)。
"""

import json
import logging
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from loreley_chat.contract import RequestRefusal, refusal_response_parts

logger = logging.getLogger("loreley_chat.access")

LOGGED_PATHS = frozenset({"/api/chat/v1/answers", "/api/chat/v1/status", "/healthz"})
# コンテナの死活確認が数秒おきに呼ぶので、INFO には出さない。
DEBUG_PATHS = frozenset({"/healthz"})
UNKNOWN_PATH = "-"


class AccessLogMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # lifespan は素通しする。起動・終了の失敗は uvicorn がそのまま記録する。
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        started_at = time.monotonic()
        status: int | None = None

        async def send_and_record_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self._app(scope, receive, send_and_record_status)
        except Exception:
            logger.exception("unhandled error")
            if status is None:
                await _send_internal_error(send_and_record_status)
        finally:
            path = scope["path"] if scope["path"] in LOGGED_PATHS else UNKNOWN_PATH
            elapsed_ms = (time.monotonic() - started_at) * 1000
            logger.log(
                logging.DEBUG if path in DEBUG_PATHS else logging.INFO,
                "%s %s %s %.1fms",
                scope["method"],
                path,
                # 応答を始める前に取り消された処理(終了時の打ち切りなど)には、ステータスがない。
                status or "-",
                elapsed_ms,
            )


async def _send_internal_error(send: Send) -> None:
    status, body = refusal_response_parts(RequestRefusal.INTERNAL_ERROR)
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json"), (b"cache-control", b"no-store")],
        }
    )
    await send({"type": "http.response.body", "body": json.dumps(body).encode()})
