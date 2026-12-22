"""MCP Server の結合テストの共通部品: MCP のクライアント、OpenSearch への合成データの書き込み、
コンテナの操作とログの読み取り。

書き込みの安全条件は、api の結合テスト(tests/integration/api/support.py)の
`SyntheticDocumentWriter` と同じ: 接続先が `loreley-it` の OpenSearch だと確認できたときだけ書き、
この実行が作った `it-mcp-` で始まる `source_id` だけを消す。
"""

import hashlib
import json
import os
import subprocess
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import anyio
import httpx2
from mcp.client import Client
from mcp.types import CallToolResult

MCP_URL = os.environ.get("LORELEY_IT_MCP_URL", "http://127.0.0.1:8003")
OPENSEARCH_URL = os.environ.get("LORELEY_IT_OPENSEARCH_URL", "http://127.0.0.1:9203")
MCP_ENDPOINT = f"{MCP_URL}/mcp"

COMPOSE_PROJECT_NAME = "loreley-it"
ALLOW_COMPOSE_CONTROL_ENV = "LORELEY_IT_ALLOW_COMPOSE_CONTROL"
SEARCH_INDEX = "loreley-documents"
SOURCES_INDEX = "loreley-sources"
SOURCE_ID_PREFIX = "it-mcp-"
OPENSEARCH_HOST = "127.0.0.1"

DOCKER_TIMEOUT_SECONDS = 60.0
HEALTHY_TIMEOUT_SECONDS = 180.0
# mcp の回数制限(毎秒 2 回・連続 10 回。MA 4.3)に当たらない、呼び出しの最小の間隔。
PACED_CALL_INTERVAL_SECONDS = 0.6
# 回数の枠(10 回)が空から満杯に戻るまでの 5 秒に、余裕を足した時間。
RATE_LIMIT_REFILL_SECONDS = 6.0


# ---- MCP の呼び出し ----

_last_paced_call_at = 0.0


def call_tool(name: str, arguments: dict[str, Any] | None = None) -> CallToolResult:
    """回数制限に当たらないように間隔を空けて、Tool を 1 回呼ぶ。"""
    global _last_paced_call_at
    remaining = _last_paced_call_at + PACED_CALL_INTERVAL_SECONDS - time.monotonic()
    if remaining > 0:
        time.sleep(remaining)
    _last_paced_call_at = time.monotonic()

    async def call() -> CallToolResult:
        async with Client(MCP_ENDPOINT) as client:
            return await client.call_tool(name, arguments or {})

    return anyio.run(call)


