"""繰り返しと終了、LLM への入力、途中の文、呼び出し回数の上限(CAA 3.1・3.4・3.6)。"""

import json
from typing import Any

import pytest

from loreley_chat import prompt
from loreley_chat.llm import LlmConnection
from tests.support import (
    DOC_ID,
    OTHER_DOC_ID,
    FakeMcp,
    ScriptedLlm,
    UnreachableMcp,
    answer_body,
    answer_text,
    calls,
    completed,
    delta,
    function_call,
    item_added,
    item_done,
    read,
    run_answer,
    search,
    search_page,
    summary,
    text,
    tool_error,
)

COMMENTARY = {"type": "message", "role": "assistant", "phase": "commentary", "content": []}


def outputs_of(body: dict[str, Any]) -> list[str]:
    return [item["output"] for item in body["input"] if item.get("type") == "function_call_output"]


def test_search_then_read_then_answer_with_a_citation() -> None:
    llm = ScriptedLlm(search("手当"), read(), text("月 5,000 円です", "[出典1]。"))
    mcp = FakeMcp()

    events = run_answer(llm, mcp)

    assert summary(events) == [
        ("status", "thinking"),
        ("status", "searching"),
        ("status", "thinking"),
        ("status", "reading"),
        ("status", "thinking"),
        ("delta", "月 5,000 円です"),
        ("delta", "[出典1]。"),
        ("done", "answered"),
    ]
    done = events[-1]
    assert done.queries == ["手当"]
    assert done.incomplete is False
    assert [(c.number, c.document_id, c.title, c.path) for c in done.citations] == [
        (1, DOC_ID, "在宅勤務規程", "/data/remote-work.md")
    ]
    assert [name for name, _ in mcp.calls] == ["search_documents", "get_document"]
    assert mcp.num_sessions == 1


def test_every_request_has_the_fixed_fields_and_only_the_three_tools() -> None:
    llm = ScriptedLlm(search("a"), text("答え"))

    run_answer(
        llm,
        FakeMcp(tool_names=("search_documents", "get_document", "list_sources", "another_tool")),
    )

    for body in llm.bodies:
        assert body["stream"] is True
        assert body["store"] is False
        assert body["parallel_tool_calls"] is False
        assert body["instructions"] == prompt.INSTRUCTIONS
        assert [tool["name"] for tool in body["tools"]] == [
            "search_documents",
            "get_document",
            "list_sources",
        ]
        assert all(tool["strict"] is False and tool["type"] == "function" for tool in body["tools"])
        assert body["tools"][0]["description"] == "search_documents description"
        assert "query" in body["tools"][0]["parameters"]["properties"]
        for absent in (
            "reasoning",
            "tool_choice",
            "previous_response_id",
            "max_output_tokens",
            "temperature",
            "truncation",
            "include",
        ):
            assert absent not in body
    assert str(llm.requests[0].url) == "http://llm.invalid/v1/responses"


def test_the_reasoning_effort_is_sent_when_configured() -> None:
    llm = ScriptedLlm(text("答え"))
    connection = LlmConnection("http://llm.invalid/v1", "", "m", "low")

    run_answer(llm, llm_connection=connection)

    assert llm.bodies[0]["reasoning"] == {"effort": "low"}
    assert "authorization" not in llm.requests[0].headers


def test_a_missing_tool_is_a_search_failure() -> None:
    llm = ScriptedLlm(text("答え"))

    events = run_answer(llm, FakeMcp(tool_names=("search_documents",)))

    assert summary(events) == [("error", "search_failed")]
    assert llm.requests == []


def test_output_items_are_sent_back_unchanged_and_in_order() -> None:
    reasoning = {"type": "reasoning", "id": "rs_1", "encrypted_content": "opaque", "extra": [1]}
    unknown = {"type": "brand_new_item", "nested": {"a": None, "日本語": "値"}}
    first = function_call("search_documents", {"query": "a"}, "c1") | {"status": "completed"}
    second = function_call("list_sources", {}, "c2")
    llm = ScriptedLlm(calls(reasoning, unknown, first), calls(second), text("答え"))

    run_answer(llm)

    sent = llm.bodies[1]["input"]
    assert sent[1:4] == [reasoning, unknown, first]
    assert (sent[4]["type"], sent[4]["call_id"]) == ("function_call_output", "c1")
    assert llm.bodies[2]["input"][: len(sent)] == sent
    assert llm.bodies[2]["input"][len(sent)] == second


