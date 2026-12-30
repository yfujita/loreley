"""結合テストの共通部品: Chat API の呼び出し、LLM のスタブの記録、コンテナの操作、
OpenSearch への合成データの書き込み。

書き込みの安全条件は、mcp の結合テスト(tests/integration/mcp/support.py)の `SyntheticData` と同じ:
接続先が `loreley-it` の OpenSearch だと確認できたときだけ書き、この実行が作った `it-chat-` で始まる
`source_id`・利用者・資格情報だけを消す。

利用者とセッションは、`api` が書くのと同じ形で 2 つの索引に直接書き、そのセッションの Cookie で呼ぶ
(認証・認可設計書 4 章・14.2)。`web` は Cookie を代理トークンに差し替えて `chat` に渡す(v0.3 10.3)。
組み込みの guest は `api` が作るので、設定だけを書き換えて、終わりに元へ戻す
(書く順で初期状態が変わるため、guest を使うテストは毎回指定する)。
"""

import hashlib
import json
import os
import secrets
import subprocess
import time
import uuid
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx2

WEB_URL = os.environ.get("LORELEY_IT_WEB_URL", "http://127.0.0.1:8090")
LLM_STUB_URL = os.environ.get("LORELEY_IT_LLM_STUB_URL", "http://127.0.0.1:8005")
OPENSEARCH_URL = os.environ.get("LORELEY_IT_OPENSEARCH_URL", "http://127.0.0.1:9203")
ANSWERS_URL = f"{WEB_URL}/api/chat/v1/answers"
STATUS_URL = f"{WEB_URL}/api/chat/v1/status"

# compose.test.yaml の `chat` の値と揃える。
LLM_HOST = "llm-stub:8005"
LLM_MODEL = "loreley-it-stub"
LLM_API_KEY = "loreley-it-fake-api-key"

ROOT_DIR = Path(__file__).resolve().parents[3]
COMPOSE_PROJECT_NAME = "loreley-it"
COMPOSE_FILES = ("deploy/compose/compose.yaml", "tests/integration/chat/compose.test.yaml")
ALLOW_COMPOSE_CONTROL_ENV = "LORELEY_IT_ALLOW_COMPOSE_CONTROL"
SEARCH_INDEX = "loreley-documents"
SOURCES_INDEX = "loreley-sources"
SOURCE_ID_PREFIX = "it-chat-"
USERS_INDEX = "loreley-users"
SESSIONS_INDEX = "loreley-sessions"
USERNAME_PREFIX = "it-chat-"
GUEST_USERNAME = "guest"
# ローカル構成の Cookie の名前。
SESSION_COOKIE_NAME = "loreley_session"
# llm-stub/server.py の `LINGER_SECONDS` と揃える。
STUB_LINGER_SECONDS = 3.0
OPENSEARCH_HOST = "127.0.0.1"

REQUEST_TIMEOUT_SECONDS = 90.0
DOCKER_TIMEOUT_SECONDS = 120.0
WAIT_TIMEOUT_SECONDS = 180.0
POLL_INTERVAL_SECONDS = 0.1


def wait_until(condition: Callable[[], bool], description: str, timeout_secs: float) -> None:
    deadline = time.monotonic() + timeout_secs
    while not condition():
        assert time.monotonic() < deadline, f"{timeout_secs} 秒以内に{description}になりません"
        time.sleep(POLL_INTERVAL_SECONDS)


# ---- Chat API(web の Nginx 経由) ----


@dataclass(frozen=True)
class ReceivedEvent:
    name: str
    data: dict[str, Any]
    received_at: float  # `time.monotonic()`


def answer_body(question: str, **overrides: Any) -> dict[str, Any]:
    body = {"question": question, "history": [], "llm_host": LLM_HOST, "llm_model": LLM_MODEL}
    return body | overrides


def session_headers(token: str) -> dict[str, str]:
    return {"Cookie": f"{SESSION_COOKIE_NAME}={token}", "Origin": WEB_URL}


