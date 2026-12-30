"""guest の閲覧範囲が、検索・一覧・ID 指定の取得に適用されること(認証・認可設計書 v0.2 3 章・5 章)。

guard は本物を使う(資格情報のない要求が guest になり、guest の文書の権限で絞られる)。
"""

import dataclasses
from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.auth import AccessGate
from loreley_api.common.access import AllSources, GrantedSourceAccess
from loreley_api.common.identifiers import Username
from loreley_api.common.results import Failed
from loreley_api.identity import IdentityServices, build_identity_services
from loreley_api.identity.tokens import (
    credential_id_of,
    generate_api_token,
    generate_session_token,
)
from loreley_api.identity.users import new_user_record
from loreley_api.infrastructure.auth_store import CredentialKind, CredentialRecord
from loreley_api.search import create_search_app
from loreley_api.server import SubAppMount, create_app
from tests.fakes.clock import DEFAULT_NOW, FixedClock
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.guests import guest_record
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.fakes.principals import granted
from tests.search.factories import (
    DOCUMENT_ID,
    SEARCH_PREFIX,
    make_search_dependencies,
    script_search,
)

DOCUMENTS = f"{SEARCH_PREFIX}/documents"
DOCUMENT = f"{DOCUMENTS}/{DOCUMENT_ID}"
SOURCES = f"{SEARCH_PREFIX}/sources"


@pytest.fixture
def store() -> InMemoryAuthStore:
    return InMemoryAuthStore()


@pytest.fixture
def services(store: InMemoryAuthStore) -> IdentityServices:
    services = build_identity_services(
        store=store,
        clock=FixedClock(),
        initial_admin_password=None,
        is_public=False,
        hasher=FakePasswordHasher(),
    )
    services.setup_state.mark_complete()
    return services


@pytest.fixture
def client(
    services: IdentityServices, readers: InMemoryReaders, inline_runner: InlineRunner
) -> TestClient:
    for source_id in ("docs", "secret"):
        readers.put_source(source_id, connector_type="file_system")
    readers.put_document(
        DOCUMENT_ID,
        source_id="secret",
        title="人事評価",
        index_status="indexed",
        content="本文",
        truncated=False,
    )
    readers.refresh_search()
    gate = AccessGate(
        setup_state=services.setup_state,
        authenticator=services.authenticator,
        guest_access=services.guest_access,
        delegated_credentials=services.delegated_credentials,
        runner=inline_runner,  # type: ignore[arg-type]
        public_origin=None,
    )
    search_app = create_search_app(make_search_dependencies(readers, inline_runner))
    app = create_app(mounts=[SubAppMount(SEARCH_PREFIX, search_app, guard=gate.guard_search_api)])
    return TestClient(app)


def set_guest(store: InMemoryAuthStore, access: GrantedSourceAccess, **changes: object) -> None:
    store.put_user(guest_record(source_access=access, **changes))


def listed_ids(client: TestClient) -> list[str]:
    response = client.get(SOURCES)
    assert response.status_code == 200
    return [item["source_id"] for item in response.json()["items"]]


def searched_query(readers: InMemoryReaders) -> Any:
    [body] = readers.documents.requested_bodies
    return body["query"]


@pytest.mark.parametrize(
    ("access", "expected_query"),
    [
        (AllSources(), {"match_all": {}}),
        (granted("docs"), {"bool": {"filter": [{"terms": {"source_id": ["docs"]}}]}}),
    ],
    ids=["all", "selected"],
)
def test_the_search_is_filtered_by_the_access_of_the_guest(
    client: TestClient,
    store: InMemoryAuthStore,
    readers: InMemoryReaders,
    access: GrantedSourceAccess,
    expected_query: dict[str, object],
) -> None:
    set_guest(store, access)
    script_search(readers, [], total=0)

    response = client.get(DOCUMENTS)

    assert (response.status_code, response.headers["x-loreley-guest"]) == (200, "1")
    assert searched_query(readers) == expected_query


@pytest.mark.parametrize("requested", [[], ["docs"], ["secret"]])
def test_an_empty_access_of_the_guest_is_zero_hits_without_a_query(
    client: TestClient,
    store: InMemoryAuthStore,
    readers: InMemoryReaders,
    requested: list[str],
) -> None:
    set_guest(store, granted())

    response = client.get(DOCUMENTS, params={"source_ids": requested})

    assert (response.status_code, response.json()["total"]) == (200, 0)
    assert response.json()["items"] == []
    assert readers.documents.requested_bodies == []
    assert listed_ids(client) == []
    assert client.get(DOCUMENT).status_code == 404


