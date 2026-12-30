"""認証・認可の結合テストの共通部品(認証・認可設計書 `docs/v0.x/system-design/auth/`)。

含むもの:
  - ログインとパスワード変更(初期管理者の準備を含む)、利用者の作成、API トークンの発行
  - 資格情報を付けた HTTP クライアント(`UserSession`)
  - 利用者・セッションの 2 つの索引の直接の読み書き(`AuthIndices`。期限切れなど、API では作れない
    状態を作るテスト用。接続先が `loreley-it` の OpenSearch だと確認できたときだけ使える)

api のコードは import しない(実装の誤りをテストが同じ誤りで見逃さないため)。
"""

import hashlib
import json
import os
import uuid
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from support import (
    ADMIN_API_PREFIX,
    ADMIN_API_URL,
    OPENSEARCH_URL,
    REPOSITORY_ROOT,
    SEARCH_API_PREFIX,
    expect_json,
    poll_until,
    verify_loreley_it_opensearch,
)

AUTH_API_PREFIX = "/api/auth/v1"
WEB_URL = os.environ.get("LORELEY_IT_WEB_URL", "http://127.0.0.1:8090")
USERS_INDEX = os.environ.get("LORELEY_USERS_INDEX_NAME", "loreley-users")
SESSIONS_INDEX = os.environ.get("LORELEY_SESSIONS_INDEX_NAME", "loreley-sessions")
# ローカル構成の Cookie の名前(公開構成は `__Host-` がつく)。
SESSION_COOKIE_NAME = "loreley_session"
PUBLIC_SESSION_COOKIE_NAME = f"__Host-{SESSION_COOKIE_NAME}"
# 組み込みの guest。テストの環境はローカル構成の新規セットアップなので、
# 有効・全データソースで始まる。
GUEST_USERNAME = "guest"
GUEST_MARK_HEADER = "X-Loreley-Guest"

ADMIN_USERNAME = "admin"
INITIAL_ADMIN_PASSWORD = "admin"
# セッションの最初に、初期パスワードから変える値。`--keep` の再実行では、こちらでログインする。
ADMIN_PASSWORD = "loreley-it-admin-password"
TEMPORARY_PASSWORD = "loreley-it-temporary-password"
USER_PASSWORD = "loreley-it-user-password"

SETUP_TIMEOUT_SECONDS = 30.0
SETUP_POLL_INTERVAL_SECONDS = 1.0
HTTP_TIMEOUT_SECONDS = 30.0


# ---- Auth API ----


def cookie_headers(token: str, *, base_url: str = ADMIN_API_URL) -> dict[str, str]:
    """セッションの Cookie と、書き込みの要求に要る `Origin`(ローカル構成は `Host` と一致)。"""
    return {"Cookie": f"{SESSION_COOKIE_NAME}={token}", "Origin": base_url}


def bearer_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login(username: str, password: str, *, base_url: str = ADMIN_API_URL) -> httpx.Response:
    return httpx.post(
        f"{base_url}{AUTH_API_PREFIX}/login",
        json={"username": username, "password": password},
        headers={"Origin": base_url},
        timeout=HTTP_TIMEOUT_SECONDS,
    )


def is_setup_incomplete(response: httpx.Response) -> bool:
    return response.status_code == 503 and response.json()["error"]["code"] == "setup_incomplete"


def login_after_setup(username: str, password: str) -> httpx.Response:
    """初期セットアップ(api の背景のスレッド)が終わるのを待ってから、ログインの応答を返す。"""
    return poll_until(
        lambda: login(username, password),
        lambda response: not is_setup_incomplete(response),
        timeout_secs=SETUP_TIMEOUT_SECONDS,
        poll_interval_secs=SETUP_POLL_INTERVAL_SECONDS,
        what="the initial setup of api completing",
    )


def session_token_of(response: httpx.Response) -> str:
    assert response.status_code == 200, f"{response.status_code} {response.text[:300]}"
    return response.cookies[SESSION_COOKIE_NAME]


