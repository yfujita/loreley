"""同じ `source_id` を登録し直したとき、削除前の閲覧権限が効かないこと(認証・認可の設計書 3.3)。

Admin API(利用者の管理とデータソースの登録)と Search API を、同じ保存先の偽物の上で動かす。
Crawler の削除・登録は、保存先を直接書き換えて再現する(`registration_id` を付けるのは Crawler)。
"""

from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from loreley_api.admin import create_admin_app
from loreley_api.common.identifiers import Username
from loreley_api.identity.authentication import principal_of
from loreley_api.search import create_search_app
from loreley_api.server import SubAppMount, create_app
from tests.admin.factories import ADMIN_PREFIX, make_admin_dependencies
from tests.admin.write_requests import register_body
from tests.fakes.clock import FixedClock
from tests.fakes.fake_crawler_client import FakeCrawlerClient
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.fakes.principals import PrincipalLayer
from tests.search.factories import SEARCH_PREFIX, make_search_dependencies

SOURCE_ID = "docs-share"
USERS = f"{ADMIN_PREFIX}/users"


@dataclass
class Services:
    readers: InMemoryReaders
    auth_store: InMemoryAuthStore
    crawler: FakeCrawlerClient
    runner: InlineRunner
    admin: TestClient

    def crawler_registers(self, registration_id: str) -> None:
        self.readers.put_source(
            SOURCE_ID, connector_type="file_system", registration_id=registration_id
        )
        self.readers.refresh_search()

    def grant(self) -> None:
        """`tanaka` に `SOURCE_ID` の閲覧権限を付けて登録する(EP-17)。"""
        body = {
            "username": "tanaka",
            "password": "temporary-password",
            "role": "user",
            "source_access": {"mode": "selected", "source_ids": [SOURCE_ID]},
        }
        assert self.admin.post(USERS, json=body).status_code == 201

    def admin_view_of_permissions(self) -> list[str]:
        return self.admin.get(f"{USERS}/tanaka").json()["source_access"]["source_ids"]

    def sources_visible_to_the_user(self) -> list[str]:
        app = create_app(
            mounts=[
                SubAppMount(
                    SEARCH_PREFIX,
                    create_search_app(make_search_dependencies(self.readers, self.runner)),
                    guard=None,
                )
            ]
        )
        principal = principal_of(self.auth_store.users[Username("tanaka")].record)
        response = TestClient(PrincipalLayer(app, principal)).get(f"{SEARCH_PREFIX}/sources")
        return [item["source_id"] for item in response.json()["items"]]


@pytest.fixture
def services(fixed_clock: FixedClock, inline_runner: InlineRunner) -> Services:
    readers = InMemoryReaders()
    auth_store = InMemoryAuthStore()
    crawler = FakeCrawlerClient()
    deps = make_admin_dependencies(
        readers, fixed_clock, inline_runner, crawler=crawler, auth_store=auth_store
    )
    admin_app = create_admin_app(deps)
    admin_app.add_middleware(PrincipalLayer)
    admin = TestClient(create_app(mounts=[SubAppMount(ADMIN_PREFIX, admin_app, guard=None)]))
    return Services(readers, auth_store, crawler, inline_runner, admin)


def test_a_deletion_that_completes_while_a_registration_is_being_relayed_revives_nothing(
    services: Services,
) -> None:
    services.crawler_registers("first")
    services.grant()
    assert services.sources_visible_to_the_user() == [SOURCE_ID]

    # API が中継を始める時点では登録済みで、Crawler が受け取る前に削除が終わり、新規の登録になる。
    def delete_and_register_again() -> None:
        services.readers.remove_source(SOURCE_ID)
        services.crawler_registers("second")

    services.crawler.behavior.before("register_source", delete_and_register_again)

    response = services.admin.post(f"{ADMIN_PREFIX}/sources", json=register_body())

    assert response.status_code == 201
    assert services.sources_visible_to_the_user() == []
    assert services.admin_view_of_permissions() == []


def test_a_permission_granted_while_the_source_is_being_deleted_is_not_carried_over(
    services: Services,
) -> None:
    services.readers.put_source(SOURCE_ID, status="deleting", registration_id="first")
    services.grant()

    services.readers.remove_source(SOURCE_ID)
    services.crawler_registers("second")

    assert services.sources_visible_to_the_user() == []
    assert services.admin_view_of_permissions() == []


def test_saving_again_after_the_registration_grants_the_new_source(services: Services) -> None:
    services.crawler_registers("first")
    services.grant()
    services.crawler_registers("second")
    user = services.admin.get(f"{USERS}/tanaka").json()

    body = {
        "role": "user",
        "enabled": True,
        "source_access": {"mode": "selected", "source_ids": [SOURCE_ID]},
        "version": user["version"],
    }
    response = services.admin.put(f"{USERS}/tanaka", json=body)

    assert response.json()["source_access"]["source_ids"] == [SOURCE_ID]
    assert services.sources_visible_to_the_user() == [SOURCE_ID]
