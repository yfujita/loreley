"""DocumentsReader(Search API の SR-1 検索・SR-2 取得。SC 3.4・3.5・10.6・13.5)。"""

import io
import json
import logging
from collections.abc import Iterator

import pytest
from opensearchpy.exceptions import ConnectionTimeout, RequestError, TransportError

from loreley_api.common.logging_setup import configure_logging
from loreley_api.common.results import Failed, Ok
from loreley_api.infrastructure.opensearch import (
    OpenSearchConnectionConfig,
    OpenSearchDocumentsReader,
    ReadOnlyOpenSearch,
    ScoredHit,
    ScoredPage,
    StoredRecord,
    create_read_connection,
)
from tests.api_config import SENTINEL_PASSWORD
from tests.fakes.fake_opensearch_client import FakeOpenSearchClient
from tests.fakes.local_http_server import StubReply, local_http_server
from tests.infrastructure.opensearch.conftest import INDEX_NAMES
from tests.infrastructure.opensearch.sample_responses import (
    mget_doc,
    mget_response,
    scored_hit,
    search_response,
)
from tests.secret_assertions import assert_secret_absent

FAILED_TARGET = "search_index"
HIGHLIGHT_FIELD = "content.kuromoji"
FIELDS = ("source_id", "title", "content")
SEARCH_BODY = {
    "query": {"match_all": {}},
    "from": 0,
    "size": 20,
    "track_total_hits": True,
    "_source": {"excludes": ["content"]},
}
SENTINEL_QUERY = "SENTINEL-QUERY-TEXT"
SENTINEL_DOCUMENT_ID = "SENTINEL-DOCUMENT-ID"
SENTINEL_REASON = "SENTINEL-OPENSEARCH-REASON"
JSON_HEADERS = {"Content-Type": "application/json"}


@pytest.fixture
def reader(readonly: ReadOnlyOpenSearch) -> OpenSearchDocumentsReader:
    return OpenSearchDocumentsReader(readonly, search_index_alias=INDEX_NAMES.search)


# --- 検索(SR-1) ---


def test_search_runs_the_given_body_against_the_alias_and_returns_the_scored_hits(
    reader: OpenSearchDocumentsReader, fake_client: FakeOpenSearchClient
) -> None:
    fake_client.script(
        "search",
        search_response(
            [
                scored_hit(
                    "d1",
                    {"title": "t"},
                    score=3.25,
                    highlight={HIGHLIGHT_FIELD: ["a", "b"]},
                    sort=[3.25],
                ),
                scored_hit("d2", {"title": "u"}, score=None),
            ],
            total=12_345,
        ),
    )

    result = reader.search(SEARCH_BODY, highlight_field=HIGHLIGHT_FIELD)

    assert result == Ok(
        ScoredPage(
            total=12_345,  # 窓(10,000)を超えても正確
            hits=(
                ScoredHit("d1", {"title": "t"}, score=3.25, highlight=("a", "b")),
                ScoredHit("d2", {"title": "u"}, score=None, highlight=()),
            ),
        )
    )
    [request] = fake_client.requests
    assert request.operation == "search"
    assert request.index == INDEX_NAMES.search  # エイリアスを読む
    assert request.body == SEARCH_BODY  # 本文は組み立てずにそのまま渡す


def test_search_does_not_build_or_change_the_query(
    reader: OpenSearchDocumentsReader, fake_client: FakeOpenSearchClient
) -> None:
    body = {"anything": {"the": "caller sends"}}
    fake_client.script("search", search_response(total=0))

    assert reader.search(body, highlight_field=HIGHLIGHT_FIELD) == Ok(ScoredPage(total=0, hits=()))
    assert fake_client.requests[0].body == {"anything": {"the": "caller sends"}}
    assert body == {"anything": {"the": "caller sends"}}


