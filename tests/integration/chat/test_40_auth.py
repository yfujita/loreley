"""認証と閲覧範囲。`web` が Cookie を代理トークンに差し替え、`chat` はそれを `api` で確かめて、同じ値で
`mcp` → Search API を呼ぶ。失効と権限の変更は、回答の途中でも次の Tool の呼び出しから効く。

ログインしていない要求(組み込みの guest)の扱いは `test_45_guest.py`。
"""

import json

import httpx2
import pytest

from conftest import Corpus
from support import (
    ANSWERS_URL,
    STATUS_URL,
    WEB_URL,
    ChatUser,
    SyntheticData,
    SyntheticDocument,
    answer_body,
    done_data,
    error_code,
    session_headers,
    stub_records,
    stub_records_since,
    tool_outputs,
    wait_until,
)

# ほかのテストの合成文書に含まれない語。
QUERY = "オカピ"


@pytest.mark.parametrize(
    ("guest_enabled", "headers"),
    [
        (False, {"Origin": WEB_URL}),
        # 使えないセッションは、guest が有効でも guest として扱わない。
        (True, session_headers("A" * 43)),
        (True, session_headers("malformed")),
    ],
    ids=["no-cookie", "unknown-session", "malformed-token"],
)
def test_a_request_without_a_usable_session_never_reaches_the_llm(
    guest_enabled: bool, headers: dict[str, str], synthetic_data: SyntheticData
) -> None:
    synthetic_data.set_guest(enabled=guest_enabled)
    num_previous_records = len(stub_records())

    answer = httpx2.post(
        ANSWERS_URL, json=answer_body("経費精算"), headers=headers, trust_env=False
    )
    status = httpx2.get(STATUS_URL, headers=headers, trust_env=False)

    for response in (answer, status):
        assert response.status_code == 401, response.text
        assert response.json()["error"]["code"] == "unauthenticated"
    assert len(stub_records()) == num_previous_records


def test_a_user_who_must_change_the_password_is_refused(synthetic_data: SyntheticData) -> None:
    user = synthetic_data.create_user(password_change_required=True)
    num_previous_records = len(stub_records())

    response = user.post_answer("経費精算")

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "password_change_required"
    assert len(stub_records()) == num_previous_records


def test_documents_outside_the_permitted_sources_stay_out_of_the_answer(
    synthetic_data: SyntheticData,
) -> None:
    """回答・出典・LLM への入力のどれにも、閲覧できない文書が出ない。"""
    documents = {
        label: SyntheticDocument(
            f"{label}.txt", f"{label} の{QUERY}の記録", f"{QUERY}の給餌は、{label} では朝です。"
        )
        for label in ("permitted", "forbidden")
    }
    source_ids, document_ids = {}, {}
    for label, document in documents.items():
        source_ids[label] = synthetic_data.create_source(label)
        (document_ids[label],) = synthetic_data.write_documents(source_ids[label], [document])
    user = synthetic_data.create_user(source_ids=[source_ids["permitted"]])
    num_previous_records = len(stub_records())

    events = user.ask(f"{QUERY} [stub:read_all]")
    outside = user.ask(QUERY, source_ids=[source_ids["forbidden"]])

    assert [item["document_id"] for item in done_data(events)["citations"]] == [
        document_ids["permitted"]
    ]
    assert done_data(outside)["outcome"] == "not_found"
    sent_to_llm = json.dumps(
        [record["body"] for record in stub_records_since(num_previous_records)], ensure_ascii=False
    )
    forbidden = documents["forbidden"]
    # 絞り込みで指定した `source_id` は利用者自身の入力なので、LLM への入力に出る。
    for hidden in (document_ids["forbidden"], forbidden.title, forbidden.content):
        assert hidden not in sent_to_llm
    assert source_ids["forbidden"] not in json.dumps(
        [event.data for event in events], ensure_ascii=False
    )


def wait_until_the_first_search_is_done(num_previous_records: int) -> None:
    """2 回目の LLM の呼び出し(検索の結果を受けた後)まで待つ。`linger` のスタブは、ここで数秒待つ。"""
    wait_until(lambda: len(stub_records()) == num_previous_records + 2, "検索が終わった状態", 30.0)


def test_disabling_the_user_stops_the_search_in_the_middle_of_an_answer(
    corpus: Corpus, synthetic_data: SyntheticData
) -> None:
    user = synthetic_data.create_user()
    num_previous_records = len(stub_records())

    with user.answer_stream("経費精算 [stub:linger]") as events:
        next(events)
        wait_until_the_first_search_is_done(num_previous_records)
        synthetic_data.update_user(user, {"enabled": False})
        received = list(events)

    assert error_code(received) == "search_failed"
    last_output = tool_outputs(stub_records_since(num_previous_records)[-1])[-1]
    assert "The credential is missing, expired, or revoked." in last_output
    assert user.post_answer("経費精算").status_code == 401


def test_removing_a_source_applies_to_the_next_tool_call_of_the_answer(
    corpus: Corpus, synthetic_data: SyntheticData
) -> None:
    user = synthetic_data.create_user(source_ids=[corpus.source_id])
    num_previous_records = len(stub_records())

    with user.answer_stream("経費精算 [stub:linger]") as events:
        next(events)
        wait_until_the_first_search_is_done(num_previous_records)
        synthetic_data.update_user(user, {"source_grants": []})
        received = list(events)

    # 検索で見つけた文書を読めず、出典がないので、`chat` は検索の失敗にする。
    assert error_code(received) == "search_failed"
    outputs = tool_outputs(stub_records_since(num_previous_records)[-1])
    # 1 件目は権限を外す前の検索の結果。2 件目が、外した後の文書の取得(認証は通り、権限がない)。
    assert corpus.expense_id in outputs[0]
    assert "The document was not found." in outputs[1]


def test_revoking_the_session_stops_the_search_in_the_middle_of_an_answer(
    corpus: Corpus, synthetic_data: SyntheticData
) -> None:
    user: ChatUser = synthetic_data.create_user()
    num_previous_records = len(stub_records())

    with user.answer_stream("経費精算 [stub:linger]") as events:
        next(events)
        wait_until_the_first_search_is_done(num_previous_records)
        synthetic_data.delete_session(user)
        received = list(events)

    assert error_code(received) == "search_failed"
    last_output = tool_outputs(stub_records_since(num_previous_records)[-1])[-1]
    assert "The credential is missing, expired, or revoked." in last_output
    assert user.post_answer("経費精算").status_code == 401
