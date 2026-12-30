"""MCP Server の結合テストの共通部品: MCP のクライアント、OpenSearch への合成データの書き込み、
コンテナの操作とログの読み取り。

書き込みの安全条件は、api の結合テスト(tests/integration/api/support.py)の
`SyntheticDocumentWriter` と同じ: 接続先が `loreley-it` の OpenSearch だと確認できたときだけ書き、
この実行が作った `it-mcp-` で始まる `source_id`・利用者・資格情報だけを消す。

この構成には `web` がなく、`api` も publish しないので、利用者と API トークンは、`api` が書くのと
同じ形で 2 つの索引に直接書く(認証・認可設計書 4 章・14.2)。組み込みの guest は `api` が作るので、
有効と閲覧範囲だけを書き換えて、終わりに元へ戻す(書く順で初期状態が変わるため)。
"""

import hashlib
import json
import os
import secrets
import subprocess
import time
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

import anyio
import httpx2
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult

MCP_URL = os.environ.get("LORELEY_IT_MCP_URL", "http://127.0.0.1:8003")
OPENSEARCH_URL = os.environ.get("LORELEY_IT_OPENSEARCH_URL", "http://127.0.0.1:9203")
MCP_ENDPOINT = f"{MCP_URL}/mcp"

COMPOSE_PROJECT_NAME = "loreley-it"
ALLOW_COMPOSE_CONTROL_ENV = "LORELEY_IT_ALLOW_COMPOSE_CONTROL"
SEARCH_INDEX = "loreley-documents"
SOURCES_INDEX = "loreley-sources"
SOURCE_ID_PREFIX = "it-mcp-"
USERS_INDEX = "loreley-users"
SESSIONS_INDEX = "loreley-sessions"
USERNAME_PREFIX = "it-mcp-"
GUEST_USERNAME = "guest"
# `api` の起動直後は、初期セットアップが終わるまで 503 になる(認証設計 8.1)。
SETUP_TIMEOUT_SECONDS = 30.0
OPENSEARCH_HOST = "127.0.0.1"

DOCKER_TIMEOUT_SECONDS = 60.0
HEALTHY_TIMEOUT_SECONDS = 180.0
# mcp の回数制限(毎秒 2 回・連続 10 回。MA 4.3)に当たらない、呼び出しの最小の間隔。
PACED_CALL_INTERVAL_SECONDS = 0.6
# 回数の枠(10 回)が空から満杯に戻るまでの 5 秒に、余裕を足した時間。
RATE_LIMIT_REFILL_SECONDS = 6.0


# ---- MCP の呼び出し ----

_last_paced_call_at = 0.0


