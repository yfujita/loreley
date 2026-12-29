"""負荷の確認(MCP-U-3): Claude Code の並列呼び出し程度の同時呼び出しで、制限の値を観測する。

合否にするのは、枠内の呼び出しがすべて成功することと、回数制限の効き方と回復。件数・待ち時間・所要時間は `[observed]` で記録する
(`-rP` で結果ログに残る)。回数制限は HTTP 429 ではなく Tool の実行エラーで数える。
"""

import re
import statistics
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta

import pytest

from conftest import Corpus
from support import (
    RATE_LIMIT_REFILL_SECONDS,
    McpUser,
    SyntheticData,
    SyntheticDocument,
    TimedResult,
    call_concurrently,
    error_text,
    service_log_lines,
)

NUM_LOAD_DOCUMENTS = 30
RATE_LIMITED_MESSAGE = "Too many calls in a short time."
UNAVAILABLE_MESSAGE = "The search service could not complete the request."

TIMESTAMP = r"(?P<ended_at>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3})"
MCP_CALL_LINE = re.compile(
    TIMESTAMP + r" INFO loreley_mcp\.tools tool=\S+ result=(?P<outcome>\S+) "
    r"elapsed_ms=(?P<elapsed_ms>[\d.]+)"
)
API_REQUEST_LINE = re.compile(
    TIMESTAMP + r" INFO \S+ GET \S+ (?P<outcome>\d{3}) (?P<elapsed_ms>[\d.]+)ms"
)


@dataclass(frozen=True)
class LoggedCall:
    started_at: datetime
    ended_at: datetime
    outcome: str
    elapsed_ms: float


def logged_calls(lines: list[str], pattern: re.Pattern[str]) -> list[LoggedCall]:
    """ログの行は終了時刻と所要時間を持つので、開始時刻を逆算する。開始順に返す。"""
    calls = []
    for line in lines:
        match = pattern.match(line)
        if match is None:
            continue
        ended_at = datetime.strptime(match["ended_at"], "%Y-%m-%d %H:%M:%S,%f")
        elapsed_ms = float(match["elapsed_ms"])
        calls.append(
            LoggedCall(
                started_at=ended_at - timedelta(milliseconds=elapsed_ms),
                ended_at=ended_at,
                outcome=match["outcome"],
                elapsed_ms=elapsed_ms,
            )
        )
    return sorted(calls, key=lambda call: call.started_at)


def max_overlap(calls: list[LoggedCall]) -> int:
    # 同じ時刻の終了と開始は、終了を先に数える。
    events = sorted([(c.started_at, 1) for c in calls] + [(c.ended_at, -1) for c in calls])
    running = 0
    highest = 0
    for _, change in events:
        running += change
        highest = max(highest, running)
    return highest


def describe_millis(values: list[float]) -> str:
    if not values:
        return "-"
    return f"median={statistics.median(values):.0f} max={max(values):.0f}"


def outcome_of(timed: TimedResult) -> str:
    if not timed.result.is_error:
        return "ok"
    message = error_text(timed.result)
    if RATE_LIMITED_MESSAGE in message:
        return "rate_limited"
    if UNAVAILABLE_MESSAGE in message:
        return "unavailable"
    return f"unexpected: {message}"


