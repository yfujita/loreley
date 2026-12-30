"""ログインしていない利用者(組み込みの guest)の質問(認証・認可設計書 v0.2 13 章)。

`chat` は `web` から受け取る guest の代理トークンで `mcp` → Search API を呼ぶ。guest の閲覧範囲が
回答に効くこと、代理トークンが外に出ないこと、`mcp` の回数の枠を guest 全員で共有することを確かめる。
"""

import json
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import pytest

from conftest import Corpus
from support import (
    VISITOR,
    ReceivedEvent,
    SyntheticData,
    SyntheticDocument,
    done_data,
    error_code,
    fetch_delegated_token,
    log_text,
    stub_records,
    stub_records_since,
    tool_outputs,
    wait_until,
)

# ほかのテストの合成文書に含まれない語。
QUERY = "コビトカバ"
RATE_LIMITED_OUTPUT = "Too many calls in a short time."
# `mcp` の枠(10 回)が空から満杯に戻るまでの 5 秒に、余裕を足した時間。
RATE_LIMIT_REFILL_SECONDS = 6.0


@dataclass(frozen=True)
class ZooDocument:
    source_id: str
    document_id: str
    document: SyntheticDocument


@dataclass(frozen=True)
class Zoo:
    permitted: ZooDocument
    forbidden: ZooDocument


@pytest.fixture(scope="module")
def zoo(synthetic_data: SyntheticData) -> Zoo:
    def write(label: str) -> ZooDocument:
        document = SyntheticDocument(
            f"{label}.txt", f"{label} の{QUERY}の記録", f"{QUERY}の給餌は、{label} では朝です。"
        )
        source_id = synthetic_data.create_source(label)
        (document_id,) = synthetic_data.write_documents(source_id, [document])
        return ZooDocument(source_id, document_id, document)

    return Zoo(permitted=write("guest-permitted"), forbidden=write("guest-forbidden"))


@pytest.fixture(autouse=True)
def enabled_guest(synthetic_data: SyntheticData) -> Iterator[None]:
    """各テストを、有効・全データソースの guest で始める。"""
    synthetic_data.set_guest(enabled=True)
    yield
    synthetic_data.set_guest(enabled=True)


def cited_ids(events: list[ReceivedEvent]) -> list[str]:
    return [citation["document_id"] for citation in done_data(events)["citations"]]


def test_a_visitor_gets_an_answer_with_its_citation(corpus: Corpus) -> None:
    assert VISITOR.fetch_status().status_code == 200

    events = VISITOR.ask("経費精算")

    assert done_data(events)["outcome"] == "answered"
    assert cited_ids(events) == [corpus.expense_id]


def test_documents_outside_the_guest_sources_stay_out_of_the_answer(
    zoo: Zoo, synthetic_data: SyntheticData
) -> None:
    """回答・出典・LLM への入力のどれにも出ない。`source_ids` は閲覧範囲との積集合になる。"""
    synthetic_data.set_guest(enabled=True, source_ids=[zoo.permitted.source_id])
    num_previous_records = len(stub_records())

    everything = VISITOR.ask(f"{QUERY} [stub:read_all]")
    both = VISITOR.ask(
        f"{QUERY} [stub:read_all]",
        source_ids=[zoo.permitted.source_id, zoo.forbidden.source_id],
    )
    outside = VISITOR.ask(QUERY, source_ids=[zoo.forbidden.source_id])

    assert cited_ids(everything) == [zoo.permitted.document_id]
    assert cited_ids(both) == [zoo.permitted.document_id]
    assert done_data(outside)["outcome"] == "not_found"
    sent_to_llm = json.dumps(
        [record["body"] for record in stub_records_since(num_previous_records)], ensure_ascii=False
    )
    answered = json.dumps(
        [event.data for events in (everything, both, outside) for event in events],
        ensure_ascii=False,
    )
    forbidden = zoo.forbidden
    for hidden in (forbidden.document_id, forbidden.document.title, forbidden.document.content):
        assert hidden not in sent_to_llm
        assert hidden not in answered
    assert forbidden.source_id not in answered


