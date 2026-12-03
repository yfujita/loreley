"""EP-15 `POST /opensearch/request`(アプリ全体。検証・中継・失敗の写し方。B 7.2)。"""

import json
import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.common.http.body import MAX_REQUEST_BODY_BYTES
from loreley_api.infrastructure.opensearch import (
    RelayedResponse,
    RelayGuardViolationError,
    RelayUnavailableError,
)
from tests.admin.factories import ADMIN_PREFIX, SENTINEL, errors_of
from tests.fakes.fake_request_relay import FakeRequestRelay, RecordedRelayRequest
from tests.secret_assertions import assert_secret_absent

REQUEST = f"{ADMIN_PREFIX}/opensearch/request"
JSON_HEADERS = {"Content-Type": "application/json"}


def violations_of(response: Any) -> list[tuple[str, str]]:
    return [(error["field"], error["reason"]) for error in errors_of(response)]


# --- 正例 ---


@pytest.mark.parametrize(
    "path", ["/", "/_cat/indices?v", "/_search?q=a:b", "/_msearch", "/loreley-sources/_doc/a%2Fb"]
)
def test_a_get_is_relayed_and_the_response_has_the_documented_shape(
    client: TestClient, request_relay: FakeRequestRelay, path: str
) -> None:
    request_relay.behavior.inject(
        "get", RelayedResponse(200, "application/json; charset=UTF-8", '{"ok": true}', False)
    )

    response = client.post(REQUEST, json={"method": "GET", "path": path, "body": None})

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "status": 200,
        "content_type": "application/json; charset=UTF-8",
        "body": '{"ok": true}',
        "truncated": False,
    }
    assert list(response.json()) == ["status", "content_type", "body", "truncated"]
    assert request_relay.requests == [RecordedRelayRequest("GET", path, None)]


def test_a_get_with_a_body_relays_the_body_as_it_is(
    client: TestClient, request_relay: FakeRequestRelay
) -> None:
    body = '{"query": {"match_all": {}}}\n'

    response = client.post(
        REQUEST, json={"method": "GET", "path": "/loreley-documents/_search", "body": body}
    )

    assert response.status_code == 200
    assert request_relay.requests == [
        RecordedRelayRequest("GET", "/loreley-documents/_search", body)
    ]


@pytest.mark.parametrize(
    "request_body",
    [
        {"method": "GET", "path": "/"},
        {"method": "GET", "path": "/", "body": None},
        {"method": "GET", "path": "/", "body": ""},
    ],
    ids=["omitted", "null", "empty-string"],
)
def test_no_body_null_and_an_empty_string_all_mean_no_body(
    client: TestClient, request_relay: FakeRequestRelay, request_body: dict[str, Any]
) -> None:
    assert client.post(REQUEST, json=request_body).status_code == 200

    assert request_relay.requests == [RecordedRelayRequest("GET", "/", None)]


@pytest.mark.parametrize("body", [None, ""], ids=["null", "empty-string"])
def test_a_head_is_relayed_without_a_body(
    client: TestClient, request_relay: FakeRequestRelay, body: str | None
) -> None:
    request_relay.behavior.inject("head", RelayedResponse(404, None, "", False))

    response = client.post(REQUEST, json={"method": "HEAD", "path": "/no-such-index", "body": body})

    assert response.status_code == 200
    assert response.json() == {"status": 404, "content_type": None, "body": "", "truncated": False}
    assert request_relay.requests == [RecordedRelayRequest("HEAD", "/no-such-index", None)]


@pytest.mark.parametrize("status", [404, 400, 500, 503])
def test_a_4xx_or_5xx_of_opensearch_is_a_200_with_the_status(
    client: TestClient, request_relay: FakeRequestRelay, status: int
) -> None:
    request_relay.behavior.inject(
        "get", RelayedResponse(status, "application/json", '{"status": 1}', False)
    )

    response = client.post(REQUEST, json={"method": "GET", "path": "/no-such-index/_search"})

    assert response.status_code == 200
    assert response.json()["status"] == status


def test_a_truncated_response_is_returned_with_the_flag(
    client: TestClient, request_relay: FakeRequestRelay
) -> None:
    request_relay.behavior.inject("get", RelayedResponse(200, "text/plain", "first part", True))

    response = client.post(REQUEST, json={"method": "GET", "path": "/_cat/shards"})

    assert response.json()["truncated"] is True