def test_several_calls_in_one_response_run_one_by_one_in_order() -> None:
    llm = ScriptedLlm(
        calls(
            function_call("search_documents", {"query": "a"}, "c1"),
            function_call("get_document", {"document_id": DOC_ID}, "c2"),
        ),
        text("答え[出典1]"),
    )
    mcp = FakeMcp()

    events = run_answer(llm, mcp)

    assert [name for name, _ in mcp.calls] == ["search_documents", "get_document"]
    assert [item["call_id"] for item in llm.bodies[1]["input"][3:]] == ["c1", "c2"]
    assert summary(events)[-1] == ("done", "answered")


def test_the_history_is_sent_as_one_user_message_without_markers() -> None:
    history = [
        {
            "question": "手当は?",
            "answer": "5,000 円です[出典1][出典2]。",
            "citations": [{"document_id": DOC_ID, "title": "規程"}],
        },
        {"question": "次の質問", "answer": "", "citations": []},
    ]
    llm = ScriptedLlm(text("答え"))

    run_answer(llm, body=answer_body("それはいつから?", history=history))

    [message] = llm.bodies[0]["input"]
    assert message["role"] == "user"
    assert json.loads(message["content"]) == {
        "history": [history[0] | {"answer": "5,000 円です。"}, history[1]],
        "question": "それはいつから?",
    }


def test_text_is_held_back_until_a_document_is_found() -> None:
    llm = ScriptedLlm(
        delta("調べます") + search("a"),
        delta("読みます", 0) + read(),
        text("答え[出典1]"),
    )

    events = run_answer(llm)

    deltas = [value for name, value in summary(events) if name == "delta"]
    # 1 回目は文書が見つかる前なので送らない。2 回目は送るが、続く `status` が取り消す。
    assert deltas == ["読みます", "答え[出典1]"]
    assert answer_text(events) == "答え[出典1]"


def test_an_answer_without_any_search_is_sent_at_once() -> None:
    events = run_answer(ScriptedLlm(text("こん", "にちは")))

    assert summary(events) == [
        ("status", "thinking"),
        ("delta", "こんにちは"),
        ("done", "no_citation"),
    ]


def test_the_text_is_not_sent_when_nothing_was_found() -> None:
    llm = ScriptedLlm(search("a"), text("おそらくこうです"))

    events = run_answer(llm, FakeMcp(search=lambda _: search_page()))

    assert [name for name, _ in summary(events)] == ["status", "status", "status", "done"]
    assert events[-1].outcome == "not_found"
    assert events[-1].queries == ["a"]


def test_several_messages_are_joined() -> None:
    llm = ScriptedLlm(search("a"), delta("前半。", 0) + delta("後半。", 1) + completed())

    events = run_answer(llm)

    assert answer_text(events) == "前半。後半。"


def test_commentary_known_from_the_start_is_never_sent() -> None:
    llm = ScriptedLlm(
        search("a"),
        item_added(COMMENTARY, 0) + delta("考え中", 0) + delta("答え", 1) + completed(),
    )

    events = run_answer(llm)

    assert [value for name, value in summary(events) if name == "delta"] == ["答え"]


def test_commentary_found_after_it_was_sent_is_withdrawn_by_a_status() -> None:
    llm = ScriptedLlm(
        search("a"),
        delta("回答の前半", 1)
        + delta("途中の説明", 0)
        + item_done(COMMENTARY, 0)
        + delta("と後半", 1)
        + completed(),
    )

    events = run_answer(llm)

    assert summary(events)[-6:] == [
        ("delta", "回答の前半"),
        ("delta", "途中の説明"),
        ("status", "thinking"),
        ("delta", "回答の前半"),
        ("delta", "と後半"),
        ("done", "no_citation"),
    ]
    assert answer_text(events) == "回答の前半と後半"


def test_a_response_with_only_commentary_is_invalid() -> None:
    llm = ScriptedLlm(item_added(COMMENTARY) + delta("考え中") + completed())

    events = run_answer(llm)

    assert summary(events)[-1] == ("error", "llm_invalid_response")


