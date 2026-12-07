"""search のテストの共有フィクスチャ(偽の Reader と `InlineRunner` で組み立てる)。"""

import pytest
from fastapi.testclient import TestClient

from loreley_api.search import create_search_app
from loreley_api.server import SubAppMount, create_app
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.search.factories import SEARCH_PREFIX, make_search_dependencies


@pytest.fixture
def readers() -> InMemoryReaders:
    return InMemoryReaders()


@pytest.fixture
def client(readers: InMemoryReaders, inline_runner: InlineRunner) -> TestClient:
    """外側のアプリにマウントした Search API(本番と同じ共通ハンドラ・`no-store`)。"""
    deps = make_search_dependencies(readers, inline_runner)
    return TestClient(create_app(mounts=[SubAppMount(SEARCH_PREFIX, create_search_app(deps))]))
