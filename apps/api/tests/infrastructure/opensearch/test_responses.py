"""部分的な失敗を成功と読まないこと(C 3.2。AAA-P-39。C 11章 6)。"""

import logging

import pytest

from loreley_api.common.results import Failed, Ok
from loreley_api.infrastructure.opensearch.failure import PartialResponseError, ResponseShapeError
from loreley_api.infrastructure.opensearch.ports import (
    RecordResults,
    ScoredHit,
    ScoredPage,
    StoredRecord,
)
from loreley_api.infrastructure.opensearch.responses import (
    parse_counted_search,
    parse_mget,
    parse_msearch,
    parse_scored_search,
    parse_search,
    parse_uncounted_search,
)
from tests.infrastructure.opensearch.sample_responses import (
    hit,
    mget_doc,
    mget_response,
    scored_hit,
    search_response,
    with_capped_total,
)

# 要求でハイライトの対象にしたフィールド(応答の `highlight` のキー)。
HIGHLIGHT_FIELD = "content.kuromoji"


def test_a_search_response_becomes_hits_and_a_total() -> None:
    response = search_response([hit("a", {"x": 1}), hit("b")], total=12_345)

    parsed = parse_counted_search(response)

    assert parsed.total == 12_345  # 窓(10,000)を超えても正確
    assert parsed.hits == (StoredRecord("a", {"x": 1}), StoredRecord("b", {}))


def test_a_response_without_a_total_is_allowed_when_the_total_is_not_requested() -> None:
    assert parse_search(search_response([hit("a")])).total is None


def test_a_missing_total_is_a_shape_error_when_the_total_is_required() -> None:
    with pytest.raises(ResponseShapeError):
        parse_counted_search(search_response([hit("a")]))


def test_a_capped_total_is_a_shape_error_when_the_total_is_required() -> None:
    """`relation: gte` は頭打ちの値で、総件数(ページングの `total`)として使えない。"""
    response = with_capped_total(search_response([hit("a")], total=10_000))

    with pytest.raises(ResponseShapeError):
        parse_counted_search(response)


def test_a_capped_total_is_ignored_when_the_total_is_not_used() -> None:
    response = with_capped_total(search_response([hit("a")], total=10_000))

    parsed = parse_uncounted_search(response)

    assert parsed.total is None
    assert parsed.hits == (StoredRecord("a", {}),)


def test_an_uncounted_search_still_fails_on_a_partial_response() -> None:
    with pytest.raises(PartialResponseError):
        parse_uncounted_search(search_response([hit("a")], failed_shards=1))


def test_a_timed_out_search_is_a_timeout_failure() -> None:
    with pytest.raises(PartialResponseError) as caught:
        parse_search(search_response([hit("a")], total=1, timed_out=True))

    assert caught.value.timed_out is True


def test_failed_shards_make_the_whole_response_a_failure() -> None:
    with pytest.raises(PartialResponseError) as caught:
        parse_search(search_response([hit("a")], total=1, failed_shards=1))

    assert caught.value.timed_out is False


@pytest.mark.parametrize(
    "response",
    [
        None,
        [],
        "x",
        {},
        {"timed_out": False, "hits": {"hits": []}},  # `_shards` がない
        {"timed_out": False, "_shards": {}, "hits": {"hits": []}},  # `failed` がない
        {"timed_out": False, "_shards": {"failed": "0"}, "hits": {"hits": []}},
        {"timed_out": False, "_shards": {"failed": True}, "hits": {"hits": []}},
        {"timed_out": False, "_shards": {"failed": 0}},  # `hits` がない
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": "x"}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": ["x"]}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": [{"_source": {}}]}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": [{"_id": 1}]}},
        {
            "timed_out": False,
            "_shards": {"failed": 0},
            "hits": {"hits": [{"_id": "a", "_source": 1}]},
        },
        {"_shards": {"failed": 0}, "hits": {"hits": []}},  # `timed_out` がない
        {"timed_out": "false", "_shards": {"failed": 0}, "hits": {"hits": []}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": [], "total": 5}},
        {
            "timed_out": False,
            "_shards": {"failed": 0},
            "hits": {"hits": [], "total": {"value": 10_000, "relation": "gte"}},
        },
        {
            "timed_out": False,
            "_shards": {"failed": 0},
            "hits": {"hits": [], "total": {"value": "1", "relation": "eq"}},
        },
    ],
)
def test_a_malformed_search_response_is_a_shape_error(response: object) -> None:
    with pytest.raises(ResponseShapeError):
        parse_search(response)


def test_msearch_returns_the_sub_responses_in_request_order() -> None:
    sub_responses = [{"a": 1}, {"b": 2}]

    assert parse_msearch({"responses": sub_responses}, 2) == sub_responses


@pytest.mark.parametrize("response", [{}, {"responses": "x"}, {"responses": [{}]}, []])
def test_msearch_with_a_wrong_number_of_responses_is_a_shape_error(response: object) -> None:
    with pytest.raises(ResponseShapeError):
        parse_msearch(response, 2)


