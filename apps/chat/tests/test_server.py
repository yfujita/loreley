"""要求の検査、CEP-02、送り先の照合、無効時(CA 2〜4 章、CAA 6.1)。"""

import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import anyio
import fastapi.routing
import httpx2
import pytest
from starlette.testclient import TestClient

from loreley_chat import server
from loreley_chat.access_log import AccessLogMiddleware
from loreley_chat.auth import GUEST_CREDENTIAL_PATH, ME_PATH
from loreley_chat.main import build_app
from loreley_chat.server import create_app
from tests.support import (
    DOC_ID,
    GUEST_TOKEN,
    LLM_HOST,
    LLM_MODEL,
    OTHER_DOC_ID,
    SESSION_COOKIE,
    SESSION_TOKEN,
    FakeAuthApi,
    FakeMcp,
    ScriptedLlm,
    answer_body,
    chat_config,
    error_response,
    guest_credential_response,
    llm_settings,
    me_response,
    mock_llm_opener,
    read,
    search,
    sse_response,
    text,
)

BASE_URL = "http://127.0.0.1:8004"
ORIGIN = {"Origin": BASE_URL}
ANSWERS = "/api/chat/v1/answers"
STATUS = "/api/chat/v1/status"


class Stubs:
    def __init__(self) -> None:
        self.llm = ScriptedLlm(text("答え"))
        self.mcp = FakeMcp()
        self.auth = FakeAuthApi()

    @property
    def is_untouched(self) -> bool:
        return not self.llm.requests and self.mcp.num_sessions == 0


@contextmanager
def chat_client(
    stubs: Stubs, *, enabled: bool = True, public_origin: str = ""
) -> Iterator[TestClient]:
    """ログイン済みのブラウザ。公開構成では、Cookie と Host を `public_origin` のものにする。"""
    app = create_app(
        chat_config(llm_settings() if enabled else None, public_origin=public_origin),
        open_llm=mock_llm_opener(stubs.llm),
        open_auth=stubs.auth.opener,
        open_session=stubs.mcp.open_session,
    )
    cookie_name = "__Host-loreley_session" if public_origin else "loreley_session"
    with TestClient(app, base_url=public_origin or BASE_URL) as client:
        client.cookies.set(cookie_name, SESSION_TOKEN)
        yield client


@pytest.fixture
def stubs() -> Stubs:
    return Stubs()


@pytest.fixture
def client(stubs: Stubs) -> Iterator[TestClient]:
    with chat_client(stubs) as test_client:
        yield test_client


def post(client: TestClient, body: Any = None, **headers: str) -> httpx2.Response:
    body = answer_body() if body is None else body
    return client.post(ANSWERS, json=body, headers=ORIGIN | headers)


def assert_refused(
    response: httpx2.Response, status: int, code: str, *, retryable: bool = False
) -> None:
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"
    error = response.json()["error"]
    assert (error["code"], error["retryable"]) == (code, retryable)
    assert set(error) == {"code", "message", "retryable"}


def test_the_answer_is_streamed_as_server_sent_events(client: TestClient) -> None:
    response = post(client)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.text == (
        'event: status\ndata: {"phase":"thinking"}\n\n'
        'event: delta\ndata: {"text":"答え"}\n\n'
        'event: done\ndata: {"outcome":"no_citation","incomplete":false,'
        '"queries":[],"citations":[]}\n\n'
    )


def test_an_error_after_the_start_is_an_event(stubs: Stubs) -> None:
    stubs.llm = ScriptedLlm(error_response(500, message="internal detail"))

    with chat_client(stubs) as client:
        response = post(client)

    assert response.status_code == 200
    assert response.text.endswith(
        'event: error\ndata: {"error":{"code":"llm_unavailable",'
        '"message":"the language model is unavailable","retryable":true}}\n\n'
    )
    assert "internal detail" not in response.text


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost:8090", "[::1]:8004"])
def test_loopback_hosts_are_accepted(client: TestClient, host: str) -> None:
    assert post(client, Host=host, Origin=f"http://{host}").status_code == 200
    assert client.get(STATUS, headers={"Host": host}).status_code == 200