@pytest.mark.parametrize(
    ("access", "sources", "document_status"),
    [
        (AllSources(), ["docs", "secret"], 200),
        (granted("docs"), ["docs"], 404),
        (granted("secret"), ["secret"], 200),
    ],
    ids=["all", "other-source", "this-source"],
)
def test_the_sources_and_a_document_by_id_follow_the_access_of_the_guest(
    client: TestClient,
    store: InMemoryAuthStore,
    access: GrantedSourceAccess,
    sources: list[str],
    document_status: int,
) -> None:
    set_guest(store, access)

    assert listed_ids(client) == sources
    response = client.get(DOCUMENT)
    assert (response.status_code, response.headers["x-loreley-guest"]) == (document_status, "1")


def test_changes_of_the_guest_apply_to_the_next_request(
    client: TestClient, store: InMemoryAuthStore
) -> None:
    set_guest(store, AllSources())
    assert client.get(DOCUMENT).status_code == 200

    set_guest(store, granted("docs"))
    assert client.get(DOCUMENT).status_code == 404

    set_guest(store, AllSources(), enabled=False)
    assert client.get(DOCUMENT).status_code == 401


def test_a_failed_read_of_the_registrations_is_503_for_the_guest(
    client: TestClient, store: InMemoryAuthStore, readers: InMemoryReaders
) -> None:
    set_guest(store, granted("docs"))
    readers.behavior.inject(
        "sources.get_registrations", Failed("unavailable", "store", "ConnectionError")
    )

    response = client.get(DOCUMENTS)

    assert (response.status_code, response.json()["error"]["code"]) == (503, "unavailable")


def test_the_access_of_the_guest_is_not_added_to_a_signed_in_user(
    client: TestClient, store: InMemoryAuthStore
) -> None:
    set_guest(store, AllSources())
    record = new_user_record(
        Username("tanaka"),
        password_hash="hashed:password",
        role="user",
        source_access=granted("docs"),
        now=DEFAULT_NOW,
    )
    store.put_user(dataclasses.replace(record, password_change_required=False))
    token = generate_api_token()
    store.credentials[credential_id_of(token)] = CredentialRecord(
        kind=CredentialKind.API_TOKEN,
        username=Username("tanaka"),
        auth_version=record.auth_version,
        created_at=DEFAULT_NOW,
        expires_at=DEFAULT_NOW.replace(year=2100),
        token_id="id",
        name="cli",
    )
    headers = {"Authorization": f"Bearer {token}"}

    sources = client.get(SOURCES, headers=headers)
    document = client.get(DOCUMENT, headers=headers)

    assert [item["source_id"] for item in sources.json()["items"]] == ["docs"]
    assert (document.status_code, document.headers["x-loreley-guest"]) == (404, "0")


def test_the_access_behind_a_delegated_credential_applies_to_the_next_request(
    client: TestClient, store: InMemoryAuthStore, services: IdentityServices
) -> None:
    def put_user(access: GrantedSourceAccess) -> str:
        record = new_user_record(
            Username("tanaka"),
            password_hash="hashed:password",
            role="user",
            source_access=access,
            now=DEFAULT_NOW,
        )
        store.put_user(
            dataclasses.replace(record, password_change_required=False, auth_version="v")
        )
        return record.username

    username = put_user(AllSources())
    session_id = credential_id_of(generate_session_token())
    store.credentials[session_id] = CredentialRecord(
        kind=CredentialKind.SESSION,
        username=username,
        auth_version="v",
        created_at=DEFAULT_NOW,
        expires_at=DEFAULT_NOW.replace(year=2100),
    )
    token = services.delegated_credentials.issue(session_id).token
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get(DOCUMENT, headers=headers).status_code == 200

    put_user(granted("docs"))

    assert client.get(DOCUMENT, headers=headers).status_code == 404
    sources = client.get(SOURCES, headers=headers)
    assert [item["source_id"] for item in sources.json()["items"]] == ["docs"]


def test_the_access_of_the_guest_applies_to_a_credential_already_in_use(
    client: TestClient, store: InMemoryAuthStore, services: IdentityServices
) -> None:
    set_guest(store, AllSources())
    token = services.delegated_credentials.issue(None).token
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get(DOCUMENT, headers=headers).status_code == 200

    set_guest(store, granted("docs"))

    assert client.get(DOCUMENT, headers=headers).status_code == 404
