"""テスト基盤の安全装置の確認(スタックに接続しない。docker も実行しない)。

SIT のシナリオではない。合成文書の書き込み先の確認(`verify_loreley_it_opensearch`。R3 の安全条件 1)の
拒否と許可、合成文書の書き込み・削除の安全条件(`SyntheticDocumentWriter`。安全条件 2〜6)、
429 由来の 503 の裏付けに使う api のログの数え方(`count_read_failures`。0004 S1)、5 MiB 級の合成本文の
作り方(`make_long_text`)が、想定どおりに動くことを、`docker`・HTTP を差し替えて確かめる(実際の
ネットワークには接続しない)。実機の確認は、スタックを起動した状態の SIT-85 以降(合成文書の書き込み)と
`test_85_*`・`test_86_*`(ログの集計)が担う。

`conftest.py` の自動のフィクスチャ(スタックへの接続確認・ジョブの待ち)は、スタックがなくても
このファイルだけを実行できるよう、このモジュールで何もしないものに差し替える。

扱うシナリオ: なし(基盤の単体テスト)
"""

import itertools
import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

import support
from support import (
    COMPOSE_PROJECT_NAME,
    LONG_TEXT_MARKERS,
    OTHER_UNAVAILABLE_LOG_MARKERS,
    SEARCH_INDEX,
    SYNTHETIC_SOURCE_ID_PREFIX,
    ReadFailureCounts,
    SyntheticDocument,
    SyntheticDocumentWriter,
    SyntheticWriteRefusedError,
    count_read_failures,
    make_long_text,
    verify_loreley_it_opensearch,
)

ALLOWED_URL = "http://127.0.0.1:9203"
CONTAINER_ID = "0123456789ab"
NODE_HOSTNAME = "0123456789ab"
BACKING_INDEX = "loreley-documents-000001"


@pytest.fixture(scope="session", autouse=True)
def stack_is_up() -> None:
    """`conftest.py` の同名のフィクスチャの差し替え(このファイルはスタックを使わない)。"""


@pytest.fixture(autouse=True)
def idle_before_and_after_each_test() -> None:
    """`conftest.py` の同名のフィクスチャの差し替え(このファイルはスタックを使わない)。"""


class FakeHttpResponse:
    def __init__(self, status_code: int, body: Any) -> None:
        self.status_code = status_code
        self._body = body
        self.text = json.dumps(body)

    def json(self) -> Any:
        return self._body


def container_description(
    *,
    project: str = COMPOSE_PROJECT_NAME,
    service: str = "opensearch",
    host_ip: str = "127.0.0.1",
    host_port: str = "9203",
    hostname: str = NODE_HOSTNAME,
) -> dict[str, Any]:
    return {
        "Config": {
            "Hostname": hostname,
            "Labels": {
                "com.docker.compose.project": project,
                "com.docker.compose.service": service,
            },
        },
        "NetworkSettings": {
            "Ports": {"9200/tcp": [{"HostIp": host_ip, "HostPort": host_port}]},
        },
    }


class FakeEnvironment:
    """`docker` と OpenSearch への HTTP を差し替えて、確認が何を呼んだかを記録する。"""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.docker_calls: list[list[str]] = []
        self.http_urls: list[str] = []
        self.running_container_ids = [CONTAINER_ID]
        self.container = container_description()
        self.node_name = NODE_HOSTNAME
        self.aliases: dict[str, Any] = {BACKING_INDEX: {"aliases": {"loreley-documents": {}}}}
        monkeypatch.setattr(support, "_docker_output", self._docker_output)
        monkeypatch.setattr(support.httpx, "get", self._http_get)

    def _docker_output(self, arguments: list[str]) -> str:
        self.docker_calls.append(arguments)
        if arguments[0] == "ps":
            return "\n".join(self.running_container_ids)
        assert arguments[0] == "inspect"
        return json.dumps(self.container)

    def _http_get(self, url: str, **_: Any) -> FakeHttpResponse:
        self.http_urls.append(url)
        if url.endswith("/"):
            return FakeHttpResponse(200, {"name": self.node_name})
        return FakeHttpResponse(200, self.aliases)


@pytest.fixture
def fake_environment(monkeypatch: pytest.MonkeyPatch) -> FakeEnvironment:
    return FakeEnvironment(monkeypatch)


