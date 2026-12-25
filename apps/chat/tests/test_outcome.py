"""結果の判定と、失敗の後の回復(CAA 3.3・9)。"""

from typing import Any

import pytest

from loreley_chat.contract import Outcome
from loreley_chat.outcome import decide_outcome
from tests.support import (
    DOC_ID,
    FakeMcp,
    ScriptedLlm,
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
    tool_error,
)

EMPTY = search_page()
FOUND = search_page(DOC_ID)


@pytest.mark.parametrize(
    ("citations", "unresolved", "searched", "found", "expected"),
    [
        (True, False, True, True, Outcome.ANSWERED),
        (True, True, True, True, Outcome.ANSWERED),
        (False, True, True, False, None),
        (False, True, False, False, None),
        (False, False, True, False, Outcome.NOT_FOUND),
        (False, False, True, True, Outcome.NO_CITATION),
        (False, False, False, False, Outcome.NO_CITATION),
    ],
)
def test_the_outcome_table(
    citations: bool, unresolved: bool, searched: bool, found: bool, expected: Outcome | None
) -> None:
    assert (
        decide_outcome(
            has_citations=citations,
            has_unresolved_failure=unresolved,
            has_successful_search=searched,
            has_found_documents=found,
        )
        is expected
    )


def result_of(events: list[Any]) -> tuple[str, bool | None]:
    last = events[-1]
    if last.event_name == "error":
        return last.error.code, None
    return str(last.outcome), last.incomplete


def raw_search(arguments: str) -> bytes:
    return calls(function_call("search_documents", arguments))


def test_a_different_query_does_not_recover_a_failed_search() -> None:
    llm = ScriptedLlm(search("在宅勤務規程"), search("就業規則"), text("ありません"))

    events = run_answer(llm, FakeMcp(search=outcomes_in_turn(None, EMPTY)))

    assert result_of(events) == ("search_failed", None)


def test_an_unrecovered_failure_marks_a_cited_answer_incomplete() -> None:
    llm = ScriptedLlm(search("在宅勤務規程"), search("就業規則"), read(), text("答え[出典1]"))

    events = run_answer(llm, FakeMcp(search=outcomes_in_turn(None, FOUND)))

    assert result_of(events) == ("answered", True)
    assert events[-1].queries == ["就業規則"]


@pytest.mark.parametrize(
    "retried",
    [
        '{"query": "規程", "limit": 5}',
        '{ "limit" :5,"query":"規程" }',
        '{"query": "\\u898f\\u7a0b", "limit": 5}',
    ],
)
def test_the_same_arguments_recover_regardless_of_key_order_and_spaces(retried: str) -> None:
    original = raw_search('{"query": "規程", "limit": 5}')
    not_found = ScriptedLlm(original, raw_search(retried), text("ありません"))
    answered = ScriptedLlm(original, raw_search(retried), read(), text("答え[出典1]"))

    assert result_of(run_answer(not_found, FakeMcp(search=outcomes_in_turn(None, EMPTY)))) == (
        "not_found",
        False,
    )
    assert result_of(run_answer(answered, FakeMcp(search=outcomes_in_turn(None, FOUND)))) == (
        "answered",
        False,
    )


@pytest.mark.parametrize(
    "retried",
    [
        '{"query": "規程 "}',
        '{"query": "規程", "limit": null}',
    ],
)
def test_different_arguments_do_not_recover(retried: str) -> None:
    llm = ScriptedLlm(search("規程"), raw_search(retried), text("ありません"))

    events = run_answer(llm, FakeMcp(search=outcomes_in_turn(None, EMPTY)))

    assert result_of(events) == ("search_failed", None)


def test_the_last_result_of_the_same_call_decides() -> None:
    llm = ScriptedLlm(search("a"), search("a"), text("答え"))

    events = run_answer(llm, FakeMcp(search=outcomes_in_turn(FOUND, None)))

    assert result_of(events) == ("search_failed", None)


def test_a_failed_continuation_of_a_document_marks_the_answer_incomplete() -> None:
    llm = ScriptedLlm(read(), read(offset=10_000), text("答え[出典1]"))

    events = run_answer(llm, FakeMcp(get=outcomes_in_turn(document(), None)))

    assert result_of(events) == ("answered", True)


@pytest.mark.parametrize(
    "first_call",
    [raw_search('{"query": "' + "x" * 101 + '"}'), raw_search("not json")],
)
def test_a_corrected_argument_error_is_not_recovered(first_call: bytes) -> None:
    llm = ScriptedLlm(first_call, search("x"), text("ありません"))
    outcomes = [None, EMPTY] if b"xxx" in first_call else [EMPTY]

    events = run_answer(llm, FakeMcp(search=outcomes_in_turn(*outcomes)))

    assert result_of(events) == ("search_failed", None)


def test_failures_of_other_tools_do_not_change_the_outcome() -> None:
    llm = ScriptedLlm(
        calls(
            function_call("list_sources", {}, "c1"),
            function_call("list_sources", "broken", "c2"),
            function_call("unknown", {}, "c3"),
        ),
        text("分かりません"),
    )

    events = run_answer(llm, FakeMcp(sources=tool_error))

    assert result_of(events) == ("no_citation", False)


def test_a_search_past_the_last_page_still_counts_as_found() -> None:
    llm = ScriptedLlm(search("a"), text("答え"))

    events = run_answer(llm, FakeMcp(search=lambda _: search_page(total=3)))

    assert summary(events)[-1] == ("done", "no_citation")


def test_queries_are_unique_successful_and_not_blank() -> None:
    llm = ScriptedLlm(
        search("b"),
        search(""),
        search("  "),
        search("fail"),
        search("a"),
        search("b"),
        read(),
        text("答え[出典1]"),
    )

    events = run_answer(
        llm, FakeMcp(search=outcomes_in_turn(FOUND, FOUND, FOUND, None, FOUND, FOUND))
    )

    assert events[-1].queries == ["b", "a"]
