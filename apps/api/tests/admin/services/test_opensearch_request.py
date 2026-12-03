"""OpenSearch へのリクエストの中継(EP-15。C 3.8。B 7.2)。"""

import pytest

from loreley_api.admin.base.errors import AdminApiError
from loreley_api.admin.schemas.opensearch import OpenSearchRequestBody
from loreley_api.admin.services.opensearch_request import OpenSearchRequestService
from loreley_api.infrastructure.opensearch import (
    RelayedResponse,
    RelayGuardViolationError,
    RelayUnavailableError,
)
from tests.admin.factories import make_admin_dependencies
from tests.fakes.clock import FixedClock
from tests.fakes.fake_request_relay import FakeRequestRelay, RecordedRelayRequest
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner

pytestmark = pytest.mark.anyio


@pytest.fixture
def relay() -> FakeRequestRelay:
    return FakeRequestRelay()


@pytest.fixture
def service(relay: FakeRequestRelay, inline_runner: InlineRunner) -> OpenSearchRequestService:
    return make_admin_dependencies(
        InMemoryReaders(), FixedClock(), inline_runner, request_relay=relay
    ).opensearch_request


def request_of(method: str, path: str, body: str | None = None) -> OpenSearchRequestBody:
    return OpenSearchRequestBody(method=method, path=path, body=body)


def violations_of(error: AdminApiError) -> list[tuple[str, str]]:
    assert (error.status_code, error.code) == (400, "invalid_request")
    assert error.details is not None
    return [(entry["field"], entry["reason"]) for entry in error.details["errors"]]


async def test_a_get_is_relayed_with_the_path_and_the_body_in_the_opensearch_request_slot(
    service: OpenSearchRequestService, relay: FakeRequestRelay, inline_runner: InlineRunner
) -> None:
    relay.behavior.inject(
        "get", RelayedResponse(200, "application/json; charset=UTF-8", '{"hits": []}', False)
    )

    response = await service.send(request_of("GET", "/index-a/_search", '{"query": {}}'))

    assert response.model_dump() == {
        "status": 200,
        "content_type": "application/json; charset=UTF-8",
        "body": '{"hits": []}',
        "truncated": False,
    }
    assert relay.requests == [RecordedRelayRequest("GET", "/index-a/_search", '{"query": {}}')]
    assert inline_runner.categories == ["opensearch_request"]


async def test_a_head_is_relayed_without_a_body(
    service: OpenSearchRequestService, relay: FakeRequestRelay
) -> None:
    await service.send(request_of("HEAD", "/index-a"))

    assert relay.requests == [RecordedRelayRequest("HEAD", "/index-a", None)]


async def test_a_head_is_also_relayed_in_the_opensearch_request_slot(
    service: OpenSearchRequestService, inline_runner: InlineRunner
) -> None:
    await service.send(request_of("HEAD", "/index-a"))

    assert inline_runner.categories == ["opensearch_request"]


@pytest.mark.parametrize("body", [None, ""])
async def test_no_body_and_an_empty_body_are_both_sent_as_no_body(
    service: OpenSearchRequestService, relay: FakeRequestRelay, body: str | None
) -> None:
    await service.send(request_of("GET", "/", body))

    assert relay.requests == [RecordedRelayRequest("GET", "/", None)]


async def test_an_empty_body_is_allowed_for_head(
    service: OpenSearchRequestService, relay: FakeRequestRelay
) -> None:
    await service.send(request_of("HEAD", "/index-a", ""))

    assert [request.method for request in relay.requests] == ["HEAD"]


@pytest.mark.parametrize("status", [301, 400, 404, 429, 500, 503])
async def test_a_status_of_opensearch_is_returned_in_the_status_and_not_as_an_error(
    service: OpenSearchRequestService, relay: FakeRequestRelay, status: int
) -> None:
    relay.behavior.inject("get", RelayedResponse(status, None, "not found", False))

    response = await service.send(request_of("GET", "/no-such-index/_search"))

    assert (response.status, response.content_type, response.body) == (status, None, "not found")


