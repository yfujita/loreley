"""OpenAI 互換の LLM クライアント(arch 7.7)。ローカルの HTTP スタブだけを使う。"""

import gzip
import io
import json
import logging
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from loreley_indexer.common.log_setup import configure_logging
from loreley_indexer.infrastructure.llm import (
    LlmClientEnvironmentError,
    LlmCompletion,
    LlmFailure,
    LlmFailureKind,
    LlmResult,
    OpenAICompatibleConfig,
    OpenAICompatibleLlmClient,
    openai_compatible,
)
from loreley_indexer.infrastructure.llm.openai_compatible import (
    MAX_ERROR_BODY_BYTES,
    MAX_RESPONSE_BYTES,
)
from tests.infrastructure.llm.chat_stub import ChatReply, ChatStub, chat_stub, completion_body

MODEL = "configured-model"
API_KEY = "SENTINEL-API-KEY"
PROMPT = "SENTINEL-PROMPT"
MAX_COMPLETION_TOKENS = 321
PROVIDER_ERROR = LlmFailure(LlmFailureKind.PROVIDER_ERROR)
TRUNCATED_REASON = "truncated by max_completion_tokens"


PROXY_VARIABLES = ("http_proxy", "https_proxy", "all_proxy", "no_proxy")


def clear_proxy_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """開発環境のプロキシと証明書の設定が、テストに混ざらないようにする。"""
    for name in PROXY_VARIABLES:
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)


def make_config(
    base_url: str, *, api_key: str | None = API_KEY, timeout_seconds: float = 5.0
) -> OpenAICompatibleConfig:
    return OpenAICompatibleConfig(
        base_url=base_url,
        model=MODEL,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
        max_completion_tokens=MAX_COMPLETION_TOKENS,
    )


@contextmanager
def client_for(
    reply: ChatReply, **config: object
) -> Iterator[tuple[OpenAICompatibleLlmClient, ChatStub]]:
    with chat_stub(lambda: reply) as stub:
        client = OpenAICompatibleLlmClient(make_config(stub.base_url, **config))
        try:
            yield client, stub
        finally:
            client.close()


def result_of(reply: ChatReply, **config: object) -> LlmResult:
    """1 回だけ送ったことも確かめる(再試行は呼び出し側が行う)。"""
    with client_for(reply, **config) as (client, stub):
        result = client.generate(PROMPT)
        assert len(stub.requests) == 1
        return result


def reply_with_choice(finish_reason: str = "stop", **message: object) -> ChatReply:
    choice = {"message": message, "finish_reason": finish_reason}
    return ChatReply(body=completion_body(choices=[choice]))


# --- リクエスト ---


def test_the_request_has_only_the_model_the_prompt_and_the_token_limit() -> None:
    with client_for(ChatReply(body=completion_body())) as (client, stub):
        client.generate(PROMPT)

    [request] = stub.requests
    assert request.path == "/v1/chat/completions"
    assert request.body == {
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT}],
        "max_completion_tokens": MAX_COMPLETION_TOKENS,
    }
    assert request.headers["authorization"] == f"Bearer {API_KEY}"
    assert request.headers["accept-encoding"] == "identity"


def test_no_authorization_header_is_sent_without_an_api_key() -> None:
    with client_for(ChatReply(body=completion_body()), api_key=None) as (client, stub):
        client.generate(PROMPT)

    assert "authorization" not in stub.requests[0].headers


def test_the_api_key_is_not_in_the_representation_of_the_config() -> None:
    assert API_KEY not in repr(make_config("http://127.0.0.1/v1"))


# --- 正常な応答 ---


def test_the_text_and_the_model_of_the_response_are_returned() -> None:
    result = result_of(ChatReply(body=completion_body("the summary")))

    assert result == LlmCompletion(text="the summary", model="stub-model-2026")


@pytest.mark.parametrize("model", [None, "", "   "])
def test_the_configured_model_is_used_when_the_response_has_no_model_name(model) -> None:
    result = result_of(ChatReply(body=completion_body(model=model)))

    assert result == LlmCompletion(text="a summary", model=MODEL)


def test_the_configured_model_is_used_when_the_model_field_is_absent() -> None:
    body = completion_body()
    del body["model"]

    assert result_of(ChatReply(body=body)) == LlmCompletion(text="a summary", model=MODEL)