@pytest.mark.parametrize(
    ("outcome", "expected_kind", "expected_error"),
    [
        (TransportError(429, "x", {}), "unavailable", "TransportError"),
        (TransportError(500, "x", {}), "unavailable", "TransportError"),
        (TransportError(503, "x", {}), "unavailable", "TransportError"),
        (ConnectionTimeout("TIMEOUT", "x", None), "timeout", "ConnectionTimeout"),
        (RequestError(400, "x", {}), "unavailable", "RequestError"),
        (
            search_response([scored_hit("a")], total=1, failed_shards=1),
            "unavailable",
            "PartialResponseError",
        ),
        (
            search_response([scored_hit("a")], total=1, timed_out=True),
            "timeout",
            "PartialResponseError",
        ),
        (search_response([scored_hit("a")]), "unavailable", "ResponseShapeError"),  # total なし
        (
            {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": "x"}},
            "unavailable",
            "ResponseShapeError",
        ),
        ("not an object", "unavailable", "ResponseShapeError"),
    ],
)
def test_a_failed_or_malformed_search_is_failed_on_the_search_index_not_raised(
    reader: OpenSearchDocumentsReader,
    fake_client: FakeOpenSearchClient,
    outcome: object,
    expected_kind: str,
    expected_error: str,
) -> None:
    fake_client.script("search", outcome)

    assert reader.search(SEARCH_BODY, highlight_field=HIGHLIGHT_FIELD) == Failed(
        expected_kind, FAILED_TARGET, expected_error
    )


def test_a_search_response_with_a_capped_total_is_failed(
    reader: OpenSearchDocumentsReader, fake_client: FakeOpenSearchClient
) -> None:
    """`relation: gte` は頭打ちの値で、`total` として返さない。"""
    response = search_response([scored_hit("a")], total=10_000)
    response["hits"]["total"]["relation"] = "gte"  # type: ignore[index]
    fake_client.script("search", response)

    assert reader.search(SEARCH_BODY, highlight_field=HIGHLIGHT_FIELD) == Failed(
        "unavailable", FAILED_TARGET, "ResponseShapeError"
    )


# --- 取得(SR-2) ---


def test_get_reads_one_document_from_the_alias_with_only_the_requested_fields(
    reader: OpenSearchDocumentsReader, fake_client: FakeOpenSearchClient
) -> None:
    source = {"source_id": "s", "title": "t", "content": "body"}
    fake_client.script("mget", mget_response(mget_doc("d1", source)))

    result = reader.get("d1", FIELDS)

    assert result == Ok(StoredRecord("d1", source))
    [request] = fake_client.requests
    assert request.operation == "mget"
    assert request.index == INDEX_NAMES.search
    assert request.body == {"ids": ["d1"]}
    assert request.query_params == {"_source_includes": list(FIELDS)}  # `excludes` は使わない


def test_get_returns_none_for_a_document_that_is_not_found(
    reader: OpenSearchDocumentsReader, fake_client: FakeOpenSearchClient
) -> None:
    """存在しない・削除済みは失敗ではない(404 `document_not_found` になる)。"""
    fake_client.script("mget", mget_response(mget_doc("d1", found=False)))

    assert reader.get("d1", FIELDS) == Ok(None)


def test_get_fails_on_a_document_error_and_does_not_treat_it_as_not_found(
    reader: OpenSearchDocumentsReader, fake_client: FakeOpenSearchClient
) -> None:
    error_doc = {"_index": "i", "_id": "d1", "error": {"type": "x", "reason": SENTINEL_REASON}}
    fake_client.script("mget", mget_response(error_doc))

    assert reader.get("d1", FIELDS) == Failed("unavailable", FAILED_TARGET, "DocumentError")


@pytest.mark.parametrize(
    "doc",
    [
        {"_id": "d1", "found": "true", "_source": {}},
        {"_id": "d1"},
        {"_id": "other", "found": True, "_source": {}},  # 要求していない ID
        {"_id": "d1", "found": True, "_source": "x"},
    ],
)
def test_get_fails_on_a_malformed_document(
    reader: OpenSearchDocumentsReader, fake_client: FakeOpenSearchClient, doc: object
) -> None:
    fake_client.script("mget", {"docs": [doc]})

    assert reader.get("d1", FIELDS) == Failed("unavailable", FAILED_TARGET, "DocumentError")


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        (TransportError(503, "x", {}), Failed("unavailable", FAILED_TARGET, "TransportError")),
        (RequestError(400, "x", {}), Failed("unavailable", FAILED_TARGET, "RequestError")),
        (
            ConnectionTimeout("TIMEOUT", "x", None),
            Failed("timeout", FAILED_TARGET, "ConnectionTimeout"),
        ),
        ({"docs": []}, Failed("unavailable", FAILED_TARGET, "ResponseShapeError")),
    ],
)
def test_a_failed_mget_is_failed_on_the_search_index_not_raised(
    reader: OpenSearchDocumentsReader,
    fake_client: FakeOpenSearchClient,
    outcome: object,
    expected: Failed,
) -> None:
    fake_client.script("mget", outcome)

    assert reader.get("d1", FIELDS) == expected


# --- 400 のログ(SC 10.6・11.2) ---