def change_password(token: str, current_password: str, new_password: str) -> str:
    """本人のパスワードを変え、新しいセッションのトークンを返す。"""
    response = httpx.put(
        f"{ADMIN_API_URL}{AUTH_API_PREFIX}/password",
        json={"current_password": current_password, "new_password": new_password},
        headers=cookie_headers(token),
        timeout=HTTP_TIMEOUT_SECONDS,
    )
    return session_token_of(response)


def fetch(path: str, headers: dict[str, str] | None = None) -> httpx.Response:
    """api への GET。`headers` がなければ、資格情報なし。"""
    return httpx.get(f"{ADMIN_API_URL}{path}", headers=headers, timeout=HTTP_TIMEOUT_SECONDS)


def fetch_me(headers: dict[str, str]) -> httpx.Response:
    return fetch(f"{AUTH_API_PREFIX}/me", headers)


def web_get(path: str, token: str | None = None) -> httpx.Response:
    """`web` への GET(リダイレクトは追わない)。`token` がなければ未ログイン。"""
    headers = None if token is None else cookie_headers(token, base_url=WEB_URL)
    return httpx.get(f"{WEB_URL}{path}", headers=headers, timeout=HTTP_TIMEOUT_SECONDS)


@dataclass(frozen=True)
class Visitor:
    """ログインしていない利用者(資格情報を送らない)。"""

    def get(self, path: str) -> httpx.Response:
        return fetch(path)

    def search(self, params: Sequence[tuple[str, str]] = ()) -> httpx.Response:
        return httpx.get(
            f"{ADMIN_API_URL}{SEARCH_API_PREFIX}/documents",
            params=list(params),
            timeout=HTTP_TIMEOUT_SECONDS,
        )


@dataclass(frozen=True)
class ApiToken:
    token: str
    token_id: str


@dataclass(frozen=True)
class UserSession:
    """ログイン済みの利用者 1 人(パスワードの変更は済んでいる)。"""

    username: str
    password: str
    token: str

    @property
    def headers(self) -> dict[str, str]:
        return cookie_headers(self.token)

    def get(self, path: str) -> httpx.Response:
        return fetch(path, self.headers)

    def post(self, path: str, body: Any = None) -> httpx.Response:
        return httpx.post(
            f"{ADMIN_API_URL}{path}",
            json=body,
            headers=self.headers,
            timeout=HTTP_TIMEOUT_SECONDS,
        )

    def delete(self, path: str) -> httpx.Response:
        return httpx.delete(
            f"{ADMIN_API_URL}{path}", headers=self.headers, timeout=HTTP_TIMEOUT_SECONDS
        )

    def search(self, params: Sequence[tuple[str, str]] = ()) -> httpx.Response:
        return httpx.get(
            f"{ADMIN_API_URL}{SEARCH_API_PREFIX}/documents",
            params=list(params),
            headers=self.headers,
            timeout=HTTP_TIMEOUT_SECONDS,
        )

    def issue_api_token(self, *, name: str = "it", expires_in_days: int = 1) -> ApiToken:
        body = expect_json(
            self.post(
                f"{AUTH_API_PREFIX}/tokens", {"name": name, "expires_in_days": expires_in_days}
            ),
            201,
        )
        return ApiToken(token=body["token"], token_id=body["token_id"])


def sign_in(username: str, password: str) -> UserSession:
    token = session_token_of(login(username, password))
    return UserSession(username=username, password=password, token=token)


# ---- 利用者の管理(EP-16〜20) ----


def selected_sources(source_ids: Iterable[str]) -> dict[str, Any]:
    return {"mode": "selected", "source_ids": list(source_ids)}


ALL_SOURCES: dict[str, Any] = {"mode": "all", "source_ids": []}


