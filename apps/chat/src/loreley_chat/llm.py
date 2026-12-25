"""Responses API のクライアント(CAA 4.3・5.1・5.2)。

要求の組み立て、イベントの解釈、大きさの上限。
"""

import logging
import math
from collections.abc import AsyncIterator, Sequence
from contextlib import aclosing, asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import anyio
import httpx2
from pydantic_core import from_json

from loreley_chat import llm_errors
from loreley_chat.llm_errors import LlmError, LlmFailureKind

__all__ = [
    "CommentaryItem",
    "LlmClient",
    "LlmClientEnvironmentError",
    "LlmConnection",
    "LlmError",
    "LlmEvent",
    "LlmFailureKind",
    "ResponseCompleted",
    "TextDelta",
    "create_llm_client",
]

# `incomplete_details.reason` のうち、ログに出してよい値。
KNOWN_INCOMPLETE_REASONS = (
    "max_output_tokens",
    "content_filter",
    "max_messages",
    "steered",
    "reasoning_deadline_exceeded",
)
logger = logging.getLogger(__name__)

# 通信が止まったときの故障対策(CAA 4.2)。データが届いている間は打ち切らない。
CONNECT_TIMEOUT_SECONDS = 5.0
IDLE_TIMEOUT_SECONDS = 300.0
# 1 回の応答だけでメモリを使い切らないための上限(CAA 4.3)。
MAX_EVENT_BYTES = 20 * 1024 * 1024
MAX_RESPONSE_BYTES = 64 * 1024 * 1024
MAX_ERROR_BODY_BYTES = 64 * 1024
# 読み取りの期限は 1 回ごとなので、少しずつ届くエラー本文で止まらないようにする。
ERROR_BODY_DEADLINE_SECONDS = 5.0


@dataclass(frozen=True)
class LlmConnection:
    base_url: str  # `/v1` まで含み、末尾の `/` はない
    api_key: str = field(repr=False)  # 空なら `Authorization` を送らない
    model: str
    reasoning_effort: str  # 空なら送らない


@dataclass(frozen=True)
class TextDelta:
    output_index: int | None
    text: str


@dataclass(frozen=True)
class CommentaryItem:
    """`output_index` の項目は途中の説明で、回答に含めない。文より後に分かることもある。"""

    output_index: int | None


@dataclass(frozen=True)
class ResponseCompleted:
    # 出力の項目。推論や未知の項目も、次の呼び出しに内容を変えずに入れるので、JSON のまま持つ。
    items: list[dict[str, Any]]


LlmEvent = TextDelta | CommentaryItem | ResponseCompleted


class LlmClientEnvironmentError(Exception):
    """環境変数のプロキシ・証明書の設定から HTTP クライアントを作れない。メッセージは固定文。"""


class _ResponseTooLargeError(Exception):
    pass


class _LimitedStream(httpx2.AsyncByteStream):
    """受信した応答本文の合計バイト数を数え、上限を超えたら打ち切る。"""

    def __init__(self, stream: httpx2.AsyncByteStream, max_bytes: int) -> None:
        self._stream = stream
        self._max_bytes = max_bytes

    async def __aiter__(self) -> AsyncIterator[bytes]:
        num_bytes = 0
        async for chunk in self._stream:
            num_bytes += len(chunk)
            if num_bytes > self._max_bytes:
                raise _ResponseTooLargeError
            yield chunk

    async def aclose(self) -> None:
        await self._stream.aclose()


