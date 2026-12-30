"""検索の経路と LLM の失敗。"""

import pytest

from conftest import Corpus, requires_compose_control
from support import (
    LLM_API_KEY,
    ChatUser,
    answer_text,
    done_data,
    error_code,
    log_text,
    stopped_service,
    stub_records,
    stub_records_since,
    tool_outputs,
    wait_until,
)

QUESTION = "経費精算"


@requires_compose_control
def test_the_search_fails_without_calling_the_llm_while_mcp_is_down(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    with stopped_service("mcp"):
        events = user.ask(QUESTION)
        assert error_code(events) == "search_failed"
        assert stub_records_since(num_previous_records) == []

    assert done_data(user.ask(QUESTION))["outcome"] == "answered"


def wait_until_authenticated(user: ChatUser) -> None:
    """`api` を起動し直した直後は、初期セットアップの確認が済むまで認証が通らない。"""
    wait_until(lambda: user.fetch_status().status_code == 200, "認証が通る状態", 30.0)


@requires_compose_control
def test_a_question_is_refused_without_calling_the_llm_while_api_is_down(
    user: ChatUser,
) -> None:
    """`web` は代理トークンを `api` から受け取るので、受け取れないときは何も始めない。

    この 503 は `chat` でなく `web` が返す(v0.3 10.3)。画面が同じに扱えるよう、形は `chat` と同じ。
    """
    num_previous_records = len(stub_records())

    with stopped_service("api"):
        response = user.post_answer(QUESTION)
        status = user.fetch_status()

    for refused in (response, status):
        assert refused.status_code == 503, refused.text
        assert refused.headers["content-type"] == "application/json"
        assert refused.headers["cache-control"] == "no-store"
        assert refused.json() == {
            "error": {
                "code": "unavailable",
                "message": "the service is temporarily unavailable",
                "retryable": True,
            }
        }
    assert stub_records_since(num_previous_records) == []
    wait_until_authenticated(user)


@requires_compose_control
def test_a_search_failure_is_not_reported_as_no_document_while_api_is_down(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    with user.answer_stream(f"{QUESTION} [stub:linger]") as stream:
        next(stream)
        # 認証が済み、スタブが検索を呼ぶ前に待っている間に止める。
        wait_until(lambda: len(stub_records()) > num_previous_records, "LLM が呼ばれた状態", 10.0)
        with stopped_service("api"):
            events = list(stream)

    assert error_code(events) == "search_failed"
    last_record = stub_records_since(num_previous_records)[-1]
    (tool_output,) = tool_outputs(last_record)
    assert "The search service could not complete the request." in tool_output


def test_the_answer_is_marked_incomplete_after_the_mcp_rate_limit(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    events = user.ask(f"{QUESTION} [stub:burst]")

    done = done_data(events)
    assert done["outcome"] == "answered"
    assert done["incomplete"] is True
    records = stub_records_since(num_previous_records)
    # 多数の検索を 1 回の応答で呼ぶので、LLM の呼び出しは、検索・取得・回答の 3 回。
    assert len(records) == 3
    outputs = tool_outputs(records[-1])
    assert any("Too many calls in a short time." in output for output in outputs), outputs


def test_the_api_key_stays_out_of_the_answer_the_status_and_the_log(
    corpus: Corpus, user: ChatUser
) -> None:
    response = user.post_answer(f"{QUESTION} [stub:echo_key]")

    assert response.status_code == 200
    assert "llm_unavailable" in response.text
    assert LLM_API_KEY not in response.text
    assert LLM_API_KEY not in user.fetch_status().text
    log = log_text("chat")
    # スタブはキーを返しているので、伏せた形で記録されていれば、伏せる処理が効いている。
    assert "stub error: Bearer ***" in log
    assert LLM_API_KEY not in log


@requires_compose_control
def test_a_stopped_llm_is_reported_as_unavailable(corpus: Corpus, user: ChatUser) -> None:
    with stopped_service("llm-stub"):
        events = user.ask(QUESTION)

    assert error_code(events) == "llm_unavailable"
    assert done_data(user.ask(QUESTION))["outcome"] == "answered"


@pytest.mark.parametrize(
    ("scenario", "delivered_text"),
    [("drop", ""), ("cut", "途中まで"), ("error_event", "途中まで")],
)
def test_a_broken_llm_response_ends_with_an_error(
    corpus: Corpus, user: ChatUser, scenario: str, delivered_text: str
) -> None:
    events = user.ask(f"{QUESTION} [stub:{scenario}]")

    assert error_code(events) == "llm_unavailable"
    assert answer_text(events[:-1]) == delivered_text
