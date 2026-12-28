"""要求の `source_ids` で決まる範囲の強制(CAA 3.7)と、断ったときの判定(CAA 3.3)。"""

import json
import logging
from typing import Any

import pytest

from tests.support import (
    DOC_ID,
    OTHER_DOC_ID,
    FakeMcp,
    ScriptedLlm,
    answer_body,
    calls,
    document,
    function_call,
    outcomes_in_turn,
    read,
    run_answer,
    search,
    search_page,
    summary,
    text,
)

SCOPE = ["wiki", "hr-docs"]
SORTED_SCOPE = ["hr-docs", "wiki"]
SECRET_TITLE = "役員報酬の一覧"
SECRET_CONTENT = "社長の報酬は非公開です。"


def scoped_body(source_ids: list[str] = SCOPE) -> dict[str, Any]:
    return answer_body(source_ids=source_ids)


def outputs_of(body: dict[str, Any]) -> list[str]:
    return [item["output"] for item in body["input"] if item.get("type") == "function_call_output"]


def search_with(source_ids: Any, call_id: str = "call-1") -> bytes:
    arguments = {"query": "手当", "source_ids": source_ids}
    return calls(function_call("search_documents", arguments, call_id))


def secret_document(**overrides: Any) -> dict[str, Any]:
    values = {"source_id": "board", "title": SECRET_TITLE, "content": SECRET_CONTENT}
    return document(OTHER_DOC_ID, **values | overrides)


def source(source_id: str) -> dict[str, Any]:
    return {"source_id": source_id, "description": f"{source_id} の文書"}


@pytest.mark.parametrize(
    "arguments",
    [
        {"query": "手当"},
        {"query": "手当", "source_ids": None},
        {"query": "手当", "source_ids": []},
    ],
)
def test_a_search_without_source_ids_is_narrowed_to_the_whole_scope(
    arguments: dict[str, Any],
) -> None:
    llm = ScriptedLlm(calls(function_call("search_documents", arguments)), text("答え"))
    mcp = FakeMcp()

    run_answer(llm, mcp, body=scoped_body(["wiki", "hr-docs", "wiki"]))

    assert mcp.calls == [("search_documents", {"query": "手当", "source_ids": SORTED_SCOPE})]


@pytest.mark.parametrize(
    ("requested", "sent"),
    [
        (["wiki"], ["wiki"]),
        (["wiki", "board", "wiki"], ["wiki"]),
        (["wiki", "hr-docs", "board"], SORTED_SCOPE),
    ],
)
def test_a_search_keeps_only_the_requested_sources_in_the_scope(
    requested: list[str], sent: list[str]
) -> None:
    llm = ScriptedLlm(search_with(requested), text("答え"))
    mcp = FakeMcp()

    run_answer(llm, mcp, body=scoped_body())

    assert mcp.calls == [("search_documents", {"query": "手当", "source_ids": sent})]


@pytest.mark.parametrize(
    "requested",
    [["board"], "hr-docs", '["board"]', "", 1, False, {}, {"hr-docs": True}, ["wiki", 1], [None]],
)
def test_a_search_outside_the_scope_is_refused_without_calling_mcp(requested: Any) -> None:
    llm = ScriptedLlm(search_with(requested), text("答え"))
    mcp = FakeMcp()

    events = run_answer(llm, mcp, body=scoped_body())

    assert mcp.calls == []
    [output] = outputs_of(llm.bodies[1])
    assert output.startswith("The requested source_ids are outside")
    assert summary(events)[-1] == ("done", "no_citation")
    assert events[-1].incomplete is False
    assert events[-1].queries == []


