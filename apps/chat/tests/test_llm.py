"""応答の判定、エラー、期限、大きさの上限(CAA 4.2・4.3・5.2・5.3)。"""

import time

import anyio
import httpx2
import pytest

from loreley_chat import llm as llm_module
from loreley_chat.llm import LlmClientEnvironmentError, create_llm_client
from tests.support import (
    ScriptedLlm,
    completed,
    connection,
    delta,
    error_response,
    event,
    item_done,
    run_answer,
    sse_response,
    summary,
    text,
    unread_response,
)
from tests.test_llm_errors import QUOTA_VALUES


def error_code_of(response: bytes | httpx2.Response | Exception) -> str:
    events = run_answer(ScriptedLlm(response))
    last = events[-1]
    assert last.event_name == "error", summary(events)
    return last.error.code


def error_event_response(**error: str) -> bytes:
    return event("error", **error)


def failed_response(**error: str) -> bytes:
    return event("response.failed", response={"status": "failed", "error": error})


ERROR_FORMS = [
    lambda code: error_response(429, code=code),
    lambda code: error_event_response(code=code),
    # `error` に入れ子の形。
    lambda code: event("error", error={"code": code}),
    lambda code: failed_response(code=code),
]


@pytest.mark.parametrize("form", ERROR_FORMS)
@pytest.mark.parametrize("code", QUOTA_VALUES)
def test_a_quota_error_is_rejected_in_every_form(form, code: str) -> None:
    assert error_code_of(form(code)) == "llm_rejected"


@pytest.mark.parametrize("form", ERROR_FORMS)
@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("rate_limit_exceeded", "llm_unavailable"),
        ("context_length_exceeded", "context_too_long"),
        ("invalid_prompt", "llm_rejected"),
    ],
)
def test_the_other_codes_in_every_form(form, code: str, expected: str) -> None:
    assert error_code_of(form(code)) == expected


def test_the_quota_type_of_an_http_error_is_also_used() -> None:
    assert error_code_of(error_response(429, type="insufficient_quota")) == "llm_rejected"


def test_the_quota_type_of_a_nested_stream_error_is_also_used() -> None:
    body = event("error", error={"type": "insufficient_quota"})

    assert error_code_of(body) == "llm_rejected"


class TricklingStream(httpx2.AsyncByteStream):
    """期限より長い時間をかけて、少しずつ届く本文。"""

    async def __aiter__(self):
        for _ in range(100):
            await anyio.sleep(0.05)
            yield b" "


def test_an_error_body_that_keeps_trickling_is_given_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_module, "ERROR_BODY_DEADLINE_SECONDS", 0.2)
    started_at = time.monotonic()

    code = error_code_of(httpx2.Response(400, stream=TricklingStream()))

    assert code == "llm_rejected"
    assert time.monotonic() - started_at < 3


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (unread_response(500, b"<html>"), "llm_unavailable"),
        (unread_response(429), "llm_unavailable"),
        (unread_response(302, headers={"location": "http://other.invalid"}), "llm_rejected"),
        (unread_response(404, b"not found"), "llm_rejected"),
        # 大きすぎるエラー本文は読まず、ステータスで分類する。
        (error_response(429, code="insufficient_quota", message="x" * 70_000), "llm_unavailable"),
        (unread_response(400, b"junk", {"content-encoding": "gzip"}), "llm_rejected"),
        (httpx2.ConnectError("refused"), "llm_unavailable"),
        (httpx2.ConnectTimeout("slow"), "llm_unavailable"),
        (httpx2.ReadTimeout("idle"), "llm_unavailable"),
        (httpx2.RemoteProtocolError("cut"), "llm_unavailable"),
    ],
)
def test_an_http_or_transport_failure(response, expected: str) -> None:
    assert error_code_of(response) == expected