class UserAdmin:
    """管理者のセッションで利用者を作り、変える。"""

    def __init__(self, admin: UserSession) -> None:
        self._admin = admin

    def create(
        self, *, role: str = "user", source_access: dict[str, Any] = ALL_SOURCES
    ) -> dict[str, Any]:
        """一意な名前の利用者を、仮パスワード(要変更)で作る。応答の利用者を返す。"""
        body = {
            "username": f"it-{uuid.uuid4().hex[:12]}",
            "password": TEMPORARY_PASSWORD,
            "role": role,
            "source_access": source_access,
        }
        return dict(expect_json(self._admin.post(f"{ADMIN_API_PREFIX}/users", body), 201))

    def create_signed_in(
        self, *, role: str = "user", source_access: dict[str, Any] = ALL_SOURCES
    ) -> UserSession:
        """利用者を作り、ログインしてパスワードを変えたセッションを返す。"""
        username = self.create(role=role, source_access=source_access)["username"]
        temporary = session_token_of(login(username, TEMPORARY_PASSWORD))
        token = change_password(temporary, TEMPORARY_PASSWORD, USER_PASSWORD)
        return UserSession(username=username, password=USER_PASSWORD, token=token)

    def get(self, username: str) -> dict[str, Any]:
        return dict(expect_json(self._admin.get(f"{ADMIN_API_PREFIX}/users/{username}"), 200))

    def update(self, username: str, **changes: Any) -> dict[str, Any]:
        """読んだ内容に `changes`(`role` などの項目)を当てて、EP-19 で置き換える。"""
        current = self.get(username)
        body = {key: current[key] for key in ("role", "enabled", "source_access", "version")}
        response = httpx.put(
            f"{ADMIN_API_URL}{ADMIN_API_PREFIX}/users/{username}",
            json=body | changes,
            headers=self._admin.headers,
            timeout=HTTP_TIMEOUT_SECONDS,
        )
        return dict(expect_json(response, 200))

    @contextmanager
    def configured_guest(self, **changes: Any) -> Iterator[None]:
        """組み込みの guest の設定を区間の間だけ `changes` にする。抜けるときに元へ戻す。"""
        before = self.get(GUEST_USERNAME)
        self.update(GUEST_USERNAME, **changes)
        try:
            yield
        finally:
            self.update(
                GUEST_USERNAME,
                enabled=before["enabled"],
                source_access=before["source_access"],
            )

    def reset_password(self, username: str) -> None:
        response = httpx.put(
            f"{ADMIN_API_URL}{ADMIN_API_PREFIX}/users/{username}/password",
            json={"password": TEMPORARY_PASSWORD},
            headers=self._admin.headers,
            timeout=HTTP_TIMEOUT_SECONDS,
        )
        expect_json(response, 200)


# ---- 初期管理者の準備 ----


@dataclass(frozen=True)
class InitialAdminState:
    """初期パスワードのまま(変更の前)に観測した応答。"""

    me: dict[str, Any]
    admin_api: httpx.Response
    search_api: httpx.Response
    views: dict[str, httpx.Response]


@dataclass(frozen=True)
class AdminSignIn:
    session: UserSession
    # 変更済みのスタックを使い回した実行(`--keep` の再実行)では、観測できないので `None`。
    initial_state: InitialAdminState | None


def sign_in_admin() -> AdminSignIn:
    """初期管理者のセッションを作る。初回は初期パスワードでログインして、変更する。"""
    with_changed_password = login_after_setup(ADMIN_USERNAME, ADMIN_PASSWORD)
    if with_changed_password.status_code == 200:
        token = session_token_of(with_changed_password)
        return AdminSignIn(UserSession(ADMIN_USERNAME, ADMIN_PASSWORD, token), None)

    first_login = login(ADMIN_USERNAME, INITIAL_ADMIN_PASSWORD)
    initial_token = session_token_of(first_login)
    state = InitialAdminState(
        me=first_login.json(),
        admin_api=fetch(f"{ADMIN_API_PREFIX}/sources", cookie_headers(initial_token)),
        search_api=fetch(f"{SEARCH_API_PREFIX}/sources", cookie_headers(initial_token)),
        views={
            path: httpx.get(
                f"{WEB_URL}{path}",
                headers=cookie_headers(initial_token, base_url=WEB_URL),
                timeout=HTTP_TIMEOUT_SECONDS,
            )
            for path in ("/search/", "/chat/", "/admin/")
        },
    )
    token = change_password(initial_token, INITIAL_ADMIN_PASSWORD, ADMIN_PASSWORD)
    return AdminSignIn(UserSession(ADMIN_USERNAME, ADMIN_PASSWORD, token), state)


