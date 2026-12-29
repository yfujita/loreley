"""結合テストの共通フィクスチャ。

前提: compose で `opensearch`・`opensearch-init`・`api`・`mcp`・`chat`・`web`・`llm-stub` が
起動済みであること
(`scripts/run-chat-integration-test.sh` が起動・停止を担当する。ここでは起動しない)。
"""

import os
import time
from collections.abc import Iterator
from dataclasses import dataclass

import httpx2
import pytest

from support import (
    ALLOW_COMPOSE_CONTROL_ENV,
    LLM_HOST,
    LLM_MODEL,
    LLM_STUB_URL,
    WEB_URL,
    ChatUser,
    SyntheticData,
    SyntheticDocument,
    wait_until,
)

# `mcp` の回数の制限(毎秒 2 回・連続 10 回。MA 4.3)に当たらないための、テストの間の待ち。
PAUSE_BETWEEN_TESTS_SECONDS = 1.5
# `api` の起動直後は、初期セットアップが終わるまで 503 になる(認証設計 8.1)。
SETUP_TIMEOUT_SECONDS = 30.0

requires_compose_control = pytest.mark.skipif(
    os.environ.get(ALLOW_COMPOSE_CONTROL_ENV) != "1",
    reason=f"{ALLOW_COMPOSE_CONTROL_ENV}=1 でないため、コンテナの停止・作り直しは行わない",
)


@dataclass(frozen=True)
class Corpus:
    source_id: str
    expense_id: str


@pytest.fixture(scope="session")
def synthetic_data() -> Iterator[SyntheticData]:
    data = SyntheticData()
    try:
        yield data
    finally:
        data.cleanup()


@pytest.fixture(scope="session")
def user(synthetic_data: SyntheticData) -> ChatUser:
    """閲覧範囲が全部の利用者。"""
    return synthetic_data.create_user()


@pytest.fixture(scope="session", autouse=True)
def stack_is_up(user: ChatUser) -> None:
    def is_ready() -> bool:
        return user.fetch_status().status_code == 200

    try:
        httpx2.get(f"{LLM_STUB_URL}/healthz", trust_env=False).raise_for_status()
        wait_until(is_ready, "CEP-02 が 200 に", SETUP_TIMEOUT_SECONDS)
    except (httpx2.HTTPError, AssertionError) as error:
        pytest.exit(
            f"スタックに接続できません ({WEB_URL}): {error!r}\n"
            "scripts/run-chat-integration-test.sh で実行してください。",
            returncode=2,
        )
    # 実の LLM につながった `chat` に質問を送らないための確認。
    status = user.fetch_status()
    expected = {"enabled": True, "llm_host": LLM_HOST, "llm_model": LLM_MODEL}
    if status.json() != expected:
        pytest.exit(f"chat の接続先がスタブではありません: {status.json()}", returncode=2)


@pytest.fixture(autouse=True)
def pause_for_the_mcp_rate_limit() -> None:
    time.sleep(PAUSE_BETWEEN_TESTS_SECONDS)


@pytest.fixture(scope="session")
def corpus(synthetic_data: SyntheticData) -> Corpus:
    source_id = synthetic_data.create_source("docs")
    document = SyntheticDocument(
        "expense.txt",
        "経費精算の手引き",
        "経費の精算は、月末までに申請します。領収書を添付してください。",
    )
    (expense_id,) = synthetic_data.write_documents(source_id, [document])
    return Corpus(source_id=source_id, expense_id=expense_id)