# --- 検証(B 7.2 の表の全行) ---


@pytest.mark.parametrize(
    ("request_body", "expected"),
    [
        # method
        ({"path": "/"}, [("method", "required")]),
        ({"method": "POST", "path": "/"}, [("method", "unsupported")]),
        ({"method": "DELETE", "path": "/"}, [("method", "unsupported")]),
        ({"method": "PUT", "path": "/"}, [("method", "unsupported")]),
        ({"method": "get", "path": "/"}, [("method", "unsupported")]),
        ({"method": "head", "path": "/"}, [("method", "unsupported")]),
        ({"method": "", "path": "/"}, [("method", "unsupported")]),
        ({"method": 1, "path": "/"}, [("method", "type")]),
        ({"method": None, "path": "/"}, [("method", "type")]),
        ({"method": ["GET"], "path": "/"}, [("method", "type")]),
        # path
        ({"method": "GET"}, [("path", "required")]),
        ({"method": "GET", "path": 1}, [("path", "type")]),
        ({"method": "GET", "path": None}, [("path", "type")]),
        ({"method": "GET", "path": ""}, [("path", "format")]),
        ({"method": "GET", "path": "_cat/indices"}, [("path", "format")]),
        ({"method": "GET", "path": "@evil.example/"}, [("path", "format")]),
        ({"method": "GET", "path": "http://evil.example/"}, [("path", "format")]),
        ({"method": "GET", "path": "//evil.example/x"}, [("path", "format")]),
        ({"method": "GET", "path": "/a\nb"}, [("path", "format")]),
        ({"method": "GET", "path": "/a\u0000b"}, [("path", "format")]),
        ({"method": "GET", "path": "/a\u007fb"}, [("path", "format")]),
        # body
        ({"method": "GET", "path": "/", "body": 1}, [("body", "type")]),
        ({"method": "GET", "path": "/", "body": {"query": {}}}, [("body", "type")]),
        ({"method": "GET", "path": "/", "body": ["x"]}, [("body", "type")]),
        ({"method": "HEAD", "path": "/", "body": "{}"}, [("body", "exclusive")]),
        ({"method": "HEAD", "path": "/", "body": " "}, [("body", "exclusive")]),
        # 未知の項目
        ({"method": "GET", "path": "/", "headers": {}}, [("headers", "unknown_field")]),
        ({"method": "GET", "path": "/", "url": "http://x/"}, [("url", "unknown_field")]),
        # 要求の本文がオブジェクトでない
        ([], [("body", "type")]),
        ("GET /", [("body", "type")]),
        # 違反はすべて返す(型の違反が先。値の違反は、型が正しいときにまとめて返す)
        ({}, [("method", "required"), ("path", "required")]),
        (
            {"method": 1, "path": 2, "body": 3},
            [("method", "type"), ("path", "type"), ("body", "type")],
        ),
        ({"method": "POST", "path": "x"}, [("method", "unsupported"), ("path", "format")]),
        (
            {"method": "HEAD", "path": "//x", "body": "{}"},
            [("path", "format"), ("body", "exclusive")],
        ),
    ],
)
def test_an_invalid_request_is_a_400_with_all_the_violations_and_nothing_is_relayed(
    client: TestClient,
    request_relay: FakeRequestRelay,
    request_body: Any,
    expected: list[tuple[str, str]],
) -> None:
    response = client.post(REQUEST, json=request_body)

    assert violations_of(response) == expected
    assert request_relay.requests == []


@pytest.mark.parametrize(
    ("content", "headers"),
    [
        (b"{broken", JSON_HEADERS),
        (b'{"method": "GET", "path": "/"}', {"Content-Type": "text/plain"}),
        (b'{"method": "GET", "path": "/"}', {}),
        (b'{"method": "GET", "path": "/", "body": NaN}', JSON_HEADERS),
    ],
    ids=["broken", "text-plain", "no-content-type", "nan"],
)
def test_an_unreadable_request_is_a_400_without_details(
    client: TestClient,
    request_relay: FakeRequestRelay,
    content: bytes,
    headers: dict[str, str],
) -> None:
    response = client.post(REQUEST, content=content, headers=headers)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"
    assert "details" not in response.json()["error"]
    assert request_relay.requests == []