@pytest.mark.parametrize("item", [{"source_id": "board"}, {}, {"source_id": None}])
def test_a_search_result_outside_the_scope_is_a_search_failure(
    item: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    page = search_page(DOC_ID)
    page["items"].append({"document_id": OTHER_DOC_ID, "title": SECRET_TITLE, **item})
    llm = ScriptedLlm(search("手当"), text("答え"))

    events = run_answer(llm, FakeMcp(search=lambda _: page), body=scoped_body())

    assert summary(events)[-1] == ("error", "search_failed")
    assert len(llm.requests) == 1
    assert "mcp failed" in caplog.text
    assert SECRET_TITLE not in caplog.text


@pytest.mark.parametrize(
    ("name", "result"),
    [
        ("search_documents", {"total": 1}),
        ("search_documents", {"items": {"source_id": "board"}}),
        ("list_sources", {"total": 1}),
        ("list_sources", {"items": ["board"]}),
    ],
)
def test_a_result_without_an_item_list_is_a_search_failure(
    name: str, result: dict[str, Any]
) -> None:
    llm = ScriptedLlm(calls(function_call(name, {"query": "a"})), text("答え"))
    mcp = FakeMcp(search=lambda _: result, sources=lambda _: result)

    events = run_answer(llm, mcp, body=scoped_body())

    assert summary(events)[-1] == ("error", "search_failed")
    assert len(llm.requests) == 1


def test_a_document_in_the_scope_is_read_and_cited() -> None:
    llm = ScriptedLlm(read(), text("月 5,000 円です[出典1]"))

    events = run_answer(llm, body=scoped_body())

    [output] = outputs_of(llm.bodies[1])
    assert json.loads(output) == document() | {"citation": "[出典1]"}
    assert [citation.document_id for citation in events[-1].citations] == [DOC_ID]


@pytest.mark.parametrize("source_id", ["board", None])
def test_a_document_outside_the_scope_never_reaches_the_llm_or_the_citations(
    source_id: str | None,
) -> None:
    llm = ScriptedLlm(read(OTHER_DOC_ID), text("読めません[出典1]"))
    mcp = FakeMcp(get=lambda _: secret_document(source_id=source_id))

    events = run_answer(llm, mcp, body=scoped_body())

    [output] = outputs_of(llm.bodies[1])
    assert output.startswith("This document is outside the sources selected")
    sent_to_llm = json.dumps(llm.bodies, ensure_ascii=False)
    for hidden in (SECRET_TITLE, SECRET_CONTENT, "/data/remote-work.md", "board"):
        assert hidden not in sent_to_llm
    assert summary(events)[-1] == ("done", "no_citation")
    assert events[-1].citations == []
    assert events[-1].incomplete is False


def test_the_source_list_is_narrowed_to_the_scope() -> None:
    page = {
        "items": [source("board"), source("wiki"), {"description": "ID なし"}],
        "total": 30,
        "offset": 0,
        "next_offset": 3,
        "size_limited": True,
    }
    llm = ScriptedLlm(calls(function_call("list_sources", {})), text("答え"))

    run_answer(llm, FakeMcp(sources=lambda _: page), body=scoped_body())

    [output] = outputs_of(llm.bodies[1])
    assert json.loads(output) == {
        "items": [source("wiki")],
        "offset": 0,
        "next_offset": 3,
        "size_limited": True,
    }


def test_a_refused_search_is_not_taken_as_nothing_found() -> None:
    llm = ScriptedLlm(search_with(["board"]), text("答え"))

    events = run_answer(llm, FakeMcp(search=lambda _: search_page()), body=scoped_body())

    assert summary(events)[-1] == ("done", "no_citation")


def test_an_empty_search_in_the_scope_is_not_found_even_after_a_refusal() -> None:
    llm = ScriptedLlm(search_with(["board"]), search("手当", "call-2"), text("ありません"))

    events = run_answer(llm, FakeMcp(search=lambda _: search_page()), body=scoped_body())

    assert summary(events)[-1] == ("done", "not_found")
    assert events[-1].queries == ["手当"]
    assert events[-1].incomplete is False


def test_a_refused_read_is_not_taken_as_a_found_document() -> None:
    llm = ScriptedLlm(search("手当"), read(OTHER_DOC_ID, "call-2"), text("ありません"))
    mcp = FakeMcp(search=lambda _: search_page(), get=lambda _: secret_document())

    events = run_answer(llm, mcp, body=scoped_body())

    assert summary(events)[-1] == ("done", "not_found")


def test_a_failed_search_recovers_when_the_same_arguments_are_sent_again() -> None:
    llm = ScriptedLlm(search("手当"), search_with(["wiki", "hr-docs"], "call-2"), text("答え"))
    mcp = FakeMcp(search=outcomes_in_turn(None, search_page(DOC_ID)))

    events = run_answer(llm, mcp, body=scoped_body())

    assert summary(events)[-1] == ("done", "no_citation")
    assert events[-1].incomplete is False


def test_a_failed_read_recovers_when_the_retry_is_refused() -> None:
    llm = ScriptedLlm(read(OTHER_DOC_ID), read(OTHER_DOC_ID, "call-2"), text("答え"))
    mcp = FakeMcp(get=outcomes_in_turn(None, secret_document()))

    events = run_answer(llm, mcp, body=scoped_body())

    assert summary(events)[-1] == ("done", "no_citation")
    assert events[-1].incomplete is False


def test_refused_calls_are_counted_as_tool_failures_in_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    llm = ScriptedLlm(search_with(["board"]), read(OTHER_DOC_ID, "call-2"), text("答え"))
    caplog.set_level(logging.INFO, "loreley_chat.answer")

    run_answer(llm, FakeMcp(get=lambda _: secret_document()), body=scoped_body())

    assert "tool_failures={'search_documents': 1, 'get_document': 1}" in caplog.text
    assert "board" not in caplog.text
    assert "wiki" not in caplog.text


def test_the_selected_sources_are_told_to_the_llm() -> None:
    llm = ScriptedLlm(text("答え"))

    run_answer(llm, body=scoped_body(["wiki", "hr-docs", "wiki"]))

    [message] = llm.bodies[0]["input"]
    assert json.loads(message["content"])["selected_source_ids"] == SORTED_SCOPE
    assert "selected_source_ids" in llm.bodies[0]["instructions"]


def test_without_source_ids_nothing_is_narrowed() -> None:
    page = {"items": [source("board")], "total": 1}
    llm = ScriptedLlm(
        search_with(["board"]),
        calls(function_call("list_sources", {}, "call-2")),
        read(OTHER_DOC_ID, "call-3"),
        text("答え[出典1]"),
    )
    mcp = FakeMcp(
        search=lambda _: search_page(OTHER_DOC_ID, source_id="board"),
        get=lambda _: secret_document(),
        sources=lambda _: page,
    )

    events = run_answer(llm, mcp)

    assert mcp.calls[0] == ("search_documents", {"query": "手当", "source_ids": ["board"]})
    assert [json.loads(output) for output in outputs_of(llm.bodies[3])] == [
        search_page(OTHER_DOC_ID, source_id="board"),
        page,
        secret_document() | {"citation": "[出典1]"},
    ]
    assert "selected_source_ids" not in json.loads(llm.bodies[0]["input"][0]["content"])
    assert [citation.source_id for citation in events[-1].citations] == ["board"]