async def test_a_truncated_response_is_returned_with_the_flag(
    service: OpenSearchRequestService, relay: FakeRequestRelay
) -> None:
    relay.behavior.inject("get", RelayedResponse(200, "text/plain", "head of body", True))

    response = await service.send(request_of("GET", "/_cat/shards"))

    assert (response.body, response.truncated) == ("head of body", True)


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "get", "Head", "", " GET"])
async def test_a_method_other_than_get_or_head_is_unsupported_and_not_relayed(
    service: OpenSearchRequestService, relay: FakeRequestRelay, method: str
) -> None:
    with pytest.raises(AdminApiError) as raised:
        await service.send(request_of(method, "/index-a"))

    assert violations_of(raised.value) == [("method", "unsupported")]
    assert relay.requests == []


@pytest.mark.parametrize(
    "path",
    ["", "index-a", "@evil.example/", "//evil.example", "//", "/a\nb", "/a\x00b", "/a\x7fb"],
)
async def test_a_path_that_is_not_relayable_is_a_format_violation_and_not_relayed(
    service: OpenSearchRequestService, relay: FakeRequestRelay, path: str
) -> None:
    with pytest.raises(AdminApiError) as raised:
        await service.send(request_of("GET", path))

    assert violations_of(raised.value) == [("path", "format")]
    assert relay.requests == []


async def test_a_head_with_a_non_empty_body_is_exclusive_and_not_relayed(
    service: OpenSearchRequestService, relay: FakeRequestRelay
) -> None:
    with pytest.raises(AdminApiError) as raised:
        await service.send(request_of("HEAD", "/index-a", "{}"))

    assert violations_of(raised.value) == [("body", "exclusive")]
    assert relay.requests == []


async def test_a_body_with_an_unsupported_method_is_not_reported_as_exclusive(
    service: OpenSearchRequestService,
) -> None:
    with pytest.raises(AdminApiError) as raised:
        await service.send(request_of("POST", "/index-a", "{}"))

    assert violations_of(raised.value) == [("method", "unsupported")]


async def test_all_the_violations_are_returned_together_in_the_order_of_the_fields(
    service: OpenSearchRequestService, relay: FakeRequestRelay
) -> None:
    with pytest.raises(AdminApiError) as raised_head:
        await service.send(request_of("HEAD", "//x", "{}"))
    with pytest.raises(AdminApiError) as raised_post:
        await service.send(request_of("POST", "x", "{}"))

    assert violations_of(raised_head.value) == [("path", "format"), ("body", "exclusive")]
    assert violations_of(raised_post.value) == [("method", "unsupported"), ("path", "format")]
    assert relay.requests == []


@pytest.mark.parametrize("operation", ["get", "head"])
async def test_a_communication_failure_is_a_retryable_503_without_the_path_in_it(
    service: OpenSearchRequestService, relay: FakeRequestRelay, operation: str
) -> None:
    relay.behavior.inject(operation, RelayUnavailableError())
    method = operation.upper()

    with pytest.raises(AdminApiError) as raised:
        await service.send(request_of(method, "/SENTINEL-PATH"))

    error = raised.value
    assert (error.status_code, error.code, error.retryable) == (503, "unavailable", True)
    assert error.details is None
    assert "SENTINEL" not in error.message
    assert len(relay.requests) == 1  # 再試行しない


@pytest.mark.parametrize("operation", ["get", "head"])
async def test_a_guard_violation_of_the_relay_is_not_written_as_a_503(
    service: OpenSearchRequestService, relay: FakeRequestRelay, operation: str
) -> None:
    """呼び出しの不具合は、一時的な障害(503)に見せず、想定外の例外として 500 にする(AAA-U-14)。"""
    relay.behavior.inject(operation, RelayGuardViolationError("path"))

    with pytest.raises(RelayGuardViolationError):
        await service.send(request_of(operation.upper(), "/index-a"))