def test_disabling_the_guest_stops_the_search_in_the_middle_of_an_answer(
    corpus: Corpus, synthetic_data: SyntheticData
) -> None:
    num_previous_records = len(stub_records())

    with VISITOR.answer_stream("経費精算 [stub:linger]") as events:
        next(events)
        # 2 回目の LLM の呼び出し(検索の結果を受けた後)で、スタブが待っている間に無効にする。
        wait_until(
            lambda: len(stub_records()) == num_previous_records + 2, "検索が終わった状態", 30.0
        )
        synthetic_data.set_guest(enabled=False)
        received = list(events)

    assert error_code(received) == "search_failed"
    last_output = tool_outputs(stub_records_since(num_previous_records)[-1])[-1]
    assert "The credential is missing, expired, or revoked." in last_output


def test_a_disabled_guest_never_reaches_the_llm(synthetic_data: SyntheticData) -> None:
    synthetic_data.set_guest(enabled=False)
    num_previous_records = len(stub_records())

    answer = VISITOR.post_answer("経費精算")
    status = VISITOR.fetch_status()

    for response in (answer, status):
        assert response.status_code == 401, response.text
        assert response.json()["error"]["code"] == "unauthenticated"
    assert len(stub_records()) == num_previous_records


def test_the_delegated_token_does_not_leave_the_internal_network(corpus: Corpus) -> None:
    num_previous_records = len(stub_records())
    token = fetch_delegated_token(VISITOR)

    events = VISITOR.ask("経費精算")
    status = VISITOR.fetch_status()

    assert done_data(events)["outcome"] == "answered"
    # 質問の前後で同じ値なら、下で探す値が、その質問の処理で使われた値になる。
    assert fetch_delegated_token(VISITOR) == token
    records = stub_records_since(num_previous_records)
    observed_outside = {
        "answer": json.dumps([event.data for event in events], ensure_ascii=False),
        "llm": json.dumps(records, ensure_ascii=False),
        "status headers": str(status.headers.multi_items()),
    } | {f"{service} log": log_text(service) for service in ("chat", "mcp", "api", "web")}
    for place, text in observed_outside.items():
        assert token not in text, place


def rate_limited_count(question: str, records: list[dict]) -> int:
    """その質問の LLM の呼び出しのうち、回数の制限で失敗した Tool の数。"""
    of_question = [record for record in records if record["question"] == question]
    outputs = tool_outputs(of_question[-1]) if of_question else []
    return sum(RATE_LIMITED_OUTPUT in output for output in outputs)


def outcome_of(events: list[ReceivedEvent]) -> str:
    last = events[-1]
    return last.data["outcome"] if last.name == "done" else last.data["error"]["code"]


def ask_as_two_visitors(first: str, second: str) -> dict[str, int]:
    """2 人が同時に質問し、結果と `rate_limited` の数を記録して、質問ごとの数を返す。"""
    num_previous_records = len(stub_records())
    with ThreadPoolExecutor(max_workers=2) as pool:
        first_answer = pool.submit(VISITOR.ask, first)
        # 1 人目の Tool の呼び出しが終わった直後に、2 人目が質問する。
        wait_until(
            lambda: len(stub_records()) >= num_previous_records + 2, "1 人目の検索が終わった", 60.0
        )
        second_answer = pool.submit(VISITOR.ask, second)
        answers = [first_answer.result(), second_answer.result()]

    records = stub_records_since(num_previous_records)
    counts = {question: rate_limited_count(question, records) for question in (first, second)}
    for question, events in zip((first, second), answers, strict=True):
        assert events[-1].name in ("done", "error"), events[-1]
        print(
            f"[observed] guest question {question!r}: outcome={outcome_of(events)} "
            f"rate_limited_tool_calls={counts[question]}"
        )
    return counts


def test_two_visitors_share_the_rate_limit(corpus: Corpus) -> None:
    """2 人目の側はタイミングで変わるので、記録だけにする。"""
    # 記録を分けるために、質問ごとに、合成文書にある別の語を足す(検索は AND)。
    ask_as_two_visitors("経費精算 申請", "経費精算 領収書")
    time.sleep(RATE_LIMIT_REFILL_SECONDS)
    # 1 人が枠を使い切った直後の、もう 1 人。
    burst = "経費精算 月末 [stub:burst]"
    assert ask_as_two_visitors(burst, "経費精算 添付")[burst] >= 1
    # 後のテストのために、枠が戻るまで待つ。
    time.sleep(RATE_LIMIT_REFILL_SECONDS)