@pytest.mark.parametrize("refusal", [None, ""])
def test_an_empty_refusal_field_is_not_a_refusal(refusal) -> None:
    result = result_of(reply_with_choice(content="text", refusal=refusal))

    assert isinstance(result, LlmCompletion)


def test_a_truncated_output_with_text_is_accepted() -> None:
    result = result_of(reply_with_choice("length", content="partial"))

    assert result == LlmCompletion(text="partial", model="stub-model-2026")


def test_a_surrogate_pair_is_accepted_as_one_character() -> None:
    result = result_of(ChatReply(body=completion_body("\U0001f600")))  # `\ud83d\ude00` で届く

    assert result == LlmCompletion(text="\U0001f600", model="stub-model-2026")


def test_a_response_at_the_size_limit_is_accepted() -> None:
    body = json.dumps(completion_body()).encode()
    padded = body + b" " * (MAX_RESPONSE_BYTES - len(body))

    assert isinstance(result_of(ChatReply(raw=padded)), LlmCompletion)


# --- 失敗 ---


@pytest.mark.parametrize("status", [301, 302, 307, 400, 401, 404, 429, 500, 503])
def test_a_status_other_than_2xx_is_a_provider_error_and_is_not_followed(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    reply = ChatReply(
        status=status, body=completion_body(), headers={"location": "/v1/chat/completions"}
    )

    assert result_of(reply) == PROVIDER_ERROR
    assert f"status={status}" in caplog.text


# --- エラー応答の原因の区別 ---


def error_body(**error: object) -> bytes:
    return json.dumps({"error": error}).encode()


def failure_log_of(reply: ChatReply, caplog: pytest.LogCaptureFixture, **config: object) -> str:
    """2xx 以外の応答のログ。結果は、本文がどうであっても `PROVIDER_ERROR`。"""
    assert result_of(reply, **config) == PROVIDER_ERROR
    [record] = caplog.records
    return record.getMessage()


def expected_log(status: int, error_type: str = "-", error_code: str = "-") -> str:
    return (
        f"llm request failed: kind=provider_error status={status} "
        f"error_type={error_type} error_code={error_code}"
    )


@pytest.mark.parametrize("label", sorted(openai_compatible.KNOWN_ERROR_LABELS))
def test_the_type_and_the_code_of_an_error_response_are_logged(
    label: str, caplog: pytest.LogCaptureFixture
) -> None:
    body = error_body(
        message="SENTINEL-MESSAGE", type="insufficient_quota", code=label, param="SENTINEL-PARAM"
    )

    message = failure_log_of(ChatReply(status=429, raw=body), caplog)

    assert message == expected_log(429, "insufficient_quota", label)
    assert "SENTINEL" not in caplog.text


@pytest.mark.parametrize(
    "value",
    [
        "confidential_project_name",  # 形は識別子でも、一覧にない値
        "sk-proj-abc123",
        "you exceeded your quota",
        "Insufficient_Quota",
        "insufficient_quota\n",
        "",
        429,
        None,
        ["insufficient_quota"],
        {"code": "nested"},
    ],
)
def test_a_value_that_is_not_a_known_label_is_not_logged(
    value: object, caplog: pytest.LogCaptureFixture
) -> None:
    body = error_body(type=value, code=value)

    assert failure_log_of(ChatReply(status=400, raw=body), caplog) == expected_log(400)


UNREADABLE_ERROR_BODIES = {
    "empty": ChatReply(status=500, raw=b""),
    "not-json": ChatReply(status=500, raw=b"SENTINEL <html>"),
    "too-deep": ChatReply(status=500, raw=b"[" * 60_000),
    "not-an-object": ChatReply(status=500, body=["error"]),
    "no-error": ChatReply(status=500, body={"type": "api_error"}),
    "error-not-an-object": ChatReply(status=500, body={"error": "api_error"}),
    "too-large": ChatReply(
        status=500, raw=error_body(type="api_error") + b" " * MAX_ERROR_BODY_BYTES
    ),
    # 圧縮は求めていないので、圧縮された本文は読まない。
    "compressed": ChatReply(
        status=500,
        raw=gzip.compress(error_body(type="api_error")),
        headers={"content-encoding": "gzip"},
    ),
    "compressed-with-trailing-data": ChatReply(
        status=500,
        raw=gzip.compress(error_body(type="api_error")) + b"x" * MAX_RESPONSE_BYTES,
        headers={"content-encoding": "gzip"},
    ),
    "disconnected": ChatReply(status=500, raw=error_body(type="api_error"), missing_bytes=10),
}


@pytest.mark.parametrize(
    "reply", UNREADABLE_ERROR_BODIES.values(), ids=UNREADABLE_ERROR_BODIES.keys()
)
def test_an_unreadable_error_body_keeps_the_status_in_the_log(
    reply: ChatReply, caplog: pytest.LogCaptureFixture
) -> None:
    assert failure_log_of(reply, caplog) == expected_log(500)


def test_a_timeout_while_reading_the_error_body_is_still_a_provider_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    reply = ChatReply(status=503, raw=error_body(type="api_error"), hold_body=threading.Event())

    assert failure_log_of(reply, caplog, timeout_seconds=0.2) == expected_log(503)


def test_an_error_body_that_trickles_in_is_given_up_at_the_deadline(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(openai_compatible, "ERROR_BODY_DEADLINE_SECONDS", 0.2)
    body = error_body(type="api_error", message="x" * 200)
    reply = ChatReply(status=500, raw=body, byte_interval_seconds=0.05)  # 全体では 10 秒以上

    with client_for(reply) as (client, _stub):
        started_at = time.monotonic()
        result = client.generate(PROMPT)
        elapsed_seconds = time.monotonic() - started_at

    assert result == PROVIDER_ERROR
    assert elapsed_seconds < 3
    assert caplog.messages == [expected_log(500)]


def test_an_error_body_at_the_size_limit_is_read(caplog: pytest.LogCaptureFixture) -> None:
    body = error_body(type="api_error")
    padded = body + b" " * (MAX_ERROR_BODY_BYTES - len(body))

    message = failure_log_of(ChatReply(status=500, raw=padded), caplog)

    assert message == expected_log(500, "api_error")


def test_a_response_body_that_trickles_in_times_out(caplog: pytest.LogCaptureFixture) -> None:
    # 1 バイトごとの間隔は読み取りのタイムアウトより短く、全体では 4 秒以上かかる。
    reply = ChatReply(body=completion_body(), byte_interval_seconds=0.05)

    with client_for(reply, timeout_seconds=0.3) as (client, _stub):
        started_at = time.monotonic()
        result = client.generate(PROMPT)
        elapsed_seconds = time.monotonic() - started_at

    assert result == LlmFailure(LlmFailureKind.TIMEOUT)
    assert elapsed_seconds < 3
    assert caplog.messages == ["llm request failed: kind=timeout error=ReadTimeout"]


INVALID_REPLIES = {
    "not-json": ChatReply(raw=b"<html>"),
    "not-utf8": ChatReply(raw=b"\xff\xfe\xfa"),
    "too-deep": ChatReply(raw=b"[" * 100_000),
    "not-an-object": ChatReply(body=["choices"]),
    "no-choices": ChatReply(body={"model": "m"}),
    "empty-choices": ChatReply(body=completion_body(choices=[])),
    "choices-not-a-list": ChatReply(body=completion_body(choices={"message": {}})),
    "choice-not-an-object": ChatReply(body=completion_body(choices=["text"])),
    "no-message": ChatReply(body=completion_body(choices=[{"finish_reason": "stop"}])),
    "null-content": reply_with_choice(content=None),
    "no-content": reply_with_choice(),
    "blank-content": reply_with_choice(content=" \n "),
    "content-not-a-string": reply_with_choice(content=[{"type": "text", "text": "x"}]),
    "refusal": reply_with_choice(content="text", refusal="I cannot help with that"),
    "content-filter": reply_with_choice("content_filter", content="text"),
    "numeric-model": ChatReply(body=completion_body(model=4)),
    "list-model": ChatReply(body=completion_body(model=["m"])),
    "object-model": ChatReply(body=completion_body(model={"id": "m"})),
    # 単独のサロゲートは UTF-8 にできず、後で索引に書き戻せない。
    "surrogate-content": reply_with_choice(content="text\ud800"),
    "surrogate-model": ChatReply(body=completion_body(model="m\udfff")),
    "broken-compression": ChatReply(raw=b"not gzip", headers={"content-encoding": "gzip"}),
}


@pytest.mark.parametrize("reply", INVALID_REPLIES.values(), ids=INVALID_REPLIES.keys())
def test_an_unusable_response_is_a_provider_error(
    reply: ChatReply, caplog: pytest.LogCaptureFixture
) -> None:
    assert result_of(reply) == PROVIDER_ERROR
    assert TRUNCATED_REASON not in caplog.text


@pytest.mark.parametrize("content", [None, "", "  "])
def test_a_truncated_output_without_text_is_reported_as_truncated(
    content, caplog: pytest.LogCaptureFixture
) -> None:
    assert result_of(reply_with_choice("length", content=content)) == PROVIDER_ERROR
    assert TRUNCATED_REASON in caplog.text


def test_a_response_above_the_size_limit_is_a_provider_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert result_of(ChatReply(raw=b" " * (MAX_RESPONSE_BYTES + 1))) == PROVIDER_ERROR
    assert "too large" in caplog.text


@pytest.mark.parametrize(
    "trailing_data", [b"", b"x" * MAX_RESPONSE_BYTES], ids=["gzip", "gzip-with-trailing-data"]
)
def test_a_compressed_response_is_a_provider_error_without_being_read(
    trailing_data: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    reply = ChatReply(
        raw=gzip.compress(json.dumps(completion_body()).encode()) + trailing_data,
        headers={"content-encoding": "gzip"},
    )

    assert result_of(reply) == PROVIDER_ERROR
    assert "reason=the response is compressed" in caplog.text


def test_a_response_marked_as_identity_is_read() -> None:
    reply = ChatReply(body=completion_body(), headers={"content-encoding": "identity"})

    assert isinstance(result_of(reply), LlmCompletion)


@pytest.mark.parametrize(
    "reply",
    [ChatReply(disconnect=True), ChatReply(raw=b"{", missing_bytes=10)],
    ids=["before-the-response", "during-the-body"],
)
def test_a_disconnection_is_a_connection_failure(reply: ChatReply) -> None:
    assert result_of(reply) == LlmFailure(LlmFailureKind.CONNECTION)


def test_a_refused_connection_is_a_connection_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    with socket.socket() as probe:  # bind してすぐ閉じたポートには、だれも待ち受けていない
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    client = OpenAICompatibleLlmClient(make_config(f"http://127.0.0.1:{port}/v1"))

    assert client.generate(PROMPT) == LlmFailure(LlmFailureKind.CONNECTION)
    client.close()


def test_a_slow_response_is_a_timeout_after_the_configured_seconds() -> None:
    reply = ChatReply(body=completion_body(), hold=threading.Event())

    with client_for(reply, timeout_seconds=0.2) as (client, _stub):
        started_at = time.monotonic()
        result = client.generate(PROMPT)
        elapsed_seconds = time.monotonic() - started_at

    assert result == LlmFailure(LlmFailureKind.TIMEOUT)
    assert elapsed_seconds < 3  # 設定した値が渡らなければ、ここを超える


def test_a_url_the_library_cannot_parse_is_a_provider_error() -> None:
    client = OpenAICompatibleLlmClient(make_config("http://[::1/v1"))

    assert client.generate(PROMPT) == PROVIDER_ERROR
    client.close()


@pytest.mark.parametrize(
    "base_url",
    ["http://a..b/v1", f"http://{'a' * 64}.invalid/v1"],
    ids=["empty-label", "long-label"],
)
def test_a_host_name_that_cannot_be_encoded_is_a_provider_error(
    base_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear_proxy_environment(monkeypatch)
    client = OpenAICompatibleLlmClient(make_config(base_url))

    assert client.generate(PROMPT) == PROVIDER_ERROR
    client.close()


def test_a_prompt_that_cannot_be_encoded_is_a_provider_error_and_is_not_sent(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with client_for(ChatReply(body=completion_body())) as (client, stub):
        result = client.generate(f"{PROMPT}\ud800")

    assert result == PROVIDER_ERROR
    assert stub.requests == []
    assert "SENTINEL" not in caplog.text


# --- 環境変数のプロキシと証明書(`llm.invalid` は名前解決できないので、外部には出ない) ---


def test_the_request_goes_through_the_proxy_of_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_proxy_environment(monkeypatch)
    with chat_stub(lambda: ChatReply(body=completion_body())) as proxy:
        monkeypatch.setenv("HTTP_PROXY", proxy.base_url.removesuffix("/v1"))
        client = OpenAICompatibleLlmClient(make_config("http://llm.invalid/v1"))

        result = client.generate(PROMPT)
        client.close()

    assert isinstance(result, LlmCompletion)
    assert [request.path for request in proxy.requests] == [
        "http://llm.invalid/v1/chat/completions"
    ]


def test_a_proxy_that_refuses_the_tunnel_is_a_connection_failure(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    clear_proxy_environment(monkeypatch)
    with chat_stub(lambda: ChatReply()) as proxy:  # `CONNECT` には 501 を返す
        monkeypatch.setenv("HTTPS_PROXY", proxy.base_url.removesuffix("/v1"))
        client = OpenAICompatibleLlmClient(make_config("https://llm.invalid/v1"))

        result = client.generate(PROMPT)
        client.close()

    assert result == LlmFailure(LlmFailureKind.CONNECTION)
    assert "error=ProxyError" in caplog.text


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("HTTPS_PROXY", "http://user:SENTINEL-PW/REST@proxy:80"),
        ("HTTPS_PROXY", "ftp://user:SENTINEL-PW@proxy:80"),
        ("HTTPS_PROXY", "socks5://user:SENTINEL-PW@proxy:80"),  # `socksio` がない
        ("SSL_CERT_FILE", "/nonexistent/SENTINEL-CERT"),
    ],
    ids=["invalid-url", "unknown-scheme", "missing-package", "missing-certificate"],
)
def test_an_unusable_environment_is_a_fixed_error_without_the_values(
    name: str, value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear_proxy_environment(monkeypatch)
    monkeypatch.setenv(name, value)

    with pytest.raises(LlmClientEnvironmentError) as error_info:
        OpenAICompatibleLlmClient(make_config("http://llm.invalid/v1"))

    error = error_info.value
    assert str(error) == (
        "invalid LLM client environment (check the proxy and certificate settings)"
    )
    assert error.__context__ is None
    assert error.__cause__ is None


def test_a_closed_client_refuses_to_send() -> None:
    with client_for(ChatReply(body=completion_body())) as (client, stub):
        client.close()

        with pytest.raises(RuntimeError):
            client.generate(PROMPT)
    assert stub.requests == []


# --- ログ(R9) ---


@pytest.mark.usefixtures("restore_logging")
def test_neither_the_key_nor_the_prompt_nor_the_response_is_logged_even_with_debug() -> None:
    stream = io.StringIO()
    # 秘密値の伏せ字に頼らず、そもそもログに出ないことを確かめる。
    configure_logging(level="DEBUG", secrets=[], stream=stream)
    sentinel_header = {"x-request-id": "SENTINEL-HEADER"}
    replies = [
        ChatReply(body=completion_body("SENTINEL-SUMMARY"), headers=sentinel_header),
        ChatReply(status=401, body={"error": {"message": "SENTINEL-ERROR"}}),
        ChatReply(raw=b"SENTINEL-BROKEN", headers=sentinel_header),
        ChatReply(body=completion_body(model=["SENTINEL-MODEL"])),
        reply_with_choice(content="SENTINEL-CONTENT", refusal="SENTINEL-REFUSAL"),
        ChatReply(raw=b"SENTINEL-GZIP", headers={"content-encoding": "gzip"}),
        ChatReply(raw=b"SENTINEL-PARTIAL", missing_bytes=10),
    ]

    for reply in replies:
        result_of(reply)

    output = stream.getvalue()
    assert "SENTINEL" not in output
    assert "127.0.0.1" not in output  # 接続先の URL も出ない
    assert "Traceback" not in output
    logger_names = {line.split()[3] for line in output.splitlines()}
    assert logger_names == {"loreley_indexer.infrastructure.llm.openai_compatible"}
    assert len(output.splitlines()) == len(replies) - 1  # 失敗ごとに 1 行(成功は出さない)


def test_the_failure_log_of_a_transport_error_has_the_class_name_only(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)

    result_of(ChatReply(disconnect=True))

    assert [record.getMessage() for record in caplog.records] == [
        "llm request failed: kind=connection error=RemoteProtocolError"
    ]
