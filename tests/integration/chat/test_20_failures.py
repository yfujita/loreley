"""検索の経路と LLM の失敗。"""

import pytest

from conftest import Corpus, requires_compose_control
from support import (
    LLM_API_KEY,
    answer_text,
    ask,
    done_data,
    error_code,
    fetch_status,
    log_text,
    post_answer,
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
    records = stub_records_since(num_previous_records)
    # 多数の検索を 1 回の応答で呼ぶので、LLM の呼び出しは、検索・取得・回答の 3 回。
    assert len(records) == 3
    outputs = tool_outputs(records[-1])
    assert any("Too many calls in a short time." in output for output in outputs), outputs


def test_the_api_key_stays_out_of_the_answer_the_status_and_the_log(corpus: Corpus) -> None:
    response = post_answer(f"{QUESTION} [stub:echo_key]")

    assert response.status_code == 200
    assert "llm_unavailable" in response.text
    assert LLM_API_KEY not in response.text
    assert LLM_API_KEY not in fetch_status().text
    log = log_text("chat")
    # スタブはキーを返しているので、伏せた形で記録されていれば、伏せる処理が効いている。
    assert "stub error: Bearer ***" in log
    assert LLM_API_KEY not in log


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
