"""admin のテストの共有フィクスチャ(偽の Reader・固定時計・`InlineRunner` で組み立てる)。"""

import pytest
from fastapi.testclient import TestClient

from loreley_api.admin import create_admin_app
from loreley_api.server import SubAppMount, create_app
from tests.admin.factories import ADMIN_PREFIX, make_admin_dependencies
from tests.fakes.clock import FixedClock
from tests.fakes.fake_crawler_client import FakeCrawlerClient
from tests.fakes.fake_request_relay import FakeRequestRelay
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.fakes.principals import PrincipalLayer


@pytest.fixture
def readers() -> InMemoryReaders:
    return InMemoryReaders()


@pytest.fixture
def crawler() -> FakeCrawlerClient:
    return FakeCrawlerClient()


@pytest.fixture
def request_relay() -> FakeRequestRelay:
    return FakeRequestRelay()


@pytest.fixture
def auth_store() -> InMemoryAuthStore:
    return InMemoryAuthStore()


@pytest.fixture
def client(
    readers: InMemoryReaders,
    crawler: FakeCrawlerClient,
    request_relay: FakeRequestRelay,
    fixed_clock: FixedClock,
    inline_runner: InlineRunner,
    auth_store: InMemoryAuthStore,
) -> TestClient:
    """外側のアプリにマウントした Admin API(本番と同じ共通ハンドラ・`no-store`)。

    guard の代わりに、`admin` の `Principal` を置く。
    """
    deps = make_admin_dependencies(
        readers,
        fixed_clock,
        inline_runner,
        crawler=crawler,
        request_relay=request_relay,
        auth_store=auth_store,
    )
    admin_app = create_admin_app(deps)
    admin_app.add_middleware(PrincipalLayer)
    return TestClient(create_app(mounts=[SubAppMount(ADMIN_PREFIX, admin_app, guard=None)]))