class LlmClient:
    def __init__(self, http: httpx2.AsyncClient, connection: LlmConnection) -> None:
        self._http = http
        self._connection = connection

    async def stream_response(
        self,
        *,
        instructions: str,
        input_items: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]],
        is_tool_call_allowed: bool,
    ) -> AsyncIterator[LlmEvent]:
        """1 回の呼び出し。正常に終わると、最後に `ResponseCompleted` を返す。失敗は `LlmError`。"""
        body: dict[str, Any] = {
            "model": self._connection.model,
            "stream": True,
            "instructions": instructions,
            "input": list(input_items),
            "tools": list(tools),
            # 省くと、応答が提供者に保存される。
            "store": False,
            "parallel_tool_calls": False,
        }
        if self._connection.reasoning_effort:
            body["reasoning"] = {"effort": self._connection.reasoning_effort}
        if not is_tool_call_allowed:
            body["tool_choice"] = "none"

        try:
            async with self._http.stream(
                "POST", f"{self._connection.base_url}/responses", json=body
            ) as response:
                if not response.is_success:
                    raise await self._status_error(response)
                if _is_compressed(response):
                    raise _invalid_response("the response is compressed")
                response.stream = _LimitedStream(response.stream, MAX_RESPONSE_BYTES)
                async with aclosing(self._events(response)) as events:
                    async for event in events:
                        yield event
        except _ResponseTooLargeError:
            raise _invalid_response("the response is too large") from None
        # `SSEError` は `TransportError` の下位なので、先に捕まえる。
        except httpx2.SSEError as error:
            raise _invalid_response(f"invalid event stream: {error}") from error
        except (httpx2.HTTPError, httpx2.InvalidURL) as error:
            detail = f"transport error: {type(error).__name__}"
            raise LlmError(LlmFailureKind.UNAVAILABLE, detail) from error

    async def _events(self, response: httpx2.Response) -> AsyncIterator[LlmEvent]:
        items: list[dict[str, Any]] = []
        async for sse in httpx2.EventSource(response, max_event_size=MAX_EVENT_BYTES):
            if sse.data in ("", "[DONE]"):
                continue
            payload = _parse_event(sse.data)
            match payload["type"]:
                case "response.output_text.delta":
                    text = payload.get("delta")
                    if not isinstance(text, str):
                        raise _invalid_response("a text delta is not a string")
                    yield TextDelta(_output_index(payload), text)
                case "response.output_item.added":
                    if _is_commentary(payload.get("item")):
                        yield CommentaryItem(_output_index(payload))
                case "response.output_item.done":
                    item = _checked_output_item(payload.get("item"))
                    items.append(item)
                    if _is_commentary(item):
                        yield CommentaryItem(_output_index(payload))
                case "response.content_part.added":
                    if _is_refusal(payload.get("part")):
                        raise _invalid_response("the model refused to answer")
                case str(name) if name.startswith("response.refusal."):
                    raise _invalid_response("the model refused to answer")
                case "error":
                    raise self._stream_error("error", _error_fields(payload))
                case "response.failed":
                    failed = payload.get("response")
                    error = failed.get("error") if isinstance(failed, dict) else None
                    raise self._stream_error("response.failed", error)
                case "response.incomplete":
                    raise _incomplete_error(payload.get("response"))
                case "response.completed":
                    yield ResponseCompleted(items)
                    return
        raise LlmError(LlmFailureKind.UNAVAILABLE, "the stream ended without a terminal event")

    def _stream_error(self, event_type: str, error: object) -> LlmError:
        fields = error if isinstance(error, dict) else {}
        kind = llm_errors.classify(
            status=None, code=fields.get("code"), error_type=fields.get("type")
        )
        detail = llm_errors.describe(status=None, error=fields, api_key=self._connection.api_key)
        return LlmError(kind, f"event={event_type} {detail}")

    async def _status_error(self, response: httpx2.Response) -> LlmError:
        error = await _read_error_object(response)
        status = response.status_code
        kind = llm_errors.classify(
            status=status, code=error.get("code"), error_type=error.get("type")
        )
        detail = llm_errors.describe(status=status, error=error, api_key=self._connection.api_key)
        return LlmError(kind, detail)


def _error_fields(payload: dict[str, Any]) -> dict[str, Any]:
    """`error` イベントのエラーの内容。最上位にある形と、`error` に入れ子の形の両方を読む。"""
    nested = payload.get("error")
    if isinstance(nested, dict):
        return nested
    # 最上位の `type` はイベントの種類で、エラーの種類ではない。
    return {key: value for key, value in payload.items() if key != "type"}


def _parse_event(data: str) -> dict[str, Any]:
    # 後で送り直せない単独のサロゲート(`\ud800` など)・NaN・Infinity と、深すぎる入れ子を拒否する。
    try:
        payload = from_json(data, allow_inf_nan=False)
    except ValueError as error:
        raise _invalid_response("an event is not valid JSON") from error
    if not isinstance(payload, dict) or not isinstance(payload.get("type"), str):
        raise _invalid_response("an event has no type")
    return payload


def _output_index(payload: dict[str, Any]) -> int | None:
    index = payload.get("output_index")
    # `bool` は `int` の下位なので、型そのもので比べる。
    if index is not None and type(index) is not int:
        raise _invalid_response("an output index is not an integer")
    return index


