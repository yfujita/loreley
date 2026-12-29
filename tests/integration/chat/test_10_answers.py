"""質問から回答と出典まで。web(Nginx)→ 実 `chat` → LLM のスタブと実 `mcp` → 実 `api` → 実 OpenSearch。"""

from itertools import pairwise

from conftest import Corpus
from support import (
    LLM_API_KEY,
    ChatUser,
    answer_text,
    done_data,
    stub_records,
    stub_records_since,
)

QUESTION = "経費精算"
ANSWER = "手引きによると、月末までに申請します。[出典1]"


def test_the_answer_arrives_piece_by_piece_with_its_citation(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())

    events = user.ask(f"{QUESTION} [stub:slow]")

    done = done_data(events)
    assert done["outcome"] == "answered"
    assert done["incomplete"] is False
    assert done["queries"] == [QUESTION]
    (citation,) = done["citations"]
    assert citation["number"] == 1
    assert citation["document_id"] == corpus.expense_id
    assert citation["title"] == "経費精算の手引き"
    assert answer_text(events) == ANSWER
    phases = [event.data["phase"] for event in events if event.name == "status"]
    assert phases == ["thinking", "searching", "thinking", "reading", "thinking"]

    # スタブは 1 秒おきに 5 つ送る。Nginx がためていれば、まとめて届く。
    received_at = [event.received_at for event in events if event.name == "delta"]
    assert len(received_at) == 5
    intervals = [later - earlier for earlier, later in pairwise(received_at)]
    assert min(intervals) > 0.5, intervals

    records = stub_records_since(num_previous_records)
    assert len(records) == 3
    assert all(record["authorization"] == f"Bearer {LLM_API_KEY}" for record in records)
    assert all(record["body"]["store"] is False for record in records)


def test_a_follow_up_question_reads_the_previous_document_again(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())
    history = [
        {
            "question": QUESTION,
            "answer": ANSWER,
            "citations": [{"document_id": corpus.expense_id, "title": "経費精算の手引き"}],
        }
    ]

    events = user.ask("期限はいつ [stub:reread]", history=history)

    done = done_data(events)
    assert done["outcome"] == "answered"
    assert [citation["document_id"] for citation in done["citations"]] == [corpus.expense_id]
    last_record = stub_records_since(num_previous_records)[-1]
    (tool_output,) = [
        item["output"]
        for item in last_record["body"]["input"]
        if item.get("type") == "function_call_output"
    ]
    assert "月末までに申請します" in tool_output
    # 前の回答の出典の印は、LLM への入力から除かれる。
    assert "[出典1]" not in last_record["body"]["input"][0]["content"]


def test_no_matching_document_is_reported_as_not_found(corpus: Corpus, user: ChatUser) -> None:
    events = user.ask("ツェッペリン飛行船")

    done = done_data(events)
    assert done["outcome"] == "not_found"
    assert done["citations"] == []
    assert answer_text(events) == ""