def refusal_item() -> dict:
    return {"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (b"data: {broken\n\n", "llm_invalid_response"),
        (b"data: [1]\n\n", "llm_invalid_response"),
        (b'data: {"no": "type"}\n\n', "llm_invalid_response"),
        (
            b'data: {"type":"response.output_text.delta","delta":"\\ud800"}\n\n',
            "llm_invalid_response",
        ),
        (
            b'data: {"type":"response.output_item.done","item":{"v":NaN}}\n\n',
            "llm_invalid_response",
        ),
        # `1e999` は JSON の解析を通って無限大になる。次の要求に送り返せない。
        (
            b'data: {"type":"response.output_item.done","item":{"v":[{"w":1e999}]}}\n\n',
            "llm_invalid_response",
        ),
        (
            b'data: {"type":"response.output_item.done","item":{"v":-1e999}}\n\n',
            "llm_invalid_response",
        ),
        (
            event("response.output_text.delta", delta="a", output_index=[0]),
            "llm_invalid_response",
        ),
        (
            event(
                "response.output_item.added",
                item={"type": "message", "phase": "commentary"},
                output_index={},
            ),
            "llm_invalid_response",
        ),
        (
            event(
                "response.output_item.done",
                item={"type": "message", "phase": "commentary"},
                output_index="0",
            ),
            "llm_invalid_response",
        ),
        (event("response.output_text.delta", delta="a", output_index=1.0), "llm_invalid_response"),
        (event("response.output_text.delta", delta="a", output_index=True), "llm_invalid_response"),
        (event("response.output_text.delta", delta=1), "llm_invalid_response"),
        (event("response.output_item.done", item="x"), "llm_invalid_response"),
        (event("response.refusal.delta", delta="no"), "llm_invalid_response"),
        (event("response.content_part.added", part={"type": "refusal"}), "llm_invalid_response"),
        (item_done(refusal_item()) + completed(), "llm_invalid_response"),
        (
            event(
                "response.incomplete",
                response={"incomplete_details": {"reason": "max_output_tokens"}},
            ),
            "answer_truncated",
        ),
        (
            event(
                "response.incomplete", response={"incomplete_details": {"reason": "content_filter"}}
            ),
            "llm_invalid_response",
        ),
        (event("response.incomplete"), "llm_invalid_response"),
        (delta("途中"), "llm_unavailable"),
        (b"", "llm_unavailable"),
        (b"data: [DONE]\n\n", "llm_unavailable"),
        (completed(), "llm_invalid_response"),
        (text("  \n "), "llm_invalid_response"),
        (item_done({"type": "function_call", "name": "x"}) + completed(), "llm_invalid_response"),
        (
            item_done({"type": "function_call", "call_id": "c", "name": ""}) + completed(),
            "llm_invalid_response",
        ),
        # `error` の後に `response.failed` が続いても、最初の 1 つで決める。
        (
            error_event_response(code="invalid_prompt") + failed_response(code="server_error"),
            "llm_rejected",
        ),
    ],
)
def test_an_unusable_response(body: bytes, expected: str) -> None:
    assert error_code_of(body) == expected


def test_a_success_response_that_is_not_an_event_stream_is_invalid() -> None:
    assert error_code_of(httpx2.Response(200, json={"status": "completed"})) == (
        "llm_invalid_response"
    )


def test_a_compressed_response_is_invalid() -> None:
    response = httpx2.Response(
        200,
        headers={"content-type": "text/event-stream", "content-encoding": "gzip"},
        stream=httpx2.ByteStream(text("答え")),
    )

    assert error_code_of(response) == "llm_invalid_response"


class ChunkedStream(httpx2.AsyncByteStream):
    def __init__(self, body: bytes, chunk_size: int) -> None:
        self._body = body
        self._chunk_size = chunk_size

    async def __aiter__(self):
        for start in range(0, len(self._body), self._chunk_size):
            yield self._body[start : start + self._chunk_size]


def chunked_response(body: bytes, chunk_size: int = 1000) -> httpx2.Response:
    return httpx2.Response(
        200,
        headers={"content-type": "text/event-stream"},
        stream=ChunkedStream(body, chunk_size),
    )


@pytest.mark.parametrize(("excess", "expected"), [(0, "no_citation"), (1, "llm_invalid_response")])
def test_the_total_limit_counts_the_received_bytes(
    monkeypatch: pytest.MonkeyPatch, excess: int, expected: str
) -> None:
    # 文の文字だけなら上限に遠く届かなくても、形式を含めた合計で打ち切る。
    body = delta("a") * 500 + completed()
    monkeypatch.setattr(llm_module, "MAX_RESPONSE_BYTES", len(body) - excess)

    events = run_answer(ScriptedLlm(chunked_response(body)))

    assert summary(events)[-1][1] == expected


def test_the_limits_are_the_values_of_the_design() -> None:
    assert llm_module.MAX_EVENT_BYTES == 20 * 1024 * 1024
    assert llm_module.MAX_RESPONSE_BYTES == 64 * 1024 * 1024
    assert llm_module.MAX_ERROR_BODY_BYTES == 64 * 1024


def test_a_completed_event_larger_than_one_mebibyte_is_accepted() -> None:
    large = event("response.completed", response={"output": "x" * (2 * 1024 * 1024)})

    events = run_answer(ScriptedLlm(chunked_response(delta("答え") + large, 65_536)))

    assert summary(events)[-1] == ("done", "no_citation")


def test_an_event_over_the_event_limit_is_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_module, "MAX_EVENT_BYTES", 200)

    assert error_code_of(delta("x" * 300) + completed()) == "llm_invalid_response"


def test_the_connection_has_the_idle_timeout_and_no_redirects() -> None:
    llm = ScriptedLlm(sse_response(text("答え")))

    run_answer(llm)

    assert llm.requests[0].extensions["timeout"] == {
        "connect": 5.0,
        "read": 300.0,
        "write": 300.0,
        "pool": 300.0,
    }
    assert llm.requests[0].headers["accept-encoding"] == "identity"
    assert llm.requests[0].headers["authorization"] == f"Bearer {connection.api_key}"


def test_a_broken_proxy_environment_fails_without_showing_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HTTPS_PROXY", "unknown://user:proxy-secret@host")

    async def main() -> None:
        async with create_llm_client(connection):
            pass

    with pytest.raises(LlmClientEnvironmentError) as raised:
        anyio.run(main)

    assert "proxy-secret" not in str(raised.value)
    assert raised.value.__context__ is None
