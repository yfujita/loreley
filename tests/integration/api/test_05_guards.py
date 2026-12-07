"""テスト基盤の安全装置の確認(スタックに接続しない。docker も実行しない)。

SIT のシナリオではない。合成文書の書き込み先の確認(`verify_loreley_it_opensearch`。R3 の安全条件 1)の
拒否と許可、および 429 由来の 503 の裏付けに使う api のログの数え方(`count_read_failures`。0004 S1)が、
想定どおりに動くことを、`docker`・HTTP を差し替えて確かめる。実機の確認は、スタックを起動した状態の
SIT-85 以降(合成文書の書き込み)と `test_85_*`・`test_86_*`(ログの集計)が担う。

`conftest.py` の自動のフィクスチャ(スタックへの接続確認・ジョブの待ち)は、スタックがなくても
このファイルだけを実行できるよう、このモジュールで何もしないものに差し替える。

扱うシナリオ: なし(基盤の単体テスト)
"""

import json
import subprocess
from collections.abc import Callable
from typing import Any

import pytest

import support
from support import (
    COMPOSE_PROJECT_NAME,
    OTHER_UNAVAILABLE_LOG_MARKERS,
    ReadFailureCounts,
    SyntheticWriteRefusedError,
    count_read_failures,
    verify_loreley_it_opensearch,
)

ALLOWED_URL = "http://127.0.0.1:9200"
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
    host_port: str = "9200",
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


# --- verify_loreley_it_opensearch: URL の拒否(docker も HTTP も使わずに拒否する) ---


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:9200",
        "http://[::1]:9200",
        "http://10.0.0.5:9200",
        "http://opensearch.example.com:9200",
        "https://127.0.0.1:9200",
        "http://127.0.0.1",
        "ftp://127.0.0.1:9200",
        "127.0.0.1:9200",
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
        pytest.param("http://127.0.0.1:9201", {"host_port": "9200"}, id="other-port"),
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


# --- verify_loreley_it_opensearch: 接続先の応答による拒否 ---


def test_a_node_name_that_differs_from_the_container_hostname_is_refused(
    fake_environment: FakeEnvironment,
) -> None:
    fake_environment.node_name = "some-other-node"
    with pytest.raises(SyntheticWriteRefusedError, match="ノード名"):
        verify_loreley_it_opensearch(ALLOWED_URL)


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