# ---- 2 つの索引の直接の読み書き ----


def credential_id_of(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def schema_of(file_name: str) -> Path:
    return REPOSITORY_ROOT / "infra/opensearch/schema" / file_name


class AuthIndices:
    """利用者・セッションの索引を直接読み書きする(接続先を確認してから作る)。"""

    MAX_DOCUMENTS = 1000

    def __init__(self) -> None:
        verify_loreley_it_opensearch(OPENSEARCH_URL)
        self._http = httpx.Client(base_url=OPENSEARCH_URL, timeout=HTTP_TIMEOUT_SECONDS)

    def close(self) -> None:
        self._http.close()

    def exists(self, index: str) -> bool:
        response = self._http.head(f"/{index}")
        assert response.status_code in (200, 404), f"HEAD {index}: {response.status_code}"
        return response.status_code == 200

    def documents(self, index: str) -> dict[str, dict[str, Any]]:
        """全文書(ID → `_source`)。"""
        self._http.post(f"/{index}/_refresh").raise_for_status()
        response = self._http.post(
            f"/{index}/_search",
            json={"query": {"match_all": {}}, "size": self.MAX_DOCUMENTS},
        )
        response.raise_for_status()
        hits = response.json()["hits"]["hits"]
        assert len(hits) < self.MAX_DOCUMENTS, f"{index} has too many documents to read at once"
        return {hit["_id"]: hit["_source"] for hit in hits}

    def get(self, index: str, record_id: str) -> dict[str, Any] | None:
        response = self._http.get(f"/{index}/_doc/{record_id}")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return dict(response.json()["_source"])

    def set_fields(self, index: str, record_id: str, fields: dict[str, Any]) -> None:
        response = self._http.post(
            f"/{index}/_update/{record_id}", params={"refresh": "true"}, json={"doc": fields}
        )
        assert response.status_code == 200, response.text[:300]

    def seq_no(self, index: str, record_id: str) -> int:
        response = self._http.get(f"/{index}/_doc/{record_id}")
        response.raise_for_status()
        return int(response.json()["_seq_no"])

    def mapping_properties(self, index: str) -> dict[str, Any]:
        response = self._http.get(f"/{index}/_mapping")
        response.raise_for_status()
        return dict(response.json()[index]["mappings"]["properties"])

    def put(self, index: str, record_id: str, source: dict[str, Any]) -> None:
        self._http.put(
            f"/{index}/_doc/{record_id}", params={"refresh": "true"}, json=source
        ).raise_for_status()

    def delete(self, index: str, record_id: str) -> None:
        self._http.delete(
            f"/{index}/_doc/{record_id}", params={"refresh": "true"}
        ).raise_for_status()

    def create_index(self, index: str, definition: dict[str, Any]) -> None:
        response = self._http.put(f"/{index}", json=definition)
        assert response.status_code == 200, response.text[:300]

    def try_write(self, index: str, record_id: str) -> httpx.Response:
        """索引の自動作成が禁止されていることの確認用(索引がない状態で呼ぶ)。"""
        return self._http.put(f"/{index}/_doc/{record_id}", json={"username": record_id})

    def delete_index(self, index: str) -> None:
        self._http.delete(f"/{index}").raise_for_status()

    def restore(self, index: str, schema_file: str, documents: dict[str, dict[str, Any]]) -> None:
        """消した索引を、`opensearch-init` と同じスキーマで作り直し、文書を戻す。"""
        if not self.exists(index):
            self.create_index(index, json.loads(schema_of(schema_file).read_text()))
        for record_id, source in documents.items():
            self.put(index, record_id, source)