def test_a_rejected_search_is_logged_with_the_error_type_and_operation_only(
    reader: OpenSearchDocumentsReader,
    fake_client: FakeOpenSearchClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    info = {
        "error": {
            "type": "search_phase_execution_exception",
            "reason": SENTINEL_REASON,
            "root_cause": [{"reason": SENTINEL_QUERY}],
        }
    }
    fake_client.script("search", RequestError(400, SENTINEL_REASON, info))
    body = {"query": {"match": {"title": SENTINEL_QUERY}}}

    with caplog.at_level(logging.DEBUG):
        result = reader.search(body, highlight_field=HIGHLIGHT_FIELD)

    assert result == Failed("unavailable", FAILED_TARGET, "RequestError")
    [record] = caplog.records
    assert record.levelno == logging.ERROR
    assert record.getMessage() == (
        "opensearch rejected a request: operation=documents.search status=400 "
        "error_type=search_phase_execution_exception"
    )
    assert_secret_absent(SENTINEL_QUERY, records=caplog.records)
    assert_secret_absent(SENTINEL_REASON, records=caplog.records)


def test_a_rejected_get_is_logged_with_the_error_type_and_operation_only(
    reader: OpenSearchDocumentsReader,
    fake_client: FakeOpenSearchClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    info = {"error": {"type": "illegal_argument_exception", "reason": SENTINEL_REASON}}
    fake_client.script("mget", RequestError(400, SENTINEL_REASON, info))

    with caplog.at_level(logging.DEBUG):
        result = reader.get(SENTINEL_DOCUMENT_ID, FIELDS)

    assert result == Failed("unavailable", FAILED_TARGET, "RequestError")
    [record] = caplog.records
    assert record.levelno == logging.ERROR
    assert record.getMessage() == (
        "opensearch rejected a request: operation=documents.get status=400 "
        "error_type=illegal_argument_exception"
    )
    assert_secret_absent(SENTINEL_DOCUMENT_ID, records=caplog.records)
    assert_secret_absent(SENTINEL_REASON, records=caplog.records)


def test_a_failed_search_logs_no_query_and_no_document_id(
    reader: OpenSearchDocumentsReader,
    fake_client: FakeOpenSearchClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_client.script("search", TransportError(503, SENTINEL_REASON, {}))
    fake_client.script("mget", TransportError(503, SENTINEL_REASON, {}))
    fake_client.script("mget", mget_response({"_id": SENTINEL_DOCUMENT_ID, "error": {}}))

    with caplog.at_level(logging.DEBUG):
        reader.search(
            {"query": {"match": {"title": SENTINEL_QUERY}}}, highlight_field=HIGHLIGHT_FIELD
        )
        reader.get(SENTINEL_DOCUMENT_ID, FIELDS)
        reader.get(SENTINEL_DOCUMENT_ID, FIELDS)

    assert len(caplog.records) == 3
    for secret in (SENTINEL_QUERY, SENTINEL_DOCUMENT_ID, SENTINEL_REASON):
        assert_secret_absent(secret, records=caplog.records)


# --- 実際の HTTP(本物の opensearch-py。再試行の回数・ログの機密) ---


def read_connection_to(url: str, *, max_retries: int = 2) -> OpenSearchConnectionConfig:
    return OpenSearchConnectionConfig(
        url=url,
        username="user",
        password=SENTINEL_PASSWORD,
        verify_certs=False,
        ca_certs_path=None,
        request_timeout_seconds=5.0,
        max_retries=max_retries,
        probe_timeout_seconds=3.0,
    )


def too_many_requests() -> StubReply:
    body = {"error": {"type": "circuit_breaking_exception", "reason": SENTINEL_REASON}}
    return StubReply(429, json.dumps({**body, "status": 429}).encode(), headers=JSON_HEADERS)


def rejected_request() -> StubReply:
    error = {"type": "search_phase_execution_exception", "reason": SENTINEL_REASON}
    body = {"error": {**error, "root_cause": [{"reason": SENTINEL_REASON}]}, "status": 400}
    return StubReply(400, json.dumps(body).encode(), headers=JSON_HEADERS)


def json_reply(body: object) -> StubReply:
    return StubReply(200, json.dumps(body).encode(), headers=JSON_HEADERS)


def test_a_429_search_is_called_three_times_with_two_retries_and_then_fails() -> None:
    """SC 13.5・SG3-5: 最初の 1 回 + 再試行 2 回。再試行を尽くすと `Failed`(→ 503)。"""
    with local_http_server() as server:
        server.set_default_reply(too_many_requests())
        connection = create_read_connection(read_connection_to(server.url))
        reader = OpenSearchDocumentsReader(connection.client, search_index_alias="documents")
        try:
            result = reader.search(SEARCH_BODY, highlight_field=HIGHLIGHT_FIELD)
        finally:
            connection.close()

        assert result == Failed("unavailable", FAILED_TARGET, "TransportError")
        assert len(server.requests) == 3
        assert {request.path for request in server.requests} == {"/documents/_search"}


def test_a_429_get_is_called_three_times_with_two_retries_and_then_fails() -> None:
    with local_http_server() as server:
        server.set_default_reply(too_many_requests())
        connection = create_read_connection(read_connection_to(server.url))
        reader = OpenSearchDocumentsReader(connection.client, search_index_alias="documents")
        try:
            result = reader.get("d1", FIELDS)
        finally:
            connection.close()

        assert result == Failed("unavailable", FAILED_TARGET, "TransportError")
        assert len(server.requests) == 3
        assert {request.path.split("?")[0] for request in server.requests} == {"/documents/_mget"}


def test_a_search_that_succeeds_after_a_429_is_ok_with_two_calls() -> None:
    with local_http_server() as server:
        server.enqueue(too_many_requests())
        server.set_default_reply(json_reply(search_response([scored_hit("d1", {})], total=1)))
        connection = create_read_connection(read_connection_to(server.url))
        reader = OpenSearchDocumentsReader(connection.client, search_index_alias="documents")
        try:
            result = reader.search(SEARCH_BODY, highlight_field=HIGHLIGHT_FIELD)
        finally:
            connection.close()

        assert result == Ok(ScoredPage(1, (ScoredHit("d1", {}, score=1.5, highlight=()),)))
        assert len(server.requests) == 2


def test_a_400_search_is_not_retried() -> None:
    with local_http_server() as server:
        server.set_default_reply(rejected_request())
        connection = create_read_connection(read_connection_to(server.url))
        reader = OpenSearchDocumentsReader(connection.client, search_index_alias="documents")
        try:
            result = reader.search(SEARCH_BODY, highlight_field=HIGHLIGHT_FIELD)
        finally:
            connection.close()

        assert result == Failed("unavailable", FAILED_TARGET, "RequestError")
        assert len(server.requests) == 1


class RecordsCollector(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def debug_logs(restore_logging: None) -> Iterator[tuple[io.StringIO, RecordsCollector]]:
    """`LOG_LEVEL=DEBUG` の本番と同じログの設定(OpenSearch・urllib3 のロガーは ERROR 以上)。"""
    stream = io.StringIO()
    configure_logging(level="DEBUG", stream=stream)
    collector = RecordsCollector()
    logging.getLogger().addHandler(collector)
    yield stream, collector


@pytest.mark.parametrize(
    ("reply", "expected_log"),
    [
        (rejected_request(), "error_type=search_phase_execution_exception"),
        (too_many_requests(), "operation=documents.search"),
    ],
    ids=["400", "429"],
)
def test_real_failures_at_debug_log_no_query_document_id_reason_or_password(
    debug_logs: tuple[io.StringIO, RecordsCollector], reply: StubReply, expected_log: str
) -> None:
    stream, collector = debug_logs
    body = {"query": {"match": {"title": SENTINEL_QUERY}}}

    with local_http_server() as server:
        server.set_default_reply(reply)
        connection = create_read_connection(read_connection_to(server.url))
        reader = OpenSearchDocumentsReader(connection.client, search_index_alias="documents")
        try:
            search_result = reader.search(body, highlight_field=HIGHLIGHT_FIELD)
            get_result = reader.get(SENTINEL_DOCUMENT_ID, FIELDS)
        finally:
            connection.close()

    assert isinstance(search_result, Failed)  # 実際に失敗した
    assert isinstance(get_result, Failed)
    captured_text = stream.getvalue()
    assert expected_log in captured_text  # 失敗のログは出ている(捕捉できている)
    for secret in (SENTINEL_QUERY, SENTINEL_DOCUMENT_ID, SENTINEL_REASON, SENTINEL_PASSWORD):
        assert_secret_absent(secret, records=collector.records, captured_text=captured_text)


def test_a_real_connection_failure_at_debug_logs_no_query_document_id_or_password(
    debug_logs: tuple[io.StringIO, RecordsCollector],
) -> None:
    stream, collector = debug_logs
    config = read_connection_to("http://opensearch.invalid:9200", max_retries=0)
    connection = create_read_connection(config)
    reader = OpenSearchDocumentsReader(connection.client, search_index_alias="documents")

    try:
        search_result = reader.search(
            {"query": {"match": {"title": SENTINEL_QUERY}}}, highlight_field=HIGHLIGHT_FIELD
        )
        get_result = reader.get(SENTINEL_DOCUMENT_ID, FIELDS)
    finally:
        connection.close()

    assert isinstance(search_result, Failed)
    assert isinstance(get_result, Failed)
    captured_text = stream.getvalue()
    assert "opensearch read failed" in captured_text
    for secret in (SENTINEL_QUERY, SENTINEL_DOCUMENT_ID, SENTINEL_PASSWORD):
        assert_secret_absent(secret, records=collector.records, captured_text=captured_text)
