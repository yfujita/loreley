"""実際に出力されたログの全文(CAA 7.3・9)。`LOG_LEVEL=DEBUG` で uvicorn を起動して調べる。"""

import io
import logging
from typing import Any

import httpx2
import pytest

from loreley_chat.access_log import AccessLogMiddleware
from loreley_chat.auth import GUEST_CREDENTIAL_PATH
from loreley_chat.logging_setup import configure_logging
from loreley_chat.server import create_app
from tests.support import (
    API_KEY,
    DOC_ID,
    GUEST_TOKEN,
    SESSION_COOKIE,
    SESSION_TOKEN,
    FakeAuthApi,
    FakeMcp,
    ScriptedLlm,
    UnreachableMcp,
    answer_body,
    chat_config,
    document,
    error_response,
    event,
    guest_credential_response,
    llm_settings,
    mock_llm_opener,
    read,
    running_server,
    search,
    search_page,
    text,
    tool_error,
)

QUESTION = "MARK-QUESTION"
HISTORY = "MARK-HISTORY"
QUERY = "MARK-QUERY"
ANSWER = "MARK-ANSWER"
TITLE = "MARK-TITLE"
CONTENT = "MARK-CONTENT"
CONTENT_MARKS = (QUESTION, HISTORY, QUERY, ANSWER, TITLE, CONTENT, DOC_ID)


def marked_mcp() -> FakeMcp:
    return FakeMcp(
        search=lambda _: search_page(DOC_ID),
        get=lambda _: document(title=TITLE, content=CONTENT),
    )


def marked_body() -> dict[str, Any]:
    turn = {"question": HISTORY, "answer": HISTORY, "citations": []}
    return answer_body(QUESTION, history=[turn])


def logs_of(
    llm: ScriptedLlm,
    mcp: FakeMcp,
    *,
    body: dict[str, Any] | None = None,
    llm_enabled: bool = True,
    auth_api: FakeAuthApi | None = None,
    cookie: dict[str, str] = SESSION_COOKIE,
    capfd: pytest.CaptureFixture[str],
) -> tuple[str, str]:
    """(出力されたログの全文, 応答の本文)"""
    stream = io.StringIO()
    configure_logging(level="DEBUG", secret=API_KEY, stream=stream)
    app = create_app(
        chat_config(llm_settings() if llm_enabled else None),
        open_llm=mock_llm_opener(llm),
        open_auth=(auth_api or FakeAuthApi()).opener,
        open_session=mcp.open_session,
    )
    with running_server(AccessLogMiddleware(app)) as port:
        url = f"http://127.0.0.1:{port}"
        response = httpx2.post(
            f"{url}/api/chat/v1/answers?q={QUERY}",
            json=body or marked_body(),
            headers={"Origin": url} | cookie,
            trust_env=False,
        )
    captured = capfd.readouterr()
    return stream.getvalue() + captured.out + captured.err, response.text


@pytest.mark.parametrize(
    ("llm", "mcp"),
    [
        (ScriptedLlm(search(QUERY), read(), text(f"{ANSWER}[出典1]")), marked_mcp()),
        (ScriptedLlm(search(QUERY), text(ANSWER)), FakeMcp(search=lambda _: search_page())),
        (ScriptedLlm(search(QUERY), text(ANSWER)), marked_mcp()),
        (ScriptedLlm(search(QUERY), text(ANSWER)), FakeMcp(search=tool_error)),
        (ScriptedLlm(search(QUERY)), marked_mcp()),
        (
            ScriptedLlm(error_response(400, code="context_length_exceeded", message=QUESTION)),
            marked_mcp(),
        ),
    ],
    ids=["answered", "not_found", "no_citation", "tool_error", "call_limit", "context_too_long"],
)
def test_normal_and_business_cases_log_no_content(
    llm: ScriptedLlm,
    mcp: FakeMcp,
    restore_logging: None,
    capfd: pytest.CaptureFixture[str],
) -> None:
    logs, _ = logs_of(llm, mcp, capfd=capfd)

    assert "answer result=" in logs
    assert "POST /api/chat/v1/answers 200" in logs
    for mark in (*CONTENT_MARKS, API_KEY, SESSION_TOKEN):
        assert mark not in logs


def test_a_refusal_before_the_start_logs_no_content(
    restore_logging: None, capfd: pytest.CaptureFixture[str]
) -> None:
    logs, _ = logs_of(
        ScriptedLlm(text(ANSWER)),
        marked_mcp(),
        body=marked_body() | {"llm_model": "other"},
        capfd=capfd,
    )

    assert "POST /api/chat/v1/answers 409" in logs
    for mark in (*CONTENT_MARKS, API_KEY):
        assert mark not in logs


