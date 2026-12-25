"""出典の番号付けと、印の抽出(CAA 3.5、CA 3.3)。"""

import json

import pytest

from loreley_chat.citations import CitationRegistry
from tests.support import (
    DOC_ID,
    OTHER_DOC_ID,
    FakeMcp,
    ScriptedLlm,
    document,
    read,
    run_answer,
    search,
    text,
)


def test_a_document_keeps_its_number_and_a_document_without_content_gets_none() -> None:
    registry = CitationRegistry()

    assert registry.register(document(DOC_ID, content=None)) is None
    assert registry.register(document(DOC_ID, content="")) is None
    assert registry.register(document(DOC_ID)) == "[出典1]"
    assert registry.register(document(OTHER_DOC_ID)) == "[出典2]"
    assert registry.register(document(DOC_ID, content="続き")) == "[出典1]"


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("[出典2] と [出典1] と [出典2]", [1, 2]),
        ("`[出典2]`", [2]),
        ("[出典3] [出典0] [出典01]", []),
        ("[出典１] 【出典1】 [出典 1] [出典1, 2] [1]", []),
        ("[出典" + "9" * 5000 + "]", []),
    ],
)
def test_only_known_markers_become_citations(answer: str, expected: list[int]) -> None:
    registry = CitationRegistry()
    registry.register(document(DOC_ID))
    registry.register(document(OTHER_DOC_ID))

    assert [citation.number for citation in registry.cited_in(answer)] == expected


def test_the_llm_receives_the_marker_with_the_document() -> None:
    llm = ScriptedLlm(read(DOC_ID), read(OTHER_DOC_ID), read(DOC_ID), text("答え[出典2]"))

    events = run_answer(llm)

    outputs = [
        json.loads(item["output"])
        for item in llm.bodies[-1]["input"]
        if item.get("type") == "function_call_output"
    ]
    assert [output["citation"] for output in outputs] == ["[出典1]", "[出典2]", "[出典1]"]
    assert outputs[0] == document(DOC_ID) | {"citation": "[出典1]"}
    assert [(c.number, c.document_id) for c in events[-1].citations] == [(2, OTHER_DOC_ID)]


def test_a_document_that_only_appeared_in_the_search_is_not_cited() -> None:
    llm = ScriptedLlm(search("a"), text("答え[出典1]"))

    events = run_answer(llm, FakeMcp())

    assert (events[-1].outcome, events[-1].citations) == ("no_citation", [])
