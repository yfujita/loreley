"""結合テストの共通フィクスチャ。

前提: compose で `opensearch`・`opensearch-init`・`api`・`mcp` が起動済みであること
(`scripts/run-mcp-integration-test.sh` が起動・停止を担当する。ここでは起動しない)。
"""

from collections.abc import Iterator
from dataclasses import dataclass

import httpx2
import pytest

from support import MCP_URL, McpUser, SyntheticData, SyntheticDocument

# MCP の応答に出てはいけない、データソースの接続設定の目印。
CONNECTION_SETTING_MARKER = "CONNECTION-SETTING-SENTINEL"
SOURCE_DESCRIPTION = "結合テスト用の社内手引き"


@dataclass(frozen=True)
class Corpus:
    source_id: str
    expense_id: str
    leave_id: str
    long_id: str
    long_content: str
    num_documents: int


@pytest.fixture(scope="session", autouse=True)
def stack_is_up() -> None:
    try:
        response = httpx2.get(f"{MCP_URL}/healthz", timeout=5.0, trust_env=False)
        response.raise_for_status()
    except httpx2.HTTPError as error:
        pytest.exit(
            f"mcp に接続できません ({MCP_URL}): {error!r}\n"
            "scripts/run-mcp-integration-test.sh で実行してください。",
            returncode=2,
        )


@pytest.fixture(scope="session")
def synthetic_data() -> Iterator[SyntheticData]:
    data = SyntheticData()
    try:
        yield data
    finally:
        data.cleanup()


@pytest.fixture(scope="session")
def user(synthetic_data: SyntheticData) -> McpUser:
    """閲覧範囲が全部の利用者。`api` が使える状態になるまで待ってから返す。"""
    user = synthetic_data.create_user()
    user.wait_until_ready()
    return user


@pytest.fixture(scope="session")
def corpus(synthetic_data: SyntheticData) -> Corpus:
    source_id = synthetic_data.create_source(
        "docs",
        description=SOURCE_DESCRIPTION,
        connector_config={"root": f"/data/{CONNECTION_SETTING_MARKER}"},
    )
    # 既定の取得範囲(10,000)を 2 回超える長さ。改行と、基本多言語面の外の文字を含める。
    long_content = "".join(f"{number:05d} 行目の手順の説明です。😀\n" for number in range(1200))
    documents = [
        SyntheticDocument(
            "expense.txt",
            "経費精算の手引き",
            "経費の精算は、月末までに申請します。領収書を添付してください。",
        ),
        SyntheticDocument("leave.txt", "休暇の申請", "有給休暇は、前日までに上長へ申請します。"),
        SyntheticDocument("long.txt", "長い手順書", long_content),
    ]
    expense_id, leave_id, long_id = synthetic_data.write_documents(source_id, documents)
    return Corpus(
        source_id=source_id,
        expense_id=expense_id,
        leave_id=leave_id,
        long_id=long_id,
        long_content=long_content,
        num_documents=len(documents),
    )
