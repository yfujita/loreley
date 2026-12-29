"""ブラウザの切断(中止)が、各段階で LLM と Tool まで伝わる。"""

import contextlib
import time

from conftest import Corpus, requires_compose_control
from support import (
    STUB_LINGER_SECONDS,
    ChatUser,
    ReceivedEvent,
    done_data,
    log_text,
    paused_service,
    stub_records,
    stub_records_since,
    wait_until,
)

QUESTION = "経費精算"
# 切断を検知するまでの上限(CAA 1.1 の CHAT-V-2)。
CANCEL_TIMEOUT_SECONDS = 2.0
CANCELLED_LOG_LINE = "answer result=cancelled"


def assert_disconnected(num_previous_records: int) -> None:
    wait_until(
        lambda: stub_records_since(num_previous_records)[-1]["disconnected_at"] is not None,
        "LLM のスタブが切断を検知した状態",
        CANCEL_TIMEOUT_SECONDS,
    )


def assert_next_question_succeeds(user: ChatUser) -> None:
    assert done_data(user.ask(QUESTION))["outcome"] == "answered"


def test_cancelling_while_waiting_for_the_llm_closes_the_llm_connection(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    with user.answer_stream(f"{QUESTION} [stub:hang]") as events:
        next(events)
        wait_until(lambda: len(stub_records()) > num_previous_records, "LLM が呼ばれた状態", 10.0)

    assert_disconnected(num_previous_records)
    assert_next_question_succeeds(user)


def test_cancelling_while_the_answer_streams_closes_the_llm_connection(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    with user.answer_stream(f"{QUESTION} [stub:endless]") as events:
        deltas: list[ReceivedEvent] = []
        for event in events:
            if event.name == "delta":
                deltas.append(event)
            if len(deltas) == 3:
                break

    assert_disconnected(num_previous_records)
    assert_next_question_succeeds(user)


@requires_compose_control
def test_cancelling_during_a_tool_call_stops_the_answer(corpus: Corpus, user: ChatUser) -> None:
    num_previous_records = len(stub_records())
    num_previous_cancellations = log_text("chat").count(CANCELLED_LOG_LINE)

    # 認証が済んだ後で `api` を応答しない状態にして、Tool の実行中で止める。
    with contextlib.ExitStack() as paused:
        with user.answer_stream(f"{QUESTION} [stub:linger]") as events:
            next(events)
            wait_until(
                lambda: len(stub_records()) > num_previous_records, "LLM が呼ばれた状態", 10.0
            )
            paused.enter_context(paused_service("api"))
            for event in events:
                if event.data.get("phase") == "searching":
                    break
            # スタブが検索を呼んで、`mcp` が応答しない `api` を待つまで。
            time.sleep(STUB_LINGER_SECONDS + 1)
        wait_until(
            lambda: log_text("chat").count(CANCELLED_LOG_LINE) > num_previous_cancellations,
            "chat が中止を記録した状態",
            CANCEL_TIMEOUT_SECONDS,
        )

    # 中止した質問は、Tool の後の LLM の呼び出しに進まない。
    assert len(stub_records_since(num_previous_records)) == 1
    assert_next_question_succeeds(user)