@pytest.mark.parametrize(
    "host", ["evil.example.test", "chat:8004", "127.0.0.1.evil.test", "localhost:abc"]
)
def test_other_hosts_are_rejected(client: TestClient, stubs: Stubs, host: str) -> None:
    assert_refused(post(client, Host=host, Origin=f"http://{host}"), 421, "host_not_allowed")
    assert_refused(client.get(STATUS, headers={"Host": host}), 421, "host_not_allowed")
    assert stubs.is_untouched


@pytest.mark.parametrize(
    "origin",
    [
        "http://evil.example.test",
        "http://localhost:8004",
        "https://127.0.0.1:8004",
        "http://127.0.0.1:8005",
        "null",
    ],
)
def test_other_origins_are_rejected(client: TestClient, stubs: Stubs, origin: str) -> None:
    assert_refused(post(client, Origin=origin), 403, "origin_not_allowed")
    assert stubs.is_untouched


def test_the_origin_is_required(client: TestClient) -> None:
    assert_refused(client.post(ANSWERS, json=answer_body()), 403, "origin_not_allowed")


def invalid_bodies() -> list[Any]:
    body = answer_body()
    turn = {"question": "q", "answer": "a", "citations": []}
    return [
        [],
        body | {"unknown": 1},
        body | {"question": ""},
        body | {"question": " \n　"},
        body | {"question": 1},
        body | {"history": None},
        body | {"history": [turn | {"question": ""}]},
        body | {"history": [turn | {"answer": None}]},
        body | {"history": [turn | {"extra": 1}]},
        body | {"history": [turn | {"citations": [{"document_id": "A" * 64, "title": "t"}]}]},
        body | {"history": [turn | {"citations": [{"document_id": DOC_ID}]}]},
        body | {"llm_host": ""},
        {key: value for key, value in body.items() if key != "llm_host"},
        {key: value for key, value in body.items() if key != "llm_model"},
        {key: value for key, value in body.items() if key != "history"},
        body | {"source_ids": []},
        body | {"source_ids": None},
        body | {"source_ids": "hr-docs"},
        body | {"source_ids": [1]},
        body | {"source_ids": [None]},
        body | {"source_ids": [""]},
        body | {"source_ids": [".hidden"]},
        body | {"source_ids": ["hr docs"]},
        body | {"source_ids": ["人事"]},
        body | {"source_ids": ["hr-docs\n"]},
        body | {"source_ids": ["a" * 257]},
        body | {"source_ids": ["wiki", "-x"]},
        body | {"source_ids": [f"s{number}" for number in range(51)]},
        body | {"source_ids": ["wiki"] * 51},
    ]


@pytest.mark.parametrize("body", invalid_bodies())
def test_an_invalid_body_is_rejected(client: TestClient, stubs: Stubs, body: Any) -> None:
    assert_refused(post(client, body), 400, "invalid_request")
    assert stubs.is_untouched


@pytest.mark.parametrize(
    "source_ids",
    [
        ["hr-docs"],
        ["A1._-", "a" * 256],
        [f"s{number}" for number in range(50)],
        ["wiki", "wiki"],
    ],
)
def test_valid_source_ids_are_accepted(client: TestClient, source_ids: list[str]) -> None:
    assert post(client, answer_body(source_ids=source_ids)).status_code == 200


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        (b"{broken", "application/json"),
        (b"\xff\xfe", "application/json"),
        (b"[" * 100_000, "application/json"),
        (
            b'{"question":"\\ud800","history":[],"llm_host":"llm.invalid",'
            b'"llm_model":"test-model"}',
            "application/json",
        ),
        (b"{}", "text/plain"),
    ],
)
def test_a_body_that_is_not_json_is_rejected(
    client: TestClient, content: bytes, content_type: str
) -> None:
    response = client.post(
        ANSWERS, content=content, headers=ORIGIN | {"Content-Type": content_type}
    )

    assert_refused(response, 400, "invalid_request")


def test_a_content_type_with_parameters_is_accepted(client: TestClient) -> None:
    assert post(client, **{"Content-Type": "Application/JSON; charset=utf-8"}).status_code == 200


@pytest.mark.parametrize(
    "changed",
    [{"llm_host": "api.openai.com"}, {"llm_model": "other-model"}, {"llm_host": LLM_HOST.upper()}],
)
def test_a_changed_destination_is_rejected_before_anything_is_sent(
    client: TestClient, stubs: Stubs, changed: dict[str, str]
) -> None:
    response = post(client, answer_body(**changed))

    assert_refused(response, 409, "llm_destination_changed")
    assert LLM_MODEL not in response.text
    assert LLM_HOST not in response.text
    assert stubs.is_untouched