def http_error(status: int) -> httpx2.Response:
    return error_response(status, type="t", code="c", message=f"llm-cause {API_KEY}")


@pytest.mark.parametrize(
    ("llm", "mcp", "cause"),
    [
        (ScriptedLlm(text(ANSWER)), UnreachableMcp(), "ConnectError"),
        (ScriptedLlm(http_error(401)), marked_mcp(), "status=401 type='t' code='c'"),
        (ScriptedLlm(http_error(429)), marked_mcp(), "llm-cause ***"),
        (ScriptedLlm(http_error(500)), marked_mcp(), "llm-cause ***"),
        (ScriptedLlm(httpx2.ConnectError(f"refused {API_KEY}")), marked_mcp(), "ConnectError"),
        (ScriptedLlm(httpx2.RemoteProtocolError("cut")), marked_mcp(), "RemoteProtocolError"),
        (
            ScriptedLlm(event("error", code="c", message="m" * 490 + API_KEY)),
            marked_mcp(),
            "event=error",
        ),
        (
            ScriptedLlm(
                event(
                    "response.incomplete",
                    response={"incomplete_details": {"reason": "max_output_tokens"}},
                )
            ),
            marked_mcp(),
            "max_output_tokens",
        ),
        (ScriptedLlm(RuntimeError("unexpected-cause")), marked_mcp(), "unexpected-cause"),
        (
            ScriptedLlm(event("error", error={"code": "nested-code", "message": "llm-cause"})),
            marked_mcp(),
            "code='nested-code' message='llm-cause'",
        ),
    ],
)
def test_abnormal_cases_log_the_cause_but_never_the_key(
    llm: ScriptedLlm,
    mcp: FakeMcp,
    cause: str,
    restore_logging: None,
    capfd: pytest.CaptureFixture[str],
) -> None:
    logs, response = logs_of(llm, mcp, capfd=capfd)

    assert " ERROR loreley_chat.answer " in logs
    assert "Traceback" in logs
    assert cause in logs
    assert API_KEY not in logs
    assert API_KEY[:8] not in logs
    assert SESSION_TOKEN not in logs
    for leaked in (
        "llm-cause",
        "unexpected-cause",
        "Traceback",
        "ConnectError",
        "llm.invalid",
        "mcp.invalid",
        API_KEY,
    ):
        assert leaked not in response


@pytest.mark.parametrize(
    ("llm", "mcp"),
    [
        (ScriptedLlm(search(QUERY), read(), text(f"{ANSWER}[出典1]")), marked_mcp()),
        (ScriptedLlm(search(QUERY), text(ANSWER)), FakeMcp(search=tool_error)),
        (ScriptedLlm(text(ANSWER)), UnreachableMcp()),
        (ScriptedLlm(http_error(500)), marked_mcp()),
    ],
    ids=["answered", "tool_error", "mcp_unreachable", "llm_error"],
)
def test_the_guest_credential_never_reaches_the_logs_the_response_or_the_llm(
    llm: ScriptedLlm,
    mcp: FakeMcp,
    restore_logging: None,
    capfd: pytest.CaptureFixture[str],
) -> None:
    auth_api = FakeAuthApi()
    auth_api.respond_guest_credential = lambda _: guest_credential_response()

    logs, response = logs_of(llm, mcp, auth_api=auth_api, cookie={}, capfd=capfd)

    assert [request.url.path for request in auth_api.requests] == [GUEST_CREDENTIAL_PATH]
    assert "POST /api/chat/v1/answers 200" in logs
    assert GUEST_TOKEN[:8] not in logs
    assert GUEST_TOKEN[:8] not in response
    for request in llm.requests:
        assert GUEST_TOKEN[:8] not in request.content.decode() + str(request.headers)


def test_the_noisy_loggers_are_restricted(restore_logging: None) -> None:
    configure_logging(level="DEBUG", stream=io.StringIO())

    for name in ("httpx2", "httpcore2", "uvicorn.access", "mcp"):
        assert logging.getLogger(name).getEffectiveLevel() == logging.ERROR


@pytest.mark.parametrize("padding", [0, 90])
def test_an_unknown_incomplete_reason_never_logs_a_part_of_the_key(
    padding: int, capfd: pytest.CaptureFixture[str]
) -> None:
    # 長さで切り詰めると、境界をまたぐキーの前半が残る。
    reason = "x" * padding + API_KEY
    llm = ScriptedLlm(
        event("response.incomplete", response={"incomplete_details": {"reason": reason}})
    )

    logs, _ = logs_of(llm, marked_mcp(), capfd=capfd)

    assert "reason='unknown'" in logs
    assert API_KEY[:8] not in logs