# --- verify_loreley_it_opensearch: 許可 ---


def test_the_expected_stack_is_accepted(fake_environment: FakeEnvironment) -> None:
    assert verify_loreley_it_opensearch(ALLOWED_URL) == BACKING_INDEX
    assert [call[0] for call in fake_environment.docker_calls] == ["ps", "inspect"]


def test_docker_ps_is_narrowed_to_the_running_opensearch_of_the_it_project(
    fake_environment: FakeEnvironment,
) -> None:
    verify_loreley_it_opensearch(ALLOWED_URL)
    ps_arguments = fake_environment.docker_calls[0]
    filters = [value for flag, value in itertools.pairwise(ps_arguments) if flag == "--filter"]
    assert sorted(filters) == [
        "label=com.docker.compose.project=loreley-it",
        "label=com.docker.compose.service=opensearch",
        "status=running",
    ]


# --- verify_loreley_it_opensearch: URL の拒否(docker も HTTP も使わずに拒否する) ---


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:9203",
        "http://[::1]:9203",
        "http://10.0.0.5:9203",
        "http://opensearch.example.com:9203",
        "https://127.0.0.1:9203",
        "http://127.0.0.1",
        "ftp://127.0.0.1:9203",
        "127.0.0.1:9203",
    ],
)
def test_a_url_other_than_http_127_0_0_1_with_a_port_is_refused_before_docker(
    url: str, fake_environment: FakeEnvironment
) -> None:
    with pytest.raises(SyntheticWriteRefusedError):
        verify_loreley_it_opensearch(url)
    assert fake_environment.docker_calls == []
    assert fake_environment.http_urls == []


# --- verify_loreley_it_opensearch: docker の状態による拒否 ---


def test_a_missing_docker_command_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_file_not_found(*_: Any, **__: Any) -> None:
        raise FileNotFoundError("docker")

    monkeypatch.setattr(support.subprocess, "run", raise_file_not_found)
    with pytest.raises(SyntheticWriteRefusedError, match="docker を実行できない"):
        verify_loreley_it_opensearch(ALLOWED_URL)


def test_a_failing_docker_command_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(arguments: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(arguments, 1, stdout="", stderr="daemon is down")

    monkeypatch.setattr(support.subprocess, "run", fail)
    with pytest.raises(SyntheticWriteRefusedError, match="確認できません"):
        verify_loreley_it_opensearch(ALLOWED_URL)


@pytest.mark.parametrize("container_ids", [[], [CONTAINER_ID, "ba9876543210"]])
def test_zero_or_two_running_containers_are_refused(
    container_ids: list[str], fake_environment: FakeEnvironment
) -> None:
    fake_environment.running_container_ids = container_ids
    with pytest.raises(SyntheticWriteRefusedError, match="ちょうど 1 つではありません"):
        verify_loreley_it_opensearch(ALLOWED_URL)
    assert fake_environment.http_urls == []


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(lambda: container_description(project="other-project"), id="other-project"),
        pytest.param(lambda: container_description(service="web"), id="other-service"),
    ],
)
def test_a_container_with_other_compose_labels_is_refused(
    mutate: Callable[[], dict[str, Any]], fake_environment: FakeEnvironment
) -> None:
    fake_environment.container = mutate()
    with pytest.raises(SyntheticWriteRefusedError, match="ラベル"):
        verify_loreley_it_opensearch(ALLOWED_URL)
    assert fake_environment.http_urls == []


@pytest.mark.parametrize(
    ("url", "published"),
    [
        pytest.param("http://127.0.0.1:9201", {"host_port": "9203"}, id="other-port"),
        pytest.param("http://127.0.0.1:9200", {"host_port": "9203"}, id="container-port"),
        pytest.param(ALLOWED_URL, {"host_ip": "0.0.0.0"}, id="other-host-ip"),
        pytest.param(ALLOWED_URL, {"host_port": "9300"}, id="published-elsewhere"),
    ],
)
def test_a_url_that_the_container_does_not_publish_is_refused(
    url: str, published: dict[str, str], fake_environment: FakeEnvironment
) -> None:
    fake_environment.container = container_description(**published)
    with pytest.raises(SyntheticWriteRefusedError, match="publish されていません"):
        verify_loreley_it_opensearch(url)
    assert fake_environment.http_urls == []