def test_an_empty_request_is_a_400_with_the_required_fields(
    client: TestClient, request_relay: FakeRequestRelay
) -> None:
    response = client.post(REQUEST)

    assert violations_of(response) == [("method", "required"), ("path", "required")]
    assert request_relay.requests == []


def test_a_request_of_exactly_1_mib_is_accepted_and_one_byte_more_is_a_400_without_details(
    client: TestClient, request_relay: FakeRequestRelay
) -> None:
    def encoded_with_body_of(length: int) -> bytes:
        return json.dumps({"method": "GET", "path": "/_search", "body": "x" * length}).encode()

    overhead = len(encoded_with_body_of(0))
    at_limit = encoded_with_body_of(MAX_REQUEST_BODY_BYTES - overhead)
    over_limit = encoded_with_body_of(MAX_REQUEST_BODY_BYTES - overhead + 1)
    assert (len(at_limit), len(over_limit)) == (MAX_REQUEST_BODY_BYTES, MAX_REQUEST_BODY_BYTES + 1)

    accepted = client.post(REQUEST, content=at_limit, headers=JSON_HEADERS)
    rejected = client.post(REQUEST, content=over_limit, headers=JSON_HEADERS)

    assert accepted.status_code == 200
    assert rejected.status_code == 400
    assert "details" not in rejected.json()["error"]
    assert len(request_relay.requests) == 1  # 超えた要求は中継しない


def test_an_unknown_query_is_a_400_unknown_field(
    client: TestClient, request_relay: FakeRequestRelay
) -> None:
    response = client.post(f"{REQUEST}?path=/", json={"method": "GET", "path": "/"})

    assert violations_of(response) == [("path", "unknown_field")]
    assert request_relay.requests == []


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_only_post_is_allowed_on_the_endpoint(
    client: TestClient, request_relay: FakeRequestRelay, method: str
) -> None:
    response = getattr(client, method)(REQUEST)

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
    assert request_relay.requests == []


# --- 失敗 ---


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_a_communication_failure_is_a_retryable_503_with_a_fixed_message(
    client: TestClient, request_relay: FakeRequestRelay, method: str
) -> None:
    request_relay.behavior.inject(method.lower(), RelayUnavailableError())

    response = client.post(REQUEST, json={"method": method, "path": f"/{SENTINEL}"})

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "unavailable",
            "message": "the data store is unavailable",
            "retryable": True,
        }
    }
    assert len(request_relay.requests) == 1  # 再試行しない


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_a_guard_violation_is_a_500_internal_error_and_not_a_503(
    client: TestClient, request_relay: FakeRequestRelay, method: str
) -> None:
    request_relay.behavior.inject(method.lower(), RelayGuardViolationError("path"))

    response = client.post(REQUEST, json={"method": method, "path": "/index-a"})

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert response.json()["error"]["retryable"] is False


# --- 入力値・秘密を出さない(C 11章 12。A 5.5) ---


def test_the_path_and_the_body_are_in_neither_the_responses_nor_the_logs(
    client: TestClient, request_relay: FakeRequestRelay, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    request_relay.behavior.inject("get", RelayUnavailableError())
    request_relay.behavior.inject("head", RelayGuardViolationError("path"))
    path = f"/{SENTINEL}/_search?q={SENTINEL}"

    responses = [
        client.post(REQUEST, json={"method": "GET", "path": path, "body": SENTINEL}),  # 503
        client.post(REQUEST, json={"method": "GET", "path": path, "body": SENTINEL}),  # 成功
        client.post(REQUEST, json={"method": "HEAD", "path": path}),  # 500
        client.post(REQUEST, json={"method": "GET", "path": f"@{SENTINEL}", "body": SENTINEL}),
        client.post(REQUEST, json={"method": SENTINEL, "path": path, "body": SENTINEL}),
        client.post(REQUEST, content=SENTINEL.encode(), headers=JSON_HEADERS),
    ]

    assert [response.status_code for response in responses] == [503, 200, 500, 400, 400, 400]
    assert_secret_absent(
        SENTINEL,
        response_text="".join(response.text for response in responses),
        records=caplog.records,
    )