def test_the_status_shows_the_destination_without_the_path_and_the_key(client: TestClient) -> None:
    response = client.get(STATUS)

    assert response.json() == {"enabled": True, "llm_host": LLM_HOST, "llm_model": LLM_MODEL}
    assert response.headers["cache-control"] == "no-store"


def test_when_disabled_nothing_reaches_the_llm_or_mcp(stubs: Stubs) -> None:
    opened: list[object] = []

    def open_llm(connection: object):
        opened.append(connection)
        raise AssertionError("the LLM client must not be created")

    app = create_app(
        chat_config(None),
        open_llm=open_llm,
        open_auth=stubs.auth.opener,
        open_session=stubs.mcp.open_session,
    )
    with TestClient(app, base_url=BASE_URL, headers=SESSION_COOKIE) as client:
        assert client.get(STATUS).json() == {
            "enabled": False,
            "llm_host": None,
            "llm_model": None,
        }
        # 本文が不正でも、送り先が違っていても、`chat_disabled` を返す。
        for body in (answer_body(), answer_body(llm_host="other"), {"broken": True}):
            assert_refused(post(client, body), 503, "chat_disabled")

    assert opened == []
    assert stubs.is_untouched


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [
        ("GET", "/api/chat/v1/unknown", 404, "not_found"),
        ("GET", "/api/chat/v1/status/", 404, "not_found"),
        ("GET", "/docs", 404, "not_found"),
        ("GET", "/openapi.json", 404, "not_found"),
        ("GET", ANSWERS, 405, "method_not_allowed"),
        ("POST", STATUS, 405, "method_not_allowed"),
    ],
)
def test_unknown_paths_and_methods(
    client: TestClient, method: str, path: str, status: int, code: str
) -> None:
    assert_refused(client.request(method, path), status, code)


def test_healthz_connects_to_nothing_and_skips_the_checks(client: TestClient, stubs: Stubs) -> None:
    response = client.get("/healthz", headers={"Host": "chat:8004"})

    assert (response.status_code, response.text) == (200, "ok")
    assert stubs.is_untouched