def test_a_container_without_a_published_port_is_refused(
    fake_environment: FakeEnvironment,
) -> None:
    fake_environment.container["NetworkSettings"]["Ports"] = {"9200/tcp": None}
    with pytest.raises(SyntheticWriteRefusedError, match="publish されていません"):
        verify_loreley_it_opensearch(ALLOWED_URL)


def test_the_refusal_for_a_wrong_publish_shows_the_actual_publish_list(
    fake_environment: FakeEnvironment,
) -> None:
    """CI(Linux)で条件が通らないとき、メッセージの値で原因(`HostIp` など)が分かること。"""
    fake_environment.container = container_description(host_ip="0.0.0.0", host_port="9300")
    with pytest.raises(SyntheticWriteRefusedError) as refused:
        verify_loreley_it_opensearch(ALLOWED_URL)
    message = str(refused.value)
    assert "127.0.0.1:9203" in message
    assert "'HostIp': '0.0.0.0'" in message
    assert "'HostPort': '9300'" in message


def test_the_refusal_for_no_publish_shows_an_empty_publish_list(
    fake_environment: FakeEnvironment,
) -> None:
    fake_environment.container["NetworkSettings"]["Ports"] = {"9200/tcp": None}
    with pytest.raises(SyntheticWriteRefusedError, match=r"publish: \[\]"):
        verify_loreley_it_opensearch(ALLOWED_URL)


# --- verify_loreley_it_opensearch: 接続先の応答による拒否 ---


@pytest.mark.parametrize("failing_path", ["root", "alias"])
@pytest.mark.parametrize("failure", ["connection", "not_json", "http_500"])
def test_a_failed_read_of_the_target_is_refused_not_raised_raw(
    fake_environment: FakeEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    failing_path: str,
    failure: str,
) -> None:
    """接続先の読み取りの失敗(接続不可・JSON でない・200 以外)は、素の例外ではなく拒否にする。

    CI(Linux)で初めて通すとき、拒否なのか基盤の不具合なのかをメッセージで区別できるようにする。
    """

    def get(url: str, **_: Any) -> FakeHttpResponse:
        if url.endswith("/") != (failing_path == "root"):
            return fake_environment._http_get(url)
        if failure == "connection":
            raise httpx.ConnectError("refused")
        if failure == "not_json":

            class NotJson(FakeHttpResponse):
                def json(self) -> Any:
                    raise ValueError("not json")

            return NotJson(200, {})
        return FakeHttpResponse(500, {"error": "boom"})

    monkeypatch.setattr(support.httpx, "get", get)
    with pytest.raises(SyntheticWriteRefusedError):
        verify_loreley_it_opensearch(ALLOWED_URL)


def test_a_node_name_that_differs_from_the_container_hostname_is_refused(
    fake_environment: FakeEnvironment,
) -> None:
    fake_environment.node_name = "some-other-node"
    with pytest.raises(SyntheticWriteRefusedError, match="ノード名") as refused:
        verify_loreley_it_opensearch(ALLOWED_URL)
    # CI(Linux)で一致しないとき、メッセージの値(両方)で原因が分かること。
    assert "'some-other-node'" in str(refused.value)
    assert f"'{NODE_HOSTNAME}'" in str(refused.value)


def test_an_alias_that_points_to_two_indices_is_refused(
    fake_environment: FakeEnvironment,
) -> None:
    fake_environment.aliases = {BACKING_INDEX: {}, "loreley-documents-000002": {}}
    with pytest.raises(SyntheticWriteRefusedError, match="エイリアス"):
        verify_loreley_it_opensearch(ALLOWED_URL)


# --- count_read_failures: 429 由来の 503 の裏付けに使うログの数え方 ---

