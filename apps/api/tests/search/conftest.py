"""search のテストの共有フィクスチャ(偽の Reader と `InlineRunner` で組み立てる)。"""

import pytest

from tests.fakes.in_memory_readers import InMemoryReaders


@pytest.fixture
def readers() -> InMemoryReaders:
    return InMemoryReaders()
