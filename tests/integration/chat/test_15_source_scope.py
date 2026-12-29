"""データソースの絞り込み。要求の `source_ids` の範囲の外の文書が、LLM にも出典にも出ないこと。"""

import json
from dataclasses import dataclass
from typing import Any

import pytest

from support import (
    ChatUser,
    SyntheticData,
    SyntheticDocument,
    done_data,
    stub_records,
    stub_records_since,
    tool_outputs,
)

# `conftest.py` の経費の文書と混ざらない語にする(ほかのテストの検索結果を変えないため)。
QUESTION = "ハシビロコウ"


@dataclass(frozen=True)
class ScopedDocument:
    source_id: str
    document_id: str
    document: SyntheticDocument


def write_scoped_document(
    synthetic_data: SyntheticData, label: str, document: SyntheticDocument
) -> ScopedDocument:
    source_id = synthetic_data.create_source(label)
    (document_id,) = synthetic_data.write_documents(source_id, [document])
    return ScopedDocument(source_id, document_id, document)


@pytest.fixture(scope="module")
def north(synthetic_data: SyntheticData) -> ScopedDocument:
    document = SyntheticDocument(
        "north.txt", "北館の飼育記録", "ハシビロコウの給餌は、北館では朝に行います。"
    )
    return write_scoped_document(synthetic_data, "north", document)


@pytest.fixture(scope="module")
def south(synthetic_data: SyntheticData) -> ScopedDocument:
    document = SyntheticDocument(
        "south.txt", "南館の飼育記録", "ハシビロコウの給餌は、南館では夕方に行います。"
    )
    return write_scoped_document(synthetic_data, "south", document)


def assert_never_sent_to_llm(document: ScopedDocument, records: list[dict[str, Any]]) -> None:
    sent_to_llm = json.dumps([record["body"] for record in records], ensure_ascii=False)
    hidden_values = (
        document.source_id,
        document.document.external_id,
        document.document.title,
        document.document.content,
    )
    for hidden in hidden_values:
        assert hidden not in sent_to_llm


def test_only_the_selected_source_is_searched_and_cited(
    north: ScopedDocument, south: ScopedDocument, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    events = user.ask(f"{QUESTION} [stub:read_all]", source_ids=[north.source_id])

    done = done_data(events)
    assert done["outcome"] == "answered"
    assert [citation["document_id"] for citation in done["citations"]] == [north.document_id]
    records = stub_records_since(num_previous_records)
    first_message = json.loads(records[0]["body"]["input"][0]["content"])
    assert first_message["selected_source_ids"] == [north.source_id]
    assert_never_sent_to_llm(south, records)


def test_every_selected_source_is_searched_and_cited(
    north: ScopedDocument, south: ScopedDocument, user: ChatUser
) -> None:
    events = user.ask(f"{QUESTION} [stub:read_all]", source_ids=[north.source_id, south.source_id])

    done = done_data(events)
    assert done["outcome"] == "answered"
    cited_ids = {citation["document_id"] for citation in done["citations"]}
    assert cited_ids == {north.document_id, south.document_id}


def test_an_unknown_source_finds_nothing_instead_of_searching_everything(
    north: ScopedDocument, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    events = user.ask(QUESTION, source_ids=["it-chat-unknown"])

    done = done_data(events)
    assert done["outcome"] == "not_found"
    assert done["citations"] == []
    assert_never_sent_to_llm(north, stub_records_since(num_previous_records))


def test_a_document_outside_the_selected_sources_is_not_read(
    north: ScopedDocument, south: ScopedDocument, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())
    # 出典の題名はクライアントが送った値がそのまま LLM に渡るので、実際の題名とは違う値にする。
    history = [
        {
            "question": "給餌はいつですか",
            "answer": "以前の回答です。",
            "citations": [{"document_id": south.document_id, "title": "前の出典"}],
        }
    ]

    events = user.ask("給餌の時刻 [stub:reread]", history=history, source_ids=[north.source_id])

    done = done_data(events)
    assert done["outcome"] == "no_citation"
    assert done["citations"] == []
    records = stub_records_since(num_previous_records)
    (tool_output,) = tool_outputs(records[-1])
    assert tool_output.startswith("This document is outside the sources selected by the user")
    assert_never_sent_to_llm(south, records)


@pytest.mark.parametrize(
    "source_ids",
    [[], None, ["-invalid"], ["wiki"] * 51],
    ids=["empty", "null", "bad_format", "too_many"],
)
def test_invalid_source_ids_are_rejected_before_calling_the_llm(
    source_ids: list[str] | None, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    response = user.post_answer(QUESTION, source_ids=source_ids)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"
    assert len(stub_records()) == num_previous_records
