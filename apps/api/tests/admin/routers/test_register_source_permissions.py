"""EP-03 の前処理: 未登録か削除中の ID を登録する前に、その ID の閲覧権限を利用者から取り除く。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.common.access import Role, SelectedSources
from loreley_api.common.identifiers import Username
from loreley_api.common.results import Failed
from loreley_api.identity.users import new_user_record
from tests.admin.factories import ADMIN_PREFIX
from tests.admin.write_requests import register_body
from tests.fakes.clock import DEFAULT_NOW
from tests.fakes.fake_crawler_client import FakeCrawlerClient
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.in_memory_readers import InMemoryReaders


@pytest.fixture(autouse=True)
def user_with_a_permission_left(auth_store: InMemoryAuthStore) -> None:
    auth_store.put_user(
        new_user_record(
            Username("tanaka"),
            password_hash="hashed:stored-password",
            role=Role.USER,
            source_access=SelectedSources(frozenset({"docs-share", "other"})),
            now=DEFAULT_NOW,
        )
    )


def permitted_sources(store: InMemoryAuthStore) -> set[str]:
    source_access = store.users[Username("tanaka")].record.source_access
    assert isinstance(source_access, SelectedSources)
    return set(source_access.source_ids)


def register(client: TestClient) -> Any:
    return client.post(f"{ADMIN_PREFIX}/sources", json=register_body())


def test_registering_a_new_source_removes_the_permissions_left_on_its_id(
    client: TestClient, auth_store: InMemoryAuthStore, crawler: FakeCrawlerClient
) -> None:
    register(client)

    assert permitted_sources(auth_store) == {"other"}
    assert [request.operation for request in crawler.requests] == ["register_source"]


def test_registering_an_existing_source_keeps_the_permissions(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    readers: InMemoryReaders,
    crawler: FakeCrawlerClient,
) -> None:
    readers.put_source("docs-share")

    register(client)

    assert permitted_sources(auth_store) == {"docs-share", "other"}
    assert auth_store.calls == []
    assert [request.operation for request in crawler.requests] == ["register_source"]


def test_registering_a_source_that_is_being_deleted_removes_the_permissions(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    readers: InMemoryReaders,
    crawler: FakeCrawlerClient,
) -> None:
    readers.put_source("docs-share", status="deleting")

    register(client)

    assert permitted_sources(auth_store) == {"other"}
    assert [request.operation for request in crawler.requests] == ["register_source"]


def test_an_invalid_registration_changes_no_permission(
    client: TestClient, auth_store: InMemoryAuthStore
) -> None:
    client.post(f"{ADMIN_PREFIX}/sources", json=register_body(ttl_days=-1))

    assert auth_store.calls == []


@pytest.mark.parametrize("operation", ["refresh_users", "list_users", "update_user"])
def test_a_failure_to_remove_the_permissions_is_503_and_nothing_is_relayed(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    crawler: FakeCrawlerClient,
    operation: str,
) -> None:
    auth_store.failing.add(operation)

    response = register(client)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "unavailable"
    assert crawler.requests == []


def test_a_failure_to_read_the_source_is_503_and_nothing_is_relayed(
    client: TestClient,
    auth_store: InMemoryAuthStore,
    readers: InMemoryReaders,
    crawler: FakeCrawlerClient,
) -> None:
    readers.fail_document(
        "sources.get", "docs-share", Failed("unavailable", "store", "ConnectionError")
    )

    response = register(client)

    assert response.status_code == 503
    assert auth_store.calls == []
    assert crawler.requests == []