LINE_429 = (
    "WARNING loreley_api.infrastructure.opensearch.failure: opensearch read failed: "
    "operation=search.search_documents target=search_index kind=unavailable "
    "error=TransportError status=429"
)
LINE_TIMEOUT = (
    "WARNING loreley_api.infrastructure.opensearch.failure: opensearch read failed: "
    "operation=search.search_documents target=search_index kind=timeout "
    "error=ConnectionTimeout status=n/a"
)
LINE_READ_FAILED_503 = (
    "WARNING loreley_api.infrastructure.opensearch.failure: opensearch read failed: "
    "operation=search.fetch_document target=search_index kind=unavailable "
    "error=TransportError status=503"
)
LINE_SHAPE_ERROR = (
    "WARNING loreley_api.infrastructure.opensearch.failure: opensearch read failed: "
    "operation=search.fetch_document target=search_index kind=unavailable "
    "error=ResponseShapeError status=n/a"
)
LINE_REJECTED = (
    "ERROR loreley_api.infrastructure.opensearch.failure: opensearch rejected a request: "
    "operation=search.search_documents status=400 error_type=parsing_exception"
)
LINE_MGET = (
    "WARNING loreley_api.infrastructure.opensearch.responses: opensearch mget had failed "
    "documents: operation=search.fetch_documents target=search_index num_failed=2"
)
LINE_UNREADABLE_DOCUMENT = (
    "ERROR loreley_api.search.services.unreadable_log: search document has unreadable fields: "
    "outcome=rejected document_id=abc source_id=- fields=content"
)
LINE_UNREADABLE_SOURCE = (
    "ERROR loreley_api.search.services.source_list: search source has unreadable fields: "
    "outcome=excluded source_id=s fields=ttl"
)
LINE_UNRELATED = "INFO uvicorn.access: 127.0.0.1 - GET /healthz HTTP/1.1 200"


def test_status_429_and_timeout_lines_are_counted_separately() -> None:
    counts = count_read_failures([LINE_429, LINE_429, LINE_TIMEOUT, LINE_UNRELATED])
    assert counts == ReadFailureCounts(status_429=2, timeout=1, other=0)


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(LINE_READ_FAILED_503, id="read-failed-with-503"),
        pytest.param(LINE_SHAPE_ERROR, id="read-failed-by-response-shape"),
        pytest.param(LINE_REJECTED, id="rejected-request-400"),
        pytest.param(LINE_MGET, id="mget-failed-documents"),
        pytest.param(LINE_UNREADABLE_DOCUMENT, id="unreadable-document"),
        pytest.param(LINE_UNREADABLE_SOURCE, id="unreadable-source"),
    ],
)
def test_a_failure_that_is_not_429_or_timeout_is_counted_as_other(line: str) -> None:
    assert count_read_failures([LINE_429, line]) == ReadFailureCounts(
        status_429=1, timeout=0, other=1
    )


def test_every_marker_of_the_other_unavailable_paths_is_covered_by_a_sample_line() -> None:
    sample_lines = [LINE_REJECTED, LINE_MGET, LINE_UNREADABLE_DOCUMENT, LINE_UNREADABLE_SOURCE]
    for marker in OTHER_UNAVAILABLE_LOG_MARKERS:
        assert sum(marker in line for line in sample_lines) == 1, marker


APP_SOURCES_OF_THE_UNAVAILABLE_LOG_MARKERS = (
    "infrastructure/opensearch/failure.py",
    "infrastructure/opensearch/responses.py",
    "search/services/unreadable_log.py",
    "search/services/source_list.py",
)


def test_the_log_markers_still_appear_in_the_application_sources() -> None:
    """アプリ側のログ文言を変えたのに `support.py` を直し忘れた(503 を `other` に数え漏らす)ことを検知する。

    アプリのコードは import せず、ソースの文字列だけを読む(結合テストはアプリに依存しない)。
    落ちたときは、アプリ側の文言に合わせて `support.OTHER_UNAVAILABLE_LOG_MARKERS` を直す。
    """
    root = Path(__file__).resolve().parents[3] / "apps/api/src/loreley_api"
    sources = "\n".join(
        (root / name).read_text(encoding="utf-8")
        for name in APP_SOURCES_OF_THE_UNAVAILABLE_LOG_MARKERS
    )
    for marker in (*OTHER_UNAVAILABLE_LOG_MARKERS, support.READ_FAILED_LOG_MARKER):
        assert marker in sources, marker


# --- SyntheticDocumentWriter: 書き込み・削除の安全条件(HTTP を記録用の偽物に差し替える) ---