def parse(
    response: object, ids: list[str], expected_record_type: str | None = None
) -> RecordResults:
    return parse_mget(
        response,
        ids,
        target="store",
        operation="test.operation",
        expected_record_type=expected_record_type,
    )


def test_mget_returns_a_result_per_requested_id() -> None:
    response = mget_response(mget_doc("a", {"x": 1}), mget_doc("b", found=False))

    results = parse(response, ["a", "b"])

    assert results == {"a": Ok(StoredRecord("a", {"x": 1})), "b": Ok(None)}


def test_an_mget_document_error_fails_only_that_document() -> None:
    """他の文書の結果は使える。`found=false`(記録なし)とは区別する。"""
    response = mget_response(
        mget_doc("a", {"x": 1}),
        {"_index": "i", "_id": "b", "error": {"type": "x", "reason": "secret"}},
        mget_doc("c", found=False),
    )

    results = parse(response, ["a", "b", "c"])

    assert results["a"] == Ok(StoredRecord("a", {"x": 1}))
    assert results["b"] == Failed("unavailable", "store", "DocumentError")
    assert results["c"] == Ok(None)


def test_many_failed_mget_documents_are_logged_as_one_line_without_ids(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_ids = [f"secret-id-{number}" for number in range(50)]
    docs = [
        {"_index": "i", "_id": doc_id, "error": {"reason": "secret-reason"}}
        for doc_id in secret_ids
    ]

    with caplog.at_level(logging.DEBUG):
        results = parse(mget_response(*docs), secret_ids)

    assert all(
        result == Failed("unavailable", "store", "DocumentError") for result in results.values()
    )
    [record] = caplog.records
    assert record.levelno == logging.WARNING
    assert record.getMessage() == (
        "opensearch mget had failed documents: operation=test.operation target=store num_failed=50"
    )


def test_an_mget_without_failed_documents_logs_nothing(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        parse(mget_response(mget_doc("a", {"x": 1}), mget_doc("b", found=False)), ["a", "b"])

    assert caplog.records == []


@pytest.mark.parametrize("found", ["true", 1, None])
def test_an_mget_document_whose_found_is_not_a_boolean_is_a_failure(found: object) -> None:
    doc = {"_id": "a", "found": found, "_source": {}}

    results = parse(mget_response(doc), ["a"])

    assert results == {"a": Failed("unavailable", "store", "DocumentError")}


def test_an_mget_document_without_found_is_a_failure() -> None:
    results = parse(mget_response({"_id": "a"}), ["a"])

    assert results == {"a": Failed("unavailable", "store", "DocumentError")}


@pytest.mark.parametrize(
    "doc",
    [
        "not an object",
        {"_id": "other", "found": True, "_source": {}},  # 要求していない ID
        {"_id": "a", "found": True, "_source": "x"},
    ],
)
def test_a_malformed_mget_document_is_a_failure(doc: object) -> None:
    results = parse({"docs": [doc]}, ["a"])

    assert results == {"a": Failed("unavailable", "store", "DocumentError")}


@pytest.mark.parametrize("response", [{}, {"docs": "x"}, {"docs": []}, []])
def test_an_mget_response_with_a_wrong_number_of_documents_is_a_shape_error(
    response: object,
) -> None:
    with pytest.raises(ResponseShapeError):
        parse(response, ["a"])


def test_a_record_of_another_type_is_not_found_when_a_record_type_is_expected() -> None:
    """ロックの ID を `job_id` として渡されたときに 404 にするため(C 3.2)。"""
    response = mget_response(
        mget_doc("lock-a", {"record_type": "lock"}), mget_doc("job-b", {"record_type": "job"})
    )

    results = parse(response, ["lock-a", "job-b"], expected_record_type="job")

    assert results["lock-a"] == Ok(None)
    assert results["job-b"] == Ok(StoredRecord("job-b", {"record_type": "job"}))


def test_a_document_without_a_source_is_found_with_an_empty_source() -> None:
    """存在確認(`_source: false`)の取得。"""
    response = mget_response(mget_doc("a"))

    assert parse(response, ["a"]) == {"a": Ok(StoredRecord("a", {}))}


# --- Search API の検索の応答(`parse_scored_search`) ---


def test_a_scored_search_keeps_the_score_and_the_highlight_of_each_hit() -> None:
    response = search_response(
        [
            scored_hit("a", {"title": "t"}, score=2, highlight={HIGHLIGHT_FIELD: ["x", "y"]}),
            scored_hit("b", score=None),
        ],
        total=12_345,
    )

    assert parse_scored_search(response, highlight_field=HIGHLIGHT_FIELD) == ScoredPage(
        total=12_345,  # 窓(10,000)を超えても正確
        hits=(
            ScoredHit("a", {"title": "t"}, score=2.0, highlight=("x", "y")),
            ScoredHit("b", {}, score=None, highlight=()),
        ),
    )


def test_a_scored_search_does_not_read_the_sort_values() -> None:
    """`sort` の値(`document_id` を含む)は応答に出さないので、ヒットに持たない。"""
    response = search_response(
        [scored_hit("a", {}, sort=[1.5, 1_700_000_000_000, "SENTINEL-SORT-VALUE"])], total=1
    )

    [parsed_hit] = parse_scored_search(response, highlight_field=HIGHLIGHT_FIELD).hits

    assert parsed_hit == ScoredHit("a", {}, score=1.5, highlight=())
    assert "SENTINEL-SORT-VALUE" not in repr(parsed_hit)


def test_the_highlight_content_is_kept_as_is_without_trimming_or_joining() -> None:
    fragments = [" leading and trailing ", "", "あ" * 1_500]
    response = search_response([scored_hit("a", highlight={HIGHLIGHT_FIELD: fragments})], total=1)

    [parsed_hit] = parse_scored_search(response, highlight_field=HIGHLIGHT_FIELD).hits

    assert parsed_hit.highlight == tuple(fragments)


@pytest.mark.parametrize(
    "highlight",
    [
        None,  # `highlight` キーなし(`extract_failed`・`no_match_size` なし)
        {},
        {"title": ["x"]},  # 対象フィールド以外のキーは読まない
        {"content": ["x"]},  # 親のフィールド名のキーも読まない(対象はサブフィールド)
        {"content.bi": ["x"]},  # `matched_fields` の名前のキーは応答に現れない
        {HIGHLIGHT_FIELD: None},
        {HIGHLIGHT_FIELD: "not an array"},
        {HIGHLIGHT_FIELD: ["x", 1]},  # 一部が文字列でなければ、一部だけを使わず空にする
        {HIGHLIGHT_FIELD: [None]},
        "not an object",
        ["x"],
    ],
)
def test_an_unreadable_highlight_becomes_empty_instead_of_failing_the_search(
    highlight: object,
) -> None:
    response = search_response([scored_hit("a", highlight=highlight)], total=1)

    [parsed_hit] = parse_scored_search(response, highlight_field=HIGHLIGHT_FIELD).hits

    assert parsed_hit.highlight == ()


def test_a_hit_whose_highlight_is_an_explicit_null_has_an_empty_highlight() -> None:
    """`scored_hit` は `None` をキーの欠落にするので、`null` は応答を直接組んで置く。"""
    response = search_response([scored_hit("a")], total=1)
    response["hits"]["hits"][0]["highlight"] = None  # type: ignore[index]

    [parsed_hit] = parse_scored_search(response, highlight_field=HIGHLIGHT_FIELD).hits

    assert parsed_hit.highlight == ()


def test_a_hit_without_a_score_key_has_no_score() -> None:
    response = search_response([hit("a", {})], total=1)

    assert parse_scored_search(response, highlight_field=HIGHLIGHT_FIELD).hits[0].score is None


@pytest.mark.parametrize("score", ["1.5", True, [1.5], {"value": 1}])
def test_a_score_that_is_not_a_number_is_a_shape_error(score: object) -> None:
    with pytest.raises(ResponseShapeError):
        parse_scored_search(
            search_response([scored_hit("a", score=score)], total=1),
            highlight_field=HIGHLIGHT_FIELD,
        )


def test_a_scored_search_without_a_total_is_a_shape_error() -> None:
    with pytest.raises(ResponseShapeError):
        parse_scored_search(search_response([scored_hit("a")]), highlight_field=HIGHLIGHT_FIELD)


def test_a_scored_search_with_a_capped_total_is_a_shape_error() -> None:
    response = with_capped_total(search_response([scored_hit("a")], total=10_000))

    with pytest.raises(ResponseShapeError):
        parse_scored_search(response, highlight_field=HIGHLIGHT_FIELD)


@pytest.mark.parametrize(
    "response",
    [
        search_response([hit("a")], total=1, timed_out=True),
        search_response([hit("a")], total=1, failed_shards=1),
        None,
        [],
        {},
        {"timed_out": False, "hits": {"hits": []}},
        {"timed_out": False, "_shards": {"failed": "0"}, "hits": {"hits": []}},
        {"timed_out": "false", "_shards": {"failed": 0}, "hits": {"hits": []}},
        {"timed_out": False, "_shards": {"failed": 0}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": "x"}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": ["x"], "total": {}}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": [{}], "total": {}}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": [], "total": 5}},
        {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": [{"_id": 1}], "total": {}}},
        {
            "timed_out": False,
            "_shards": {"failed": 0},
            "hits": {"hits": [{"_id": "a", "_source": 1}], "total": {"value": 1}},
        },
    ],
)
def test_a_scored_search_rejects_the_same_responses_as_a_counted_search(response: object) -> None:
    """検証は既存の `parse_counted_search` と共通(部分的な結果・形の異常は使わない)。"""
    with pytest.raises((PartialResponseError, ResponseShapeError)) as counted:
        parse_counted_search(response)

    with pytest.raises(type(counted.value)) as scored:
        parse_scored_search(response, highlight_field=HIGHLIGHT_FIELD)

    if isinstance(counted.value, PartialResponseError):
        assert scored.value.timed_out == counted.value.timed_out  # type: ignore[attr-defined]