def test_a_ping_is_sent_while_nothing_else_is(
    stubs: Stubs, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 間隔は FastAPI の定数(15 秒)なので、テストでは縮める。
    monkeypatch.setattr(fastapi.routing, "_PING_INTERVAL", 0.05)

    async def answer_slowly(_: httpx2.Request) -> httpx2.Response:
        await anyio.sleep(0.3)
        return sse_response(text("答え"))

    stubs.llm.transport = httpx2.MockTransport(answer_slowly)

    with chat_client(stubs) as client:
        response = post(client)

    assert ": ping\n\n" in response.text
    assert response.text.index(": ping") < response.text.index("event: delta")


def test_the_next_question_starts_without_the_previous_context(stubs: Stubs) -> None:
    stubs.llm = ScriptedLlm(
        search("最初の検索"),
        read(DOC_ID),
        text("最初の答え[出典1]"),
        read(OTHER_DOC_ID),
        text("次の答え[出典1]"),
    )

    with chat_client(stubs) as client:
        post(client, answer_body("最初の質問"))
        second = post(client, answer_body("次の質問"))

    [message] = stubs.llm.bodies[3]["input"]
    assert json.loads(message["content"]) == {"history": [], "question": "次の質問"}
    done = json.loads(second.text.rsplit("data: ", 1)[1])
    assert done["queries"] == []
    assert [(c["number"], c["document_id"]) for c in done["citations"]] == [(1, OTHER_DOC_ID)]


def test_the_access_log_hides_an_unknown_path(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    app = build_app(chat_config(None))

    with TestClient(app, base_url=BASE_URL) as client:
        client.get("/api/chat/v1/SECRET-IN-THE-PATH")

    [line] = [r.getMessage() for r in caplog.records if r.name == "loreley_chat.access"]
    assert line.startswith("GET - 404 ")


def test_an_unexpected_exception_is_a_json_500_and_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def explode(_: object) -> None:
        raise RuntimeError("unexpected-cause")

    monkeypatch.setattr(server, "describe_status", explode)
    app = create_app(chat_config(None), open_auth=FakeAuthApi().opener)

    with TestClient(AccessLogMiddleware(app), base_url=BASE_URL) as client:
        response = client.get(STATUS, headers=SESSION_COOKIE)

    assert_refused(response, 500, "internal_error")
    assert "unexpected-cause" not in response.text
    [record] = [r for r in caplog.records if r.getMessage() == "unhandled error"]
    assert "unexpected-cause" in str(record.exc_info[1])


# --- 認証 -------------------------------------------------------------------------


def test_the_session_is_checked_with_only_its_cookie(client: TestClient, stubs: Stubs) -> None:
    client.cookies.set("other", "value")

    assert post(client).status_code == 200

    [request] = stubs.auth.requests
    assert request.url == "http://api.invalid:8080/api/auth/v1/me"
    assert request.headers["cookie"] == f"loreley_session={SESSION_TOKEN}"
    assert "authorization" not in request.headers


def test_each_question_opens_mcp_with_the_token_of_its_asker(
    client: TestClient, stubs: Stubs
) -> None:
    other_token = "T" * 43

    post(client)
    client.cookies.set("loreley_session", other_token)
    post(client)

    assert stubs.mcp.access_tokens == [SESSION_TOKEN, other_token]


@pytest.mark.parametrize(
    "cookie",
    ["loreley_session=", "loreley_session=short", f"loreley_session={SESSION_TOKEN}A"],
)
def test_a_malformed_cookie_is_not_treated_as_a_guest(
    client: TestClient, stubs: Stubs, cookie: str
) -> None:
    stubs.auth.respond_guest_credential = lambda _: guest_credential_response()
    client.cookies.clear()
    headers = {"Cookie": cookie}

    assert_refused(post(client, **headers), 401, "unauthenticated")
    assert_refused(client.get(STATUS, headers=headers), 401, "unauthenticated")
    assert stubs.auth.requests == []
    assert stubs.is_untouched


def raise_connect_error(_: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("auth-cause")


AUTH_FAILURES = [
    (lambda _: httpx2.Response(401), 401, "unauthenticated", False),
    (lambda _: me_response(password_change_required=True), 403, "password_change_required", False),
    (lambda _: httpx2.Response(503), 503, "unavailable", True),
    (lambda _: httpx2.Response(403), 503, "unavailable", True),
    (lambda _: httpx2.Response(500), 503, "unavailable", True),
    (lambda _: httpx2.Response(307, headers={"location": "/x"}), 503, "unavailable", True),
    (lambda _: httpx2.Response(200, content=b"<html></html>"), 503, "unavailable", True),
    (lambda _: httpx2.Response(200, json={"username": "tanaka"}), 503, "unavailable", True),
    (lambda _: me_response(password_change_required="false"), 503, "unavailable", True),
    (raise_connect_error, 503, "unavailable", True),
]


@pytest.mark.parametrize(("respond", "status", "code", "retryable"), AUTH_FAILURES)
def test_a_failed_check_refuses_before_the_llm_and_mcp(
    client: TestClient,
    stubs: Stubs,
    respond: Any,
    status: int,
    code: str,
    retryable: bool,
) -> None:
    stubs.auth.respond = respond

    for response in (post(client), client.get(STATUS)):
        assert_refused(response, status, code, retryable=retryable)
        assert "www-authenticate" not in response.headers
        assert "auth-cause" not in response.text

    assert len(stubs.auth.requests) == 2
    assert stubs.is_untouched


def test_the_session_is_checked_before_the_chat_is_said_to_be_disabled(stubs: Stubs) -> None:
    stubs.auth.respond = lambda _: httpx2.Response(401)

    with chat_client(stubs, enabled=False) as client:
        assert_refused(post(client, {"broken": True}), 401, "unauthenticated")


def test_a_failed_check_logs_its_cause_without_the_token(
    client: TestClient, stubs: Stubs, caplog: pytest.LogCaptureFixture
) -> None:
    stubs.auth.respond = raise_connect_error

    post(client)

    [record] = [r for r in caplog.records if r.name == "loreley_chat.auth"]
    assert record.levelno == logging.ERROR
    assert "auth-cause" in str(record.exc_info[1])
    assert SESSION_TOKEN not in caplog.text


# --- guest ------------------------------------------------------------------------


@pytest.fixture
def guest_client(stubs: Stubs) -> Iterator[TestClient]:
    """未ログインのブラウザ。guest は有効。"""
    stubs.auth.respond_guest_credential = lambda _: guest_credential_response()
    stubs.auth.respond = lambda _: me_response(username="guest", is_guest=True)
    with chat_client(stubs) as test_client:
        test_client.cookies.clear()
        yield test_client


@pytest.mark.parametrize(
    "headers",
    [
        {},
        # 前段のプロキシの認証は、資格情報に数えない。
        {"Authorization": "Basic dXNlcjpwYXNz"},
        {"Cookie": "other=value"},
        # もう一方の構成の名前の Cookie は読まない。
        {"Cookie": f"__Host-loreley_session={SESSION_TOKEN}"},
    ],
)
def test_a_question_without_credentials_uses_the_guest_credential(
    guest_client: TestClient, stubs: Stubs, headers: dict[str, str]
) -> None:
    assert post(guest_client, **headers).status_code == 200

    [request] = stubs.auth.requests
    assert (request.method, str(request.url)) == (
        "POST",
        f"http://api.invalid:8080{GUEST_CREDENTIAL_PATH}",
    )
    assert "cookie" not in request.headers
    assert "authorization" not in request.headers
    assert request.content == b""
    assert stubs.mcp.access_tokens == [GUEST_TOKEN]


def test_the_public_configuration_serves_a_guest(stubs: Stubs) -> None:
    stubs.auth.respond_guest_credential = lambda _: guest_credential_response()

    with chat_client(stubs, public_origin=PUBLIC_ORIGIN) as client:
        client.cookies.clear()
        assert post(client, Origin=PUBLIC_ORIGIN).status_code == 200

    assert stubs.mcp.access_tokens == [GUEST_TOKEN]


def test_each_guest_question_asks_for_the_credential_again(
    guest_client: TestClient, stubs: Stubs
) -> None:
    post(guest_client)
    post(guest_client)
    stubs.auth.respond_guest_credential = lambda _: httpx2.Response(401)

    # `mcp` の回数制限はトークンごとなので、受け取った値をそのまま使う。
    assert stubs.mcp.access_tokens == [GUEST_TOKEN, GUEST_TOKEN]
    assert_refused(post(guest_client), 401, "unauthenticated")
    assert len(stubs.auth.requests) == 3
    assert stubs.mcp.num_sessions == 2


@pytest.mark.parametrize("enabled", [True, False])
def test_a_disabled_guest_is_refused_before_the_llm_and_mcp(stubs: Stubs, enabled: bool) -> None:
    with chat_client(stubs, enabled=enabled) as client:
        client.cookies.clear()
        response = post(client)

    assert_refused(response, 401, "unauthenticated")
    assert stubs.is_untouched


GUEST_CREDENTIAL_FAILURES = [
    lambda _: httpx2.Response(503),
    lambda _: httpx2.Response(403),
    lambda _: httpx2.Response(404),
    lambda _: httpx2.Response(500),
    lambda _: httpx2.Response(307, headers={"location": "/x"}),
    lambda _: httpx2.Response(201, json={"token": GUEST_TOKEN}),
    lambda _: httpx2.Response(200, content=b"<html></html>"),
    lambda _: httpx2.Response(200, content=f'{{"token":"{GUEST_TOKEN}'.encode()),
    lambda _: httpx2.Response(200, json={}),
    lambda _: guest_credential_response(token=None),
    lambda _: guest_credential_response(token=[GUEST_TOKEN]),
    lambda _: guest_credential_response(token=GUEST_TOKEN[:-1]),
    lambda _: guest_credential_response(token=f"{GUEST_TOKEN}\n"),
    raise_connect_error,
]


@pytest.mark.parametrize("respond", GUEST_CREDENTIAL_FAILURES)
def test_a_failed_guest_credential_refuses_without_logging_its_value(
    guest_client: TestClient,
    stubs: Stubs,
    respond: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    stubs.auth.respond_guest_credential = respond

    response = post(guest_client)

    assert_refused(response, 503, "unavailable", retryable=True)
    assert stubs.is_untouched
    [record] = [r for r in caplog.records if r.name == "loreley_chat.auth"]
    assert record.levelno == logging.ERROR
    # 一部でも出さない。
    assert GUEST_TOKEN[:8] not in caplog.text
    assert GUEST_TOKEN[:8] not in response.text


@pytest.mark.parametrize(
    "authorization",
    [f"Bearer {SESSION_TOKEN}", f"bearer {GUEST_TOKEN}", "Bearer short", "Bearer"],
)
def test_a_bearer_without_a_cookie_is_not_treated_as_a_guest(
    guest_client: TestClient, stubs: Stubs, authorization: str
) -> None:
    headers = {"Authorization": authorization}

    assert_refused(post(guest_client, **headers), 401, "unauthenticated")
    assert_refused(guest_client.get(STATUS, headers=headers), 401, "unauthenticated")
    assert stubs.auth.requests == []
    assert stubs.is_untouched


def test_a_session_is_used_even_with_a_bearer(client: TestClient, stubs: Stubs) -> None:
    assert post(client, Authorization=f"Bearer {GUEST_TOKEN}").status_code == 200

    [request] = stubs.auth.requests
    assert request.url.path == ME_PATH
    assert stubs.mcp.access_tokens == [SESSION_TOKEN]


def test_the_status_of_a_guest_is_checked_with_me_without_a_cookie(
    guest_client: TestClient, stubs: Stubs
) -> None:
    response = guest_client.get(STATUS, headers={"Authorization": "Basic dXNlcjpwYXNz"})

    assert response.json() == {"enabled": True, "llm_host": LLM_HOST, "llm_model": LLM_MODEL}
    [request] = stubs.auth.requests
    assert (request.method, request.url.path) == ("GET", ME_PATH)
    assert "cookie" not in request.headers
    assert "authorization" not in request.headers


def test_the_status_is_not_shown_when_the_guest_is_disabled(
    guest_client: TestClient, stubs: Stubs
) -> None:
    stubs.auth.respond = lambda _: httpx2.Response(401)

    assert_refused(guest_client.get(STATUS), 401, "unauthenticated")


@pytest.mark.parametrize(
    ("headers", "status", "code"),
    [
        ({"Origin": "http://evil.example.test"}, 403, "origin_not_allowed"),
        ({"Host": "evil.example.test"}, 421, "host_not_allowed"),
    ],
)
def test_a_guest_is_checked_for_the_origin_and_the_host_first(
    guest_client: TestClient, stubs: Stubs, headers: dict[str, str], status: int, code: str
) -> None:
    assert_refused(post(guest_client, **headers), status, code)
    assert stubs.auth.requests == []
    assert stubs.is_untouched


# --- 公開構成 ----------------------------------------------------------------------


PUBLIC_ORIGIN = "https://loreley.example.test"


@pytest.fixture
def public_client(stubs: Stubs) -> Iterator[TestClient]:
    with chat_client(stubs, public_origin=PUBLIC_ORIGIN) as test_client:
        yield test_client


@pytest.mark.parametrize("host", ["loreley.example.test", "127.0.0.1:8090", "other.test"])
def test_the_public_configuration_does_not_check_the_host(
    public_client: TestClient, stubs: Stubs, host: str
) -> None:
    assert post(public_client, Host=host, Origin=PUBLIC_ORIGIN).status_code == 200
    assert public_client.get(STATUS, headers={"Host": host}).status_code == 200
    [request, _] = stubs.auth.requests
    assert request.headers["cookie"] == f"__Host-loreley_session={SESSION_TOKEN}"


@pytest.mark.parametrize(
    "origin",
    [
        "http://loreley.example.test",
        "https://loreley.example.test/",
        "https://loreley.example.test:8443",
        BASE_URL,
        "null",
    ],
)
def test_the_public_configuration_accepts_only_its_origin(
    public_client: TestClient, stubs: Stubs, origin: str
) -> None:
    assert_refused(post(public_client, Origin=origin), 403, "origin_not_allowed")
    assert stubs.auth.requests == []
    assert stubs.is_untouched


def test_the_local_cookie_is_not_read_in_the_public_configuration(
    public_client: TestClient, stubs: Stubs
) -> None:
    public_client.cookies.clear()

    response = post(public_client, Origin=PUBLIC_ORIGIN, Cookie=f"loreley_session={SESSION_TOKEN}")

    # 資格情報なしの扱いになり、guest が無効なので断る。
    assert_refused(response, 401, "unauthenticated")
    [request] = stubs.auth.requests
    assert request.url.path == GUEST_CREDENTIAL_PATH
    assert "cookie" not in request.headers
    assert stubs.is_untouched