class RecordingOpenSearch(httpx.BaseTransport):
    """OpenSearch への HTTP を記録し、決まった応答を返す偽物(実際のネットワークには接続しない)。"""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.remaining_count = 0
        self.delete_status = 200
        self.delete_body: dict[str, Any] = {"deleted": 1, "failures": []}
        self.failing_delete_source_ids: set[str] = set()
        self.bulk_body: dict[str, Any] = {"errors": False, "items": []}
        self.closed = False

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path.endswith("/_delete_by_query"):
            if self.deleted_source_id_of(request) in self.failing_delete_source_ids:
                return httpx.Response(500, json={"error": "boom"})
            return httpx.Response(self.delete_status, json=self.delete_body)
        if path.endswith("/_count"):
            return httpx.Response(200, json={"count": self.remaining_count})
        if path.endswith("/_bulk"):
            return httpx.Response(200, json=self.bulk_body)
        return httpx.Response(200, json={})

    def close(self) -> None:
        self.closed = True

    @staticmethod
    def deleted_source_id_of(request: httpx.Request) -> str:
        return json.loads(request.content)["query"]["term"]["source_id"]

    def requests_to(self, path_suffix: str) -> list[httpx.Request]:
        return [request for request in self.requests if request.url.path.endswith(path_suffix)]


@pytest.fixture
def opensearch_transport(monkeypatch: pytest.MonkeyPatch) -> RecordingOpenSearch:
    transport = RecordingOpenSearch()
    real_client = httpx.Client
    monkeypatch.setattr(
        support.httpx, "Client", lambda **options: real_client(transport=transport, **options)
    )
    return transport


@pytest.fixture
def writer(
    fake_environment: FakeEnvironment, opensearch_transport: RecordingOpenSearch
) -> SyntheticDocumentWriter:
    """接続先の確認は `fake_environment` で通し、HTTP は `opensearch_transport` が受ける。"""
    return SyntheticDocumentWriter(ALLOWED_URL)


def a_document() -> SyntheticDocument:
    return SyntheticDocument(external_id="a.txt", title="title", content="body")


def test_the_source_id_prefix_is_it_search() -> None:
    assert SYNTHETIC_SOURCE_ID_PREFIX == "it-search-"


def test_new_source_ids_start_with_the_prefix_and_are_unique(
    writer: SyntheticDocumentWriter,
) -> None:
    source_ids = {writer.new_source_id("label") for _ in range(5)}
    assert len(source_ids) == 5
    assert all(source_id.startswith(SYNTHETIC_SOURCE_ID_PREFIX) for source_id in source_ids)


