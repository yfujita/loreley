"""検索の経路と LLM の失敗。"""

import pytest

from conftest import Corpus, requires_compose_control
from support import (
    answer_text,
    ask,
    done_data,
    error_code,
    stopped_service,
    stub_records,
    stub_records_since,
    tool_outputs,
)

QUESTION = "経費精算"


@requires_compose_control
def test_the_search_fails_without_calling_the_llm_while_mcp_is_down(corpus: Corpus) -> None:
    num_previous_records = len(stub_records())

    with stopped_service("mcp"):
        events = ask(QUESTION)
        assert error_code(events) == "search_failed"
        assert stub_records_since(num_previous_records) == []

    assert done_data(ask(QUESTION))["outcome"] == "answered"


@requires_compose_control
def test_a_search_failure_is_not_reported_as_no_document_while_api_is_down(
    corpus: Corpus,
) -> None:
    num_previous_records = len(stub_records())

    with stopped_service("api"):
        events = ask(QUESTION)

    assert error_code(events) == "search_failed"
    last_record = stub_records_since(num_previous_records)[-1]
    (tool_output,) = tool_outputs(last_record)
    assert "The search service could not complete the request." in tool_output


def test_the_answer_is_marked_incomplete_after_the_mcp_rate_limit(corpus: Corpus) -> None:
    num_previous_records = len(stub_records())

    events = ask(f"{QUESTION} [stub:burst]")

    done = done_data(events)
    assert done["outcome"] == "answered"
    assert done["incomplete"] is True
    outputs = tool_outputs(stub_records_since(num_previous_records)[-1])
    assert any("Too many calls in a short time." in output for output in outputs), outputs


@requires_compose_control
def test_a_stopped_llm_is_reported_as_unavailable(corpus: Corpus) -> None:
    with stopped_service("llm-stub"):
        events = ask(QUESTION)

    assert error_code(events) == "llm_unavailable"
    assert done_data(ask(QUESTION))["outcome"] == "answered"


@pytest.mark.parametrize(
    ("scenario", "delivered_text"),
    [("drop", ""), ("cut", "途中まで"), ("error_event", "途中まで")],
)
def test_a_broken_llm_response_ends_with_an_error(
    corpus: Corpus, scenario: str, delivered_text: str
) -> None:
    events = ask(f"{QUESTION} [stub:{scenario}]")

    assert error_code(events) == "llm_unavailable"
    assert answer_text(events[:-1]) == delivered_text