@dataclass(frozen=True)
class McpUser:
    """API トークンを持つ利用者 1 人の MCP クライアント。"""

    token: str

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> CallToolResult:
        """回数制限に当たらないように間隔を空けて、Tool を 1 回呼ぶ。"""
        global _last_paced_call_at
        remaining = _last_paced_call_at + PACED_CALL_INTERVAL_SECONDS - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        _last_paced_call_at = time.monotonic()

        async def call() -> CallToolResult:
            async with open_client(self.token) as client:
                return await client.call_tool(name, arguments or {})

        return anyio.run(call)

    def call_successfully(
        self, name: str, arguments: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        result = self.call_tool(name, arguments)
        assert result.is_error is False, error_text(result)
        assert result.structured_content is not None
        return result.structured_content

    def wait_until_ready(self) -> None:
        """Tool の呼び出しが成功するまで待つ(`api` の初期セットアップの完了)。"""
        deadline = time.monotonic() + SETUP_TIMEOUT_SECONDS
        while (result := self.call_tool("list_sources")).is_error:
            assert time.monotonic() < deadline, error_text(result)
            time.sleep(1)


@asynccontextmanager
async def open_client(token: str) -> AsyncIterator[Client]:
    async with (
        httpx2.AsyncClient(
            headers=bearer_headers(token), timeout=DOCKER_TIMEOUT_SECONDS, trust_env=False
        ) as http,
        Client(streamable_http_client(MCP_ENDPOINT, http_client=http)) as client,
    ):
        yield client


def bearer_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def generate_api_token() -> str:
    """`api` が発行するのと同じ形の API トークン(保存しなければ、無効なトークンになる)。"""
    return f"lrly_{secrets.token_urlsafe(32)}"


def error_text(result: CallToolResult) -> str:
    return " ".join(getattr(block, "text", "") for block in result.content)


@dataclass(frozen=True)
class TimedResult:
    result: CallToolResult
    elapsed_secs: float


def call_concurrently(
    calls: Sequence[tuple[McpUser, str, dict[str, Any]]],
) -> list[TimedResult]:
    """間隔を空けずに、同時に呼ぶ(接続は利用者ごとに 1 つ)。戻り値は `calls` の順。"""

    async def run() -> list[TimedResult]:
        results: dict[int, TimedResult] = {}
        users = list(dict.fromkeys(user for user, _, _ in calls))

        async def call(client: Client, index: int, name: str, arguments: dict[str, Any]) -> None:
            started_at = time.monotonic()
            result = await client.call_tool(name, arguments)
            results[index] = TimedResult(result, time.monotonic() - started_at)

        async def run_calls_of(user: McpUser) -> None:
            async with (
                open_client(user.token) as client,
                anyio.create_task_group() as calls_of_user,
            ):
                for index, (owner, name, arguments) in enumerate(calls):
                    if owner == user:
                        calls_of_user.start_soon(call, client, index, name, arguments)

        async with anyio.create_task_group() as task_group:
            for user in users:
                task_group.start_soon(run_calls_of, user)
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


def fetch_anonymous_status_of_search_api() -> int:
    """`mcp` のコンテナから、資格情報なしで Search API を呼んだときのステータス。"""
    script = (
        "import urllib.request\n"
        "print(urllib.request.urlopen('http://api:8080/api/search/v1/sources', timeout=10).status)"
    )
    return int(docker("exec", inspect_service("mcp")["Id"], "python", "-c", script))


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
        self._usernames: list[str] = []
        self._credential_ids: list[str] = []
        self._initial_guest: dict[str, Any] | None = None

    def enable_guest(self) -> None:
        """組み込みの guest を、有効・全データソースにする。"""
        response = self._http.get(f"/{USERS_INDEX}/_doc/{GUEST_USERNAME}")
        assert response.status_code == 200, f"api が guest を作っていません: {response.text}"
        current = response.json()["_source"]
        assert current.get("builtin") == GUEST_USERNAME, current
        if self._initial_guest is None:
            self._initial_guest = current
        self._write_guest(
            current | {"enabled": True, "source_access_mode": "all", "source_grants": []}
        )

    def _write_guest(self, source: dict[str, Any]) -> None:
        response = self._http.put(
            f"/{USERS_INDEX}/_doc/{GUEST_USERNAME}", params={"refresh": "true"}, json=source
        )
        assert response.status_code == 200, response.text

    def create_user(self, *, source_ids: Sequence[str] | None = None) -> McpUser:
        """利用者と API トークンを書く。`source_ids` が `None` なら、閲覧範囲は全部。"""
        username = f"{USERNAME_PREFIX}{uuid.uuid4().hex[:12]}"
        auth_version = secrets.token_hex(16)
        now = datetime.now(UTC)
        written_at = now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        self._create(
            USERS_INDEX,
            username,
            {
                "username": username,
                # このテストはログインしないので、照合できない値でよい。
                "password_hash": "not-a-password-hash",
                "role": "user",
                "enabled": True,
                "password_change_required": False,
                "source_access_mode": "all" if source_ids is None else "selected",
                # 合成のデータソースは `registration_id` を持たないので、空の値で付与する。
                "source_grants": [
                    {"source_id": source_id, "registration_id": ""}
                    for source_id in source_ids or []
                ],
                "auth_version": auth_version,
                "created_at": written_at,
                "updated_at": written_at,
            },
        )
        self._usernames.append(username)

        token = generate_api_token()
        credential_id = hashlib.sha256(token.encode()).hexdigest()
        self._create(
            SESSIONS_INDEX,
            credential_id,
            {
                "kind": "api_token",
                "username": username,
                "auth_version": auth_version,
                "created_at": written_at,
                "expires_at": (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "token_id": str(uuid.uuid4()),
                "name": "mcp integration test",
            },
        )
        self._credential_ids.append(credential_id)
        return McpUser(token)

    def _create(self, index: str, record_id: str, source: dict[str, Any]) -> None:
        response = self._http.put(
            f"/{index}/_create/{record_id}", params={"refresh": "true"}, json=source
        )
        assert response.status_code == 201, response.text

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
            if self._initial_guest is not None:
                self._write_guest(self._initial_guest)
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
            for index, record_ids in (
                (SESSIONS_INDEX, self._credential_ids),
                (USERS_INDEX, self._usernames),
            ):
                for record_id in record_ids:
                    response = self._http.delete(
                        f"/{index}/_doc/{record_id}", params={"refresh": "true"}
                    )
                    assert response.status_code == 200, response.text
        finally:
            self._http.close()
