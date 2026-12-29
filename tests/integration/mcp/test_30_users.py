"""利用者ごとの閲覧範囲: 呼び出した利用者のトークンが、そのまま Search API に渡る。"""

from dataclasses import dataclass

import pytest

from support import McpUser, SyntheticData, SyntheticDocument, call_concurrently, error_text

# ほかのテストの合成文書に含まれない語。
QUERY = "カモノハシ"


@dataclass(frozen=True)
class Reader:
    user: McpUser
    source_id: str
    document_id: str


@pytest.fixture(scope="module")
def readers(synthetic_data: SyntheticData, user: McpUser) -> list[Reader]:
    """それぞれ自分のデータソースだけを読める利用者 2 人。"""
    readers = []
    for label in ("east", "west"):
        source_id = synthetic_data.create_source(label, description=label, connector_config={})
        document = SyntheticDocument(
            f"{label}.txt", f"{QUERY}の記録 {label}", f"{QUERY}の観察です。"
        )
        (document_id,) = synthetic_data.write_documents(source_id, [document])
        reader = synthetic_data.create_user(source_ids=[source_id])
        readers.append(Reader(reader, source_id, document_id))
    return readers


def test_concurrent_calls_of_two_users_do_not_mix(readers: list[Reader]) -> None:
    calls = [(reader, "search_documents", {"query": QUERY}) for reader in readers * 4]

    results = call_concurrently([(reader.user, name, args) for reader, name, args in calls])

    for (reader, _, _), timed in zip(calls, results, strict=True):
        assert timed.result.is_error is False, error_text(timed.result)
        items = timed.result.structured_content["items"]
        assert [item["source_id"] for item in items] == [reader.source_id]


def test_a_document_of_another_user_is_not_found(readers: list[Reader]) -> None:
    east, west = readers

    result = east.user.call_tool("get_document", {"document_id": west.document_id})

    assert result.is_error is True
    assert "The document was not found." in error_text(result)