def run_scenario(label: str, callers: list[McpUser], corpus: Corpus) -> Counter[str]:
    """枠が満杯の状態から、`callers` の 1 要素につき 1 件を同時に呼び、観測値を出力して、結果の件数を返す。"""
    mix = [
        ("search_documents", {"query": "経費 精算", "limit": 20}),
        ("get_document", {"document_id": corpus.long_id}),
        ("search_documents", {"query": "手順", "limit": 20}),
        ("list_sources", {}),
    ]
    num_calls = len(callers)
    calls = [(caller, *mix[number % len(mix)]) for number, caller in enumerate(callers)]

    time.sleep(RATE_LIMIT_REFILL_SECONDS)
    num_mcp_lines = len(service_log_lines("mcp"))
    num_api_lines = len(service_log_lines("api"))

    results = call_concurrently(calls)

    mcp_calls = logged_calls(service_log_lines("mcp")[num_mcp_lines:], MCP_CALL_LINE)
    api_log = service_log_lines("api")[num_api_lines:]
    api_calls = logged_calls(api_log, API_REQUEST_LINE)

    outcomes = Counter(outcome_of(timed) for timed in results)
    # 順番待ち: mcp が呼び出しを受けてから、api が要求を受けるまで。同時数の枠は先着順なので、
    # 開始順に対応づける(回数制限で拒否した呼び出しは api に届かない)。
    accepted = [call for call in mcp_calls if call.outcome != "rate_limited"]
    waits = [
        (api_call.started_at - mcp_call.started_at).total_seconds() * 1000
        for mcp_call, api_call in zip(accepted, api_calls, strict=False)
    ]
    print(
        f"[observed] {label}: calls={num_calls} outcomes={dict(outcomes)} "
        f"client_ms({describe_millis([timed.elapsed_secs * 1000 for timed in results])}) "
        f"mcp_ms({describe_millis([call.elapsed_ms for call in accepted])}) "
        f"queue_wait_ms({describe_millis(waits)}) "
        f"api_requests={len(api_calls)} "
        f"api_status={dict(Counter(call.outcome for call in api_calls))} "
        f"api_ms({describe_millis([call.elapsed_ms for call in api_calls])}) "
        f"api_max_concurrency={max_overlap(api_calls)} "
        f"opensearch_429={sum('status=429' in line for line in api_log)}"
    )
    assert len(mcp_calls) == num_calls, "mcp の呼び出しログの行を読めていません"
    assert api_calls, "api のアクセスログの行を読めていません"
    assert set(outcomes) <= {"ok", "rate_limited", "unavailable"}, outcomes
    return outcomes


@pytest.fixture(scope="module")
def load_documents(synthetic_data: SyntheticData) -> None:
    """検索とハイライトに仕事をさせるための、約 2 万文字の文書。"""
    source_id = synthetic_data.create_source(
        "load", description="負荷の確認用", connector_config={}
    )
    content = "経費の精算の手順を説明します。承認の流れを確認してください。\n" * 650
    synthetic_data.write_documents(
        source_id,
        [
            SyntheticDocument(f"load-{number}.txt", f"経費の手順 {number}", content)
            for number in range(NUM_LOAD_DOCUMENTS)
        ],
    )


@pytest.mark.parametrize("num_calls", [4, 10])
def test_parallel_calls_within_the_burst_all_succeed(
    corpus: Corpus, user: McpUser, load_documents: None, num_calls: int
) -> None:
    outcomes = run_scenario(f"parallel-{num_calls}", [user] * num_calls, corpus)

    assert outcomes["ok"] == num_calls


def test_calls_beyond_the_burst_are_rejected_and_later_calls_recover(
    corpus: Corpus, user: McpUser, load_documents: None
) -> None:
    outcomes = run_scenario("excess-30", [user] * 30, corpus)

    assert outcomes["rate_limited"] >= 1
    assert outcomes["ok"] + outcomes["unavailable"] >= 10

    time.sleep(RATE_LIMIT_REFILL_SECONDS)
    user.call_successfully("search_documents", {"query": "経費"})


def test_three_users_calling_at_once_all_succeed_within_the_total_burst(
    corpus: Corpus, synthetic_data: SyntheticData, load_documents: None
) -> None:
    """利用者ごとの枠(10 回)を 3 人が使い切っても、全体の枠(30 回)に収まる。"""
    users = [synthetic_data.create_user() for _ in range(3)]
    time.sleep(RATE_LIMIT_REFILL_SECONDS)

    outcomes = run_scenario("users-3x10", users * 10, corpus)

    assert outcomes["ok"] + outcomes["unavailable"] == 30


def test_a_user_who_reaches_the_limit_does_not_block_another(
    corpus: Corpus, synthetic_data: SyntheticData
) -> None:
    busy, other = synthetic_data.create_user(), synthetic_data.create_user()
    time.sleep(RATE_LIMIT_REFILL_SECONDS)

    # 枠は時間で回復するので、後から呼んで確かめると所要時間で結果が変わる。超過分と別の利用者の呼び出しは、
    # 同じ同時呼び出しに混ぜる。`other` は自分の枠(10 回)を使い切る数にして、枠が共有なら拒否されるようにする。
    results = call_concurrently(
        [(busy, "list_sources", {})] * 15 + [(other, "list_sources", {})] * 10
    )

    outcomes_of_busy = Counter(outcome_of(timed) for timed in results[:15])
    outcomes_of_other = Counter(outcome_of(timed) for timed in results[15:])
    assert outcomes_of_busy["rate_limited"] >= 1
    assert outcomes_of_other == {"ok": 10}