def test_delete_source_sends_an_exact_term_query_to_the_alias(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    source_id = writer.new_source_id("delete")
    writer.delete_source(source_id)

    (delete,) = opensearch_transport.requests_to("_delete_by_query")
    assert delete.method == "POST"
    assert delete.url.path == f"/{SEARCH_INDEX}/_delete_by_query"
    assert delete.url.params["refresh"] == "true"
    assert json.loads(delete.content) == {"query": {"term": {"source_id": source_id}}}
    # 削除クエリのほかに送るのは、同じエイリアスの refresh と件数の確認だけ。
    assert {request.url.path for request in opensearch_transport.requests} == {
        f"/{SEARCH_INDEX}/_delete_by_query",
        f"/{SEARCH_INDEX}/_refresh",
        f"/{SEARCH_INDEX}/_count",
    }


def test_count_sends_an_exact_term_query_to_the_alias(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    source_id = writer.new_source_id("count")
    opensearch_transport.remaining_count = 3
    assert writer.count(source_id) == 3
    (count,) = opensearch_transport.requests_to("_count")
    assert count.url.path == f"/{SEARCH_INDEX}/_count"
    assert json.loads(count.content) == {"query": {"term": {"source_id": source_id}}}


@pytest.mark.parametrize("operation", ["write", "delete_source", "count"])
@pytest.mark.parametrize(
    "source_id",
    [
        pytest.param("other-source-0123456789", id="without-the-prefix"),
        pytest.param("it-src-0123456789", id="other-it-prefix"),
        pytest.param("it-search-not-created-by-this-writer", id="prefix-but-not-owned"),
        pytest.param("it-search-*", id="wildcard-with-the-prefix"),
        pytest.param("it-search-", id="the-prefix-only"),
        pytest.param("", id="empty"),
    ],
)
def test_a_source_id_that_this_writer_did_not_create_is_refused_without_any_http_call(
    operation: str,
    source_id: str,
    writer: SyntheticDocumentWriter,
    opensearch_transport: RecordingOpenSearch,
) -> None:
    operations: dict[str, Callable[[], object]] = {
        "write": lambda: writer.write(source_id, [a_document()]),
        "delete_source": lambda: writer.delete_source(source_id),
        "count": lambda: writer.count(source_id),
    }
    with pytest.raises(SyntheticWriteRefusedError):
        operations[operation]()
    assert opensearch_transport.requests == []


@pytest.mark.parametrize("operation", ["write", "delete_source", "count"])
def test_the_prefix_check_refuses_even_a_source_id_that_is_in_the_owned_set(
    operation: str,
    writer: SyntheticDocumentWriter,
    opensearch_transport: RecordingOpenSearch,
) -> None:
    """所有の確認が破れても(所有の集合に別の ID が入っても)、接頭辞の確認が 2 段目で止めること。"""
    source_id = "production-source"
    writer._owned_source_ids.add(source_id)
    operations: dict[str, Callable[[], object]] = {
        "write": lambda: writer.write(source_id, [a_document()]),
        "delete_source": lambda: writer.delete_source(source_id),
        "count": lambda: writer.count(source_id),
    }
    with pytest.raises(SyntheticWriteRefusedError, match="で始まりません"):
        operations[operation]()
    assert opensearch_transport.requests == []


def test_delete_fails_when_documents_remain_even_if_delete_by_query_returns_200(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    source_id = writer.new_source_id("remaining")
    opensearch_transport.delete_status = 200
    opensearch_transport.remaining_count = 1
    with pytest.raises(AssertionError, match="remain after delete"):
        writer.delete_source(source_id)


def test_delete_succeeds_when_no_documents_remain(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    source_id = writer.new_source_id("clean")
    opensearch_transport.remaining_count = 0
    writer.delete_source(source_id)
    assert len(opensearch_transport.requests_to("_count")) == 1


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [
        pytest.param(500, {"error": "boom"}, "failed: 500", id="not-200"),
        pytest.param(200, {"deleted": 0, "failures": [{"id": "x"}]}, "had failures", id="failures"),
    ],
)
def test_delete_fails_when_delete_by_query_reports_a_failure(
    status: int,
    body: dict[str, Any],
    message: str,
    writer: SyntheticDocumentWriter,
    opensearch_transport: RecordingOpenSearch,
) -> None:
    source_id = writer.new_source_id("failing")
    opensearch_transport.delete_status = status
    opensearch_transport.delete_body = body
    with pytest.raises(AssertionError, match=message):
        writer.delete_source(source_id)


def test_owned_source_deletes_its_documents_even_when_the_test_body_fails(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    with (
        pytest.raises(RuntimeError, match="test body failed"),
        writer.owned_source("body") as source_id,
    ):
        raise RuntimeError("test body failed")
    (delete,) = opensearch_transport.requests_to("_delete_by_query")
    assert json.loads(delete.content) == {"query": {"term": {"source_id": source_id}}}


def test_bulk_actions_are_create_only_and_go_to_the_alias_without_an_index(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    source_id = writer.new_source_id("bulk")
    document_ids = writer.write(
        source_id,
        [
            a_document(),
            SyntheticDocument(external_id="b.txt", title="title b", content=None),
        ],
    )

    (bulk,) = opensearch_transport.requests_to("_bulk")
    assert bulk.url.path == f"/{SEARCH_INDEX}/_bulk"
    assert bulk.headers["Content-Type"] == "application/x-ndjson"
    body = bulk.content.decode()
    assert body.endswith("\n")
    lines = [json.loads(line) for line in body.splitlines()]
    action_lines, source_lines = lines[0::2], lines[1::2]
    assert action_lines == [{"create": {"_id": document_id}} for document_id in document_ids]
    assert len(source_lines) == 2
    for source_line in source_lines:
        assert "_index" not in source_line
        assert source_line["source_id"] == source_id
    # 書いた後は、エイリアスの refresh で検索に見えるようにする。
    assert opensearch_transport.requests[-1].url.path == f"/{SEARCH_INDEX}/_refresh"


def test_bulk_fails_when_opensearch_reports_item_errors(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    source_id = writer.new_source_id("bulk-error")
    opensearch_transport.bulk_body = {
        "errors": True,
        "items": [{"create": {"_id": "x", "status": 409, "error": {"type": "conflict"}}}],
    }
    with pytest.raises(AssertionError, match="bulk had 1 errors"):
        writer.write(source_id, [a_document()])


# --- SyntheticDocumentWriter.cleanup_all: 1 件の失敗で残りの削除を諦めない ---


def test_cleanup_all_deletes_every_source_even_if_the_first_delete_fails(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    source_ids = sorted(writer.new_source_id("cleanup") for _ in range(2))
    opensearch_transport.failing_delete_source_ids = {source_ids[0]}

    with pytest.raises(ExceptionGroup) as failed:
        writer.cleanup_all()

    deleted_source_ids = [
        RecordingOpenSearch.deleted_source_id_of(request)
        for request in opensearch_transport.requests_to("_delete_by_query")
    ]
    assert deleted_source_ids == source_ids
    assert failed.group_contains(AssertionError, match="delete_by_query of")
    assert len(failed.value.exceptions) == 1
    assert opensearch_transport.closed


def test_cleanup_all_closes_the_client_without_raising_when_every_delete_succeeds(
    writer: SyntheticDocumentWriter, opensearch_transport: RecordingOpenSearch
) -> None:
    source_ids = sorted(writer.new_source_id("cleanup") for _ in range(2))
    writer.cleanup_all()
    assert len(opensearch_transport.requests_to("_delete_by_query")) == len(source_ids)
    assert opensearch_transport.closed


# --- make_long_text: 5 MiB 級の合成本文の作り方(小さいサイズで確かめる) ---

SMALL_UTF8_BYTES = 30_000
LONG_TEXT_KINDS = ["ja_prose", "ascii_prose", "ja_unbroken"]


@pytest.mark.parametrize("kind", LONG_TEXT_KINDS)
def test_each_marker_appears_exactly_once_in_the_order_start_middle_end(kind: str) -> None:
    text = make_long_text(kind, SMALL_UTF8_BYTES)
    for marker in LONG_TEXT_MARKERS[kind].values():
        assert text.content.count(marker) == 1, marker
    assert text.position_of("start") < text.position_of("middle") < text.position_of("end")
    assert text.markers == LONG_TEXT_MARKERS[kind]


@pytest.mark.parametrize("kind", LONG_TEXT_KINDS)
def test_the_same_seed_gives_the_same_text_and_another_seed_gives_another(kind: str) -> None:
    first = make_long_text(kind, SMALL_UTF8_BYTES, seed=1)
    assert make_long_text(kind, SMALL_UTF8_BYTES, seed=1).content == first.content
    assert make_long_text(kind, SMALL_UTF8_BYTES, seed=2).content != first.content


@pytest.mark.parametrize("kind", LONG_TEXT_KINDS)
def test_the_reported_size_is_the_utf8_size_of_the_content_and_close_to_the_request(
    kind: str,
) -> None:
    text = make_long_text(kind, SMALL_UTF8_BYTES)
    assert text.utf8_bytes == len(text.content.encode())
    assert SMALL_UTF8_BYTES * 0.9 <= text.utf8_bytes <= SMALL_UTF8_BYTES * 1.1


def test_ascii_prose_is_ascii_only_with_spaces_and_periods() -> None:
    content = make_long_text("ascii_prose", SMALL_UTF8_BYTES).content
    assert content.isascii()
    assert " " in content
    assert ". " in content


def test_japanese_prose_mixes_kanji_and_hiragana_and_avoids_the_two_breaking_characters() -> None:
    content = make_long_text("ja_prose", SMALL_UTF8_BYTES).content
    assert any("\u4e00" <= char <= "\u9fff" for char in content)
    assert any("\u3041" <= char <= "\u3094" for char in content)
    assert "。" in content
    # 実機のハイライタが区切りとして扱う U+3095・U+3096 を含めない(support.py の説明)。
    assert "\u3095" not in content
    assert "\u3096" not in content


def test_japanese_unbroken_is_kanji_only_without_any_break() -> None:
    content = make_long_text("ja_unbroken", SMALL_UTF8_BYTES).content
    assert all("\u4e00" <= char <= "\u9fff" for char in content)