def test_unknown_events_are_ignored() -> None:
    llm = ScriptedLlm(
        b'event: response.brand_new\ndata: {"type": "response.brand_new", "x": 1}\n\n'
        + b": comment\n\n"
        + text("答え")
        + b"data: not json\n\n"
    )

    events = run_answer(llm)

    assert answer_text(events) == "答え"
    assert summary(events)[-1] == ("done", "no_citation")


def test_the_last_call_forbids_tools_and_marks_the_answer_incomplete() -> None:
    llm = ScriptedLlm(search("a"), read(), text("分かる範囲の答え[出典1]"))

    events = run_answer(llm, max_llm_calls=3)

    assert ["tool_choice" in body for body in llm.bodies] == [False, False, True]
    last = llm.bodies[-1]
    assert last["tool_choice"] == "none"
    assert last["tools"] == llm.bodies[0]["tools"]
    assert last["input"][-1] == {"role": "developer", "content": prompt.FINAL_CALL_MESSAGE}
    assert not any(item.get("role") == "developer" for item in llm.bodies[1]["input"])
    assert summary(events)[-1] == ("done", "answered")
    assert events[-1].incomplete is True


def test_a_tool_call_in_the_last_response_is_not_run() -> None:
    llm = ScriptedLlm(search("a"))
    mcp = FakeMcp()

    events = run_answer(llm, mcp, max_llm_calls=3)

    assert summary(events)[-1] == ("error", "llm_call_limit")
    assert len(llm.requests) == 3
    assert len(mcp.calls) == 2


@pytest.mark.parametrize(
    ("item", "expected_output"),
    [
        (function_call("search_documents", "not json"), "Invalid arguments"),
        (function_call("search_documents", "[1]"), "Invalid arguments"),
        (function_call("search_documents", "[" * 100_000), "Invalid arguments"),
        (function_call("search_documents", '{"query": NaN}'), "Invalid arguments"),
        (function_call("search_documents", '{"query": "a", "limit": Infinity}'), "Invalid"),
        (function_call("search_documents", '{"query": "a", "limit": -Infinity}'), "Invalid"),
        (function_call("search_documents", '{"query": "a", "limit": 1e400}'), "Invalid"),
        (function_call("search_documents", '{"query": "\\ud800"}'), "Invalid arguments"),
        (function_call("delete_all", {}), "Unknown tool"),
    ],
)
def test_an_unsendable_call_is_answered_without_calling_mcp(
    item: dict[str, Any], expected_output: str
) -> None:
    llm = ScriptedLlm(calls(item), text("答え"))
    mcp = FakeMcp()

    events = run_answer(llm, mcp)

    assert mcp.calls == []
    [output] = outputs_of(llm.bodies[1])
    assert output.startswith(expected_output)
    assert len(llm.requests) == 2
    assert [value for name, value in summary(events) if name == "status"] == ["thinking"] * 2


def test_the_tool_result_and_the_tool_error_are_passed_to_the_llm() -> None:
    llm = ScriptedLlm(search("a"), read(OTHER_DOC_ID), text("答え"))

    run_answer(llm, FakeMcp(get=tool_error))

    found, error = outputs_of(llm.bodies[2])
    assert json.loads(found) == search_page(DOC_ID)
    assert "could not complete the request" in error


def test_an_mcp_failure_before_the_first_call_does_not_call_the_llm() -> None:
    llm = ScriptedLlm(text("答え"))

    events = run_answer(llm, UnreachableMcp())

    assert summary(events) == [("error", "search_failed")]
    assert llm.requests == []


def test_the_text_is_sent_live_after_a_document_is_read_without_a_search() -> None:
    events = run_answer(ScriptedLlm(read(), text("前半", "後半[出典1]")))

    assert [value for name, value in summary(events) if name == "delta"] == ["前半", "後半[出典1]"]


def test_reading_a_document_after_an_empty_search_is_not_reported_as_not_found() -> None:
    llm = ScriptedLlm(search("a"), read(), text("出典を示さない答え"))

    events = run_answer(llm, FakeMcp(search=lambda _: search_page()))

    assert answer_text(events) == "出典を示さない答え"
    assert summary(events)[-1] == ("done", "no_citation")


def test_an_unexpected_error_is_reported_as_internal_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*_: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(prompt, "final_call_message", explode)

    events = run_answer(ScriptedLlm(search("a")), max_llm_calls=3)

    assert summary(events)[-1] == ("error", "internal_error")