def call_successfully(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    result = call_tool(name, arguments)
    assert result.is_error is False, error_text(result)
    assert result.structured_content is not None
    return result.structured_content


def error_text(result: CallToolResult) -> str:
    return " ".join(getattr(block, "text", "") for block in result.content)


@dataclass(frozen=True)
class TimedResult:
    result: CallToolResult
    elapsed_secs: float


def call_concurrently(calls: Sequence[tuple[str, dict[str, Any]]]) -> list[TimedResult]:
    """間隔を空けずに、同時に呼ぶ(負荷の確認用)。戻り値は `calls` の順。"""

    async def run() -> list[TimedResult]:
        results: dict[int, TimedResult] = {}

        async with Client(MCP_ENDPOINT) as client:

            async def call(index: int, name: str, arguments: dict[str, Any]) -> None:
                started_at = time.monotonic()
                result = await client.call_tool(name, arguments)
                results[index] = TimedResult(result, time.monotonic() - started_at)

            async with anyio.create_task_group() as task_group:
                for index, (name, arguments) in enumerate(calls):
                    task_group.start_soon(call, index, name, arguments)
        return [results[index] for index in range(len(calls))]

    return anyio.run(run)


# ---- コンテナ ----


def docker(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", *arguments],
        capture_output=True,
        text=True,
        timeout=DOCKER_TIMEOUT_SECONDS,
        check=False,
    )
    assert result.returncode == 0, f"docker {' '.join(arguments)} failed: {result.stderr[-300:]}"
    return result.stdout.strip()


def inspect_service(service: str) -> dict[str, Any]:
    """`loreley-it` の `service` のコンテナ(停止中を含む)を `docker inspect` した結果。"""
    container_ids = docker(
        "ps",
        "--all",
        "--filter",
        f"label=com.docker.compose.project={COMPOSE_PROJECT_NAME}",
        "--filter",
        f"label=com.docker.compose.service={service}",
        "--format",
        "{{.ID}}",
    ).split()
    assert len(container_ids) == 1, f"{service} のコンテナが {len(container_ids)} 個あります"
    return json.loads(docker("inspect", "--format", "{{json .}}", container_ids[0]))


def published_ports(service: str) -> dict[str, list[dict[str, str]]]:
    """publish されているコンテナのポートだけを返す。"""
    ports = inspect_service(service)["NetworkSettings"]["Ports"] or {}
    return {port: bindings for port, bindings in ports.items() if bindings}


def is_healthy(service: str) -> bool:
    state = inspect_service(service)["State"]
    return state["Status"] == "running" and state["Health"]["Status"] == "healthy"


def stop_service(service: str) -> None:
    docker("stop", inspect_service(service)["Id"])


def start_service_and_wait_healthy(service: str) -> None:
    docker("start", inspect_service(service)["Id"])
    deadline = time.monotonic() + HEALTHY_TIMEOUT_SECONDS
    while not is_healthy(service):
        assert time.monotonic() < deadline, f"{service} が healthy になりません"
        time.sleep(1)


def service_log_lines(service: str) -> list[str]:
    result = subprocess.run(
        ["docker", "logs", inspect_service(service)["Id"]],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=DOCKER_TIMEOUT_SECONDS,
        check=True,
    )
    return result.stdout.splitlines()


# ---- 合成データ ----


def verify_loreley_it_opensearch() -> None:
    """接続先が `loreley-it` の OpenSearch であることを確認する。できなければ書かずに失敗する。

    URL が 127.0.0.1 の http であること、`loreley-it` の opensearch コンテナがそのポートを publish
    していること、接続先のノード名がそのコンテナのホスト名であることを確かめる(同じポートを使う
    別の相手に書かないため)。
    """
    url = urlsplit(OPENSEARCH_URL)
    assert url.scheme == "http" and url.hostname == OPENSEARCH_HOST and url.port is not None, (
        f"LORELEY_IT_OPENSEARCH_URL={OPENSEARCH_URL!r} は {OPENSEARCH_HOST} の http の URL では"
        "ありません(合成データは書きません)"
    )
    bindings = published_ports("opensearch").get("9200/tcp", [])
    assert {"HostIp": OPENSEARCH_HOST, "HostPort": str(url.port)} in bindings, (
        f"{COMPOSE_PROJECT_NAME} の opensearch は {url.port} に publish されていません: {bindings}"
    )
    node_name = httpx2.get(f"{OPENSEARCH_URL}/", trust_env=False).json()["name"]
    hostname = inspect_service("opensearch")["Config"]["Hostname"]
    assert node_name == hostname, (
        f"接続先のノード名 {node_name!r} が、コンテナのホスト名 {hostname!r} と違います"
    )


def compute_document_id(source_id: str, external_id: str) -> str:
    """Indexer の `document_id` の定義(api の結合テストと同じ独立実装)。"""
    return hashlib.sha256(f"{source_id}\0{external_id}".encode()).hexdigest()


@dataclass(frozen=True)
class SyntheticDocument:
    external_id: str
    title: str
    content: str

    def as_source(self, source_id: str) -> dict[str, Any]:
        """Indexer が書く形の `_source`(索引は `dynamic: strict`)。"""
        written_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        body = self.content.encode()
        return {
            "document_id": compute_document_id(source_id, self.external_id),
            "source_id": source_id,
            "external_id": self.external_id,
            "title": self.title,
            "path": self.external_id,
            "mime_type": "text/plain",
            "size": len(body),
            "content_hash": hashlib.sha256(f"{self.title}\0".encode() + body).hexdigest(),
            "indexed_at": written_at,
            "last_seen_at": written_at,
            "truncated": False,
            "index_status": "indexed",
            "content": self.content,
            "text_hash": hashlib.sha256(body).hexdigest(),
            "summary_status": "disabled",
        }


class SyntheticData:
    """データソースの設定と検索インデックスの文書を書き、自分の `source_id` の分だけを消す。"""

    def __init__(self) -> None:
        verify_loreley_it_opensearch()
        self._http = httpx2.Client(base_url=OPENSEARCH_URL, timeout=60.0, trust_env=False)
        self._source_ids: list[str] = []

    def create_source(self, label: str, *, description: str, connector_config: dict) -> str:
        source_id = f"{SOURCE_ID_PREFIX}{label}-{uuid.uuid4().hex[:8]}"
        response = self._http.put(
            f"/{SOURCES_INDEX}/_create/{source_id}",
            params={"refresh": "true"},
            json={
                "source_id": source_id,
                "connector_type": "file_system",
                "description": description,
                "status": "enabled",
                "connector_config": connector_config,
            },
        )
        assert response.status_code == 201, response.text
        # 作成できたものだけを後片付けの対象にする(衝突した他者のデータを消さない)。
        self._source_ids.append(source_id)
        return source_id

    def write_documents(self, source_id: str, documents: Sequence[SyntheticDocument]) -> list[str]:
        assert source_id in self._source_ids
        sources = [document.as_source(source_id) for document in documents]
        lines = []
        for source in sources:
            lines.append(json.dumps({"create": {"_id": source["document_id"]}}))
            lines.append(json.dumps(source, ensure_ascii=False))
        response = self._http.post(
            f"/{SEARCH_INDEX}/_bulk",
            params={"refresh": "true"},
            content=("\n".join(lines) + "\n").encode(),
            headers={"Content-Type": "application/x-ndjson"},
        )
        assert response.status_code == 200 and not response.json()["errors"], response.text[:500]
        return [source["document_id"] for source in sources]

    def cleanup(self) -> None:
        try:
            for source_id in self._source_ids:
                response = self._http.post(
                    f"/{SEARCH_INDEX}/_delete_by_query",
                    params={"refresh": "true", "conflicts": "proceed"},
                    json={"query": {"term": {"source_id": source_id}}},
                )
                assert response.status_code == 200, response.text
                response = self._http.delete(
                    f"/{SOURCES_INDEX}/_doc/{source_id}", params={"refresh": "true"}
                )
                assert response.status_code == 200, response.text
        finally:
            self._http.close()