@dataclass(frozen=True)
class ChatUser:
    """ブラウザ 1 つ。`token` はセッションの Cookie の値で、`None` はログインしていない。"""

    token: str | None
    username: str | None = None

    @property
    def headers(self) -> dict[str, str]:
        if self.token is None:
            return {"Origin": WEB_URL}
        return session_headers(self.token)

    @contextmanager
    def answer_stream(self, question: str, **overrides: Any) -> Iterator[Iterator[ReceivedEvent]]:
        """配信を受ける。ブロックを抜けると接続を閉じる(途中で抜ければ中止になる)。"""
        with (
            httpx2.Client(trust_env=False, timeout=REQUEST_TIMEOUT_SECONDS) as client,
            client.stream(
                "POST",
                ANSWERS_URL,
                json=answer_body(question, **overrides),
                headers=self.headers,
            ) as response,
        ):
            if response.status_code != 200:
                response.read()
            assert response.status_code == 200, response.text
            yield (
                ReceivedEvent(sse.event, json.loads(sse.data), time.monotonic())
                for sse in httpx2.EventSource(response)
            )

    def ask(self, question: str, **overrides: Any) -> list[ReceivedEvent]:
        with self.answer_stream(question, **overrides) as events:
            return list(events)

    def post_answer(self, question: str, **overrides: Any) -> httpx2.Response:
        """配信を始める前に失敗する要求や、失敗の本文を調べる要求を送る。"""
        return httpx2.post(
            ANSWERS_URL,
            json=answer_body(question, **overrides),
            headers=self.headers,
            trust_env=False,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

    def get(self, path: str, **params: str) -> httpx2.Response:
        """`web` の View と API への GET。"""
        return httpx2.get(
            f"{WEB_URL}{path}",
            params=params,
            headers=self.headers,
            trust_env=False,
            timeout=10.0,
        )

    def fetch_status(self) -> httpx2.Response:
        return httpx2.get(STATUS_URL, headers=self.headers, trust_env=False, timeout=10.0)


def answer_text(events: Sequence[ReceivedEvent]) -> str:
    """画面と同じく、`status` が来たらそれまでの文を捨てる。"""
    text = ""
    for event in events:
        if event.name == "status":
            text = ""
        elif event.name == "delta":
            text += event.data["text"]
    return text


def error_code(events: Sequence[ReceivedEvent]) -> str:
    assert events[-1].name == "error", [(event.name, event.data) for event in events]
    return events[-1].data["error"]["code"]


def done_data(events: Sequence[ReceivedEvent]) -> dict[str, Any]:
    assert events[-1].name == "done", [(event.name, event.data) for event in events]
    return events[-1].data


VISITOR = ChatUser(token=None)


# 引数は、あれば Cookie ヘッダーの値。
_FETCH_CHAT_CREDENTIAL_SCRIPT = """
import sys, urllib.request
request = urllib.request.Request(
    "http://api:8080/internal/auth/v1/chat-credential",
    headers={"Cookie": sys.argv[1]} if sys.argv[1:] else {},
)
with urllib.request.urlopen(request, timeout=10) as response:
    print(response.headers.get("X-Loreley-Chat-Authorization", ""))
"""


def fetch_delegated_token(user: ChatUser) -> str:
    """`web` が受け取るのと同じ代理トークンを、`frontend` の中から受け取る(30 分の間は同じ値)。

    `chat` を止めるテストでも使えるように、`mcp` のコンテナから呼ぶ。
    """
    cookie = user.headers.get("Cookie")
    output = docker(
        "exec",
        container_id("mcp"),
        "python",
        "-c",
        _FETCH_CHAT_CREDENTIAL_SCRIPT,
        *([] if cookie is None else [cookie]),
    )
    scheme, _, token = output.partition(" ")
    assert scheme == "Bearer" and len(token) == 43, "代理トークンを受け取れません"
    return token


# ---- LLM のスタブの記録 ----


def stub_records() -> list[dict[str, Any]]:
    response = httpx2.get(f"{LLM_STUB_URL}/records", trust_env=False, timeout=10.0)
    response.raise_for_status()
    return response.json()["records"]


def stub_records_since(num_previous: int) -> list[dict[str, Any]]:
    return stub_records()[num_previous:]


def tool_outputs(record: dict[str, Any]) -> list[str]:
    return [
        item["output"]
        for item in record["body"]["input"]
        if item.get("type") == "function_call_output"
    ]


# ---- コンテナ ----


def compose(*arguments: str, env: dict[str, str] | None = None) -> str:
    files = [argument for path in COMPOSE_FILES for argument in ("-f", path)]
    return docker("compose", "-p", COMPOSE_PROJECT_NAME, *files, *arguments, env=env)


def docker(*arguments: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        ["docker", *arguments],
        capture_output=True,
        text=True,
        timeout=DOCKER_TIMEOUT_SECONDS,
        check=False,
        cwd=ROOT_DIR,
        env=None if env is None else os.environ | env,
    )
    assert result.returncode == 0, f"docker {' '.join(arguments)} failed: {result.stderr[-300:]}"
    return result.stdout.strip()


def container_id(service: str) -> str:
    """`loreley-it` の `service` のコンテナ(停止中を含む)。"""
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
    return container_ids[0]


def is_healthy(service: str) -> bool:
    # 全体の inspect は環境変数を含むので、状態だけを取り出す。
    state = docker(
        "inspect", "--format", "{{.State.Status}} {{.State.Health.Status}}", container_id(service)
    )
    return state == "running healthy"


def wait_healthy(service: str) -> None:
    wait_until(lambda: is_healthy(service), f"{service} が healthy に", WAIT_TIMEOUT_SECONDS)


@contextmanager
def stopped_service(service: str) -> Iterator[None]:
    docker("stop", container_id(service))
    try:
        yield
    finally:
        docker("start", container_id(service))
        wait_healthy(service)


@contextmanager
def paused_service(service: str) -> Iterator[None]:
    """接続は受け付けたまま、応答しない状態にする。"""
    docker("pause", container_id(service))
    try:
        yield
    finally:
        docker("unpause", container_id(service))
        wait_healthy(service)


def recreate_chat(env: dict[str, str]) -> None:
    """compose.test.yaml の `LORELEY_IT_CHAT_*` を変えて `chat` を作り直す。`{}` で元に戻る。"""
    compose("up", "-d", "--no-deps", "--force-recreate", "chat", env=env)
    wait_healthy("chat")


def chat_status_is_reachable_with(user: ChatUser, expected: dict[str, Any]) -> bool:
    """作り直した直後は、Nginx が前のアドレスを最大 10 秒覚えている。"""
    try:
        response = user.fetch_status()
    except httpx2.HTTPError:
        return False
    return response.status_code == 200 and response.json() == expected


def log_text(service: str) -> str:
    result = subprocess.run(
        ["docker", "logs", container_id(service)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=DOCKER_TIMEOUT_SECONDS,
        check=True,
    )
    return result.stdout


# ---- 合成データ ----


def verify_loreley_it_opensearch() -> None:
    """接続先が `loreley-it` の OpenSearch であることを確認する。できなければ書かずに失敗する。"""
    url = urlsplit(OPENSEARCH_URL)
    assert url.scheme == "http" and url.hostname == OPENSEARCH_HOST and url.port is not None, (
        f"LORELEY_IT_OPENSEARCH_URL={OPENSEARCH_URL!r} は {OPENSEARCH_HOST} の http の URL では"
        "ありません(合成データは書きません)"
    )
    opensearch = container_id("opensearch")
    published = docker("port", opensearch, "9200/tcp").splitlines()
    assert f"{OPENSEARCH_HOST}:{url.port}" in published, (
        f"{COMPOSE_PROJECT_NAME} の opensearch は {url.port} に publish されていません: {published}"
    )
    node_name = httpx2.get(f"{OPENSEARCH_URL}/", trust_env=False).json()["name"]
    hostname = docker("inspect", "--format", "{{.Config.Hostname}}", opensearch)
    assert node_name == hostname, (
        f"接続先のノード名 {node_name!r} が、コンテナのホスト名 {hostname!r} と違います"
    )


def credential_id_of(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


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

    def set_guest(self, *, enabled: bool, source_ids: Sequence[str] | None = None) -> None:
        """組み込みの guest の有効と閲覧範囲を書く。`source_ids` が `None` なら、閲覧範囲は全部。"""
        response = self._http.get(f"/{USERS_INDEX}/_doc/{GUEST_USERNAME}")
        assert response.status_code == 200, f"api が guest を作っていません: {response.text}"
        current = response.json()["_source"]
        assert current.get("builtin") == GUEST_USERNAME, current
        if self._initial_guest is None:
            self._initial_guest = current
        self._write_user(
            GUEST_USERNAME,
            current
            | {
                "enabled": enabled,
                "source_access_mode": "all" if source_ids is None else "selected",
                "source_grants": [
                    {"source_id": source_id, "registration_id": ""}
                    for source_id in source_ids or []
                ],
            },
        )

    def update_user(self, user: ChatUser, fields: dict[str, Any]) -> None:
        """この実行が作った利用者の文書を、直接書き換える。"""
        assert user.username in self._usernames
        response = self._http.get(f"/{USERS_INDEX}/_doc/{user.username}")
        assert response.status_code == 200, response.text
        self._write_user(user.username, response.json()["_source"] | fields)

    def _write_user(self, username: str, source: dict[str, Any]) -> None:
        response = self._http.put(
            f"/{USERS_INDEX}/_doc/{username}", params={"refresh": "true"}, json=source
        )
        assert response.status_code == 200, response.text

    def create_user(
        self,
        *,
        role: str = "user",
        source_ids: Sequence[str] | None = None,
        password_change_required: bool = False,
    ) -> ChatUser:
        """利用者とセッションを書く。`source_ids` が `None` なら、閲覧範囲は全部。"""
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
                "role": role,
                "enabled": True,
                "password_change_required": password_change_required,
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

        token = secrets.token_urlsafe(32)
        credential_id = credential_id_of(token)
        self._create(
            SESSIONS_INDEX,
            credential_id,
            {
                "kind": "session",
                "username": username,
                "auth_version": auth_version,
                "created_at": written_at,
                "expires_at": (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            },
        )
        self._credential_ids.append(credential_id)
        return ChatUser(token, username)

    def delete_session(self, user: ChatUser) -> None:
        """ログアウトと同じく、セッションの文書を消す。"""
        assert user.token is not None
        credential_id = credential_id_of(user.token)
        response = self._http.delete(
            f"/{SESSIONS_INDEX}/_doc/{credential_id}", params={"refresh": "true"}
        )
        assert response.status_code == 200, response.text
        self._credential_ids.remove(credential_id)

    def _create(self, index: str, record_id: str, source: dict[str, Any]) -> None:
        response = self._http.put(
            f"/{index}/_create/{record_id}", params={"refresh": "true"}, json=source
        )
        assert response.status_code == 201, response.text

    def create_source(self, label: str) -> str:
        source_id = f"{SOURCE_ID_PREFIX}{label}-{uuid.uuid4().hex[:8]}"
        response = self._http.put(
            f"/{SOURCES_INDEX}/_create/{source_id}",
            params={"refresh": "true"},
            json={
                "source_id": source_id,
                "connector_type": "file_system",
                "description": "Chat の結合テスト用",
                "status": "enabled",
                "connector_config": {"root": "/data/documents"},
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
                self._write_user(GUEST_USERNAME, self._initial_guest)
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