def _has_non_finite_number(value: object) -> bool:
    if isinstance(value, float):
        return not math.isfinite(value)
    if isinstance(value, dict):
        return any(map(_has_non_finite_number, value.values()))
    return isinstance(value, list) and any(map(_has_non_finite_number, value))


def _checked_output_item(item: object) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise _invalid_response("an output item is not an object")
    # 項目は次の要求でそのまま送り返す。`1e999` は解析を通って無限大になり、JSON にできない。
    if _has_non_finite_number(item):
        raise _invalid_response("an output item has a non-finite number")
    if item.get("type") == "function_call":
        if not all(isinstance(item.get(key), str) and item[key] for key in ("call_id", "name")):
            raise _invalid_response("a function call has no call_id or name")
    elif item.get("type") == "message":
        content = item.get("content")
        if isinstance(content, list) and any(map(_is_refusal, content)):
            raise _invalid_response("the model refused to answer")
    return item


def _is_refusal(part: object) -> bool:
    return isinstance(part, dict) and part.get("type") == "refusal"


def _is_commentary(item: object) -> bool:
    return (
        isinstance(item, dict)
        and item.get("type") == "message"
        and item.get("phase") == "commentary"
    )


def _incomplete_error(response: object) -> LlmError:
    details = response.get("incomplete_details") if isinstance(response, dict) else None
    reason = details.get("reason") if isinstance(details, dict) else None
    kind = (
        LlmFailureKind.ANSWER_TRUNCATED
        if reason == "max_output_tokens"
        else LlmFailureKind.INVALID_RESPONSE
    )
    # 接続先の文字列はそのまま出さない。切り詰めると、API キーの一部が伏せ字をすり抜ける。
    logged = reason if reason in KNOWN_INCOMPLETE_REASONS else "unknown"
    return LlmError(kind, f"event=response.incomplete reason={logged!r}")


def _invalid_response(detail: str) -> LlmError:
    return LlmError(LlmFailureKind.INVALID_RESPONSE, detail)


def _is_compressed(response: httpx2.Response) -> bool:
    encoding = response.headers.get("content-encoding", "identity")
    return encoding.strip().lower() != "identity"


async def _read_error_object(response: httpx2.Response) -> dict[str, Any]:
    """エラー応答の `error`。読めなければ空(分類はステータスでできる)。"""
    if _is_compressed(response):
        return {}
    body = bytearray()
    try:
        with anyio.fail_after(ERROR_BODY_DEADLINE_SECONDS):
            async for chunk in response.aiter_raw():
                body += chunk
                if len(body) > MAX_ERROR_BODY_BYTES:
                    return {}
        payload = from_json(bytes(body))
    except (httpx2.HTTPError, TimeoutError, ValueError) as error:
        logger.debug("the error body could not be read: %s", type(error).__name__)
        return {}
    error_object = payload.get("error") if isinstance(payload, dict) else None
    return error_object if isinstance(error_object, dict) else {}


def _create_http_client(
    api_key: str, transport: httpx2.AsyncBaseTransport | None
) -> httpx2.AsyncClient | None:
    """環境変数の設定が不正で作れなければ `None`。"""
    # 展開すると本文の大きさの上限が効かないので、圧縮を求めない。
    headers = {"Accept": "text/event-stream", "Accept-Encoding": "identity"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        # リダイレクトは追わない(文書と API キーを、設定していない接続先へ送らない)。
        # プロキシと証明書の環境変数には従う(`trust_env` は既定のまま)。
        return httpx2.AsyncClient(
            headers=headers,
            timeout=httpx2.Timeout(IDLE_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS),
            # 同時の質問数に上限を設けないので、接続の数でも待たせない。
            limits=httpx2.Limits(max_connections=None, max_keepalive_connections=20),
            follow_redirects=False,
            transport=transport,
        )
    except (httpx2.InvalidURL, ValueError, ImportError, OSError):
        return None


@asynccontextmanager
async def create_llm_client(
    connection: LlmConnection, *, transport: httpx2.AsyncBaseTransport | None = None
) -> AsyncIterator[LlmClient]:
    """プロセスで 1 つ作り、終了時に接続を閉じる。`transport` はテストの差し替え用。"""
    http = _create_http_client(connection.api_key, transport)
    # `except` の外で送出し、元の例外(プロキシの認証情報を含みうる)を連鎖させない。
    if http is None:
        raise LlmClientEnvironmentError(
            "invalid LLM client environment (check the proxy and certificate settings)"
        )
    async with http:
        yield LlmClient(http, connection)
