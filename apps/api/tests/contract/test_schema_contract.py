"""`infra/opensearch/schema/*.json` との契約(C 3.5。C 11章 9)。

`queries.py` が組み立てるクエリのフィルタ・並べ替え・集計の項目が、スキーマで期待の型
(`keyword`・`date`)にマップされていることを確かめる。スキーマを変えるとテストが落ち、
本書(C 3.5)とクエリの更新漏れに気づける。

クエリの本文から項目を取り出して検査するので、`queries.py` に新しい項目を足すと、このテストの
期待表(`EXPECTED_FIELD_TYPES`)の更新が要る。

Search API の本文(`search.query.builder.build_search_body`)は、`bodies_by_index()` に混ぜず
`search_bodies()` に置く。`bodies_by_index()` は Admin 用の不変条件(`content`・`summary` を読まない)
の対象で、Search の本文(`content` を検索・ハイライトする)を混ぜるとその検査が弱まる(SD' 6章 6)。
"""

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from loreley_api.common.access import AllSources
from loreley_api.infrastructure.auth_store.documents import user_to_document
from loreley_api.infrastructure.opensearch import JobListQuery, PageRequest, queries
from loreley_api.infrastructure.opensearch.ports import CountTarget
from loreley_api.search.base.models import HighlightMarks, SearchCriteria
from loreley_api.search.query.builder import build_search_body
from loreley_api.search.query.fields import SEARCH_FIELDS
from loreley_api.search.query.highlight import HIGHLIGHT_FIELD
from tests.fakes.guests import guest_record

SCHEMA_DIR = Path(__file__).resolve().parents[4] / "infra" / "opensearch" / "schema"

PAGE = PageRequest(page=1, items_per_page=25, descending=True)
Body = dict[str, object]

# C 3.5 の表: フィルタ・並べ替え・集計に使う項目の型(索引 → 項目 → 型)。
EXPECTED_FIELD_TYPES: dict[str, dict[str, str]] = {
    "sources": {"source_id": "keyword"},
    "jobs": {
        "record_type": "keyword",
        "source_id": "keyword",
        "job_type": "keyword",
        "status": "keyword",
        "job_id": "keyword",
        "document_id": "keyword",
        "queued_at": "date",
        "finished_at": "date",
        "last_skipped_at": "date",
        "last_detected_at": "date",
    },
    "search-index": {
        "source_id": "keyword",
        "index_status": "keyword",
        "summary_status": "keyword",
        "document_id": "keyword",
        "last_seen_at": "date",
        "indexed_at": "date",
        # Search API(SC 3.5・4.3): 検索・ハイライトの本文(`text`。解析はサブフィールドで行う)と、
        # キーワードなしの並び。
        "title": "text",
        "summary": "text",
        "content": "text",
        "source_updated_at": "date",
    },
}
# `sort` に現れるが、マッピングの項目ではない擬似項目(`_score`)。Admin の本文は使わない。
SORT_PSEUDO_FIELDS = frozenset({"_score"})
EXPECTED_DYNAMIC = {"sources": "strict", "jobs": False, "search-index": "strict"}

# 検索インデックスの全文検索の項目(search-index 4.2〜4.4)。親の項目は `_source` の正本で索引化せず、
# 検索・ハイライトはサブフィールド(名前 → アナライザ)で行う。
SEARCH_INDEX_TEXT_FIELDS = ("title", "summary", "content")
SUB_FIELD_ANALYZERS = {"kuromoji": "ja_kuromoji_analyzer", "bi": "ja_bigram_analyzer"}
# search-index 4.1・4.4。`ja_bigram` に `token_chars` はない(空白・記号も含めて 2-gram を作る)。
EXPECTED_ANALYSIS = {
    "char_filter": {
        "ja_icu_normalizer": {"type": "icu_normalizer", "name": "nfkc_cf", "mode": "compose"}
    },
    "tokenizer": {
        "ja_kuromoji": {
            "type": "kuromoji_tokenizer",
            "mode": "search",
            "discard_compound_token": True,
        },
        "ja_bigram": {"type": "ngram", "min_gram": 2, "max_gram": 2},
    },
    "analyzer": {
        "ja_kuromoji_analyzer": {
            "type": "custom",
            "char_filter": ["ja_icu_normalizer"],
            "tokenizer": "ja_kuromoji",
            "filter": [
                "kuromoji_baseform",
                "kuromoji_part_of_speech",
                "ja_stop",
                "kuromoji_stemmer",
                "lowercase",
            ],
        },
        "ja_bigram_analyzer": {
            "type": "custom",
            "char_filter": ["ja_icu_normalizer"],
            "tokenizer": "ja_bigram",
        },
    },
}

COUNT_TARGETS: tuple[CountTarget, ...] = (
    "document_count",
    "skipped",
    "oversize",
    "extract_failed",
    "summary_pending",
)
JOB_STORE_COUNT_TARGETS = {"skipped", "oversize"}


def bodies_by_index() -> dict[str, list[Body]]:
    """`queries.py` の全ビルダーの出力(索引ごと)。"""
    return {
        "sources": [queries.sources_all_body()],
        "jobs": [
            queries.latest_by_source_body(["a"]),
            queries.jobs_list_body(JobListQuery(page=PAGE)),
            queries.jobs_list_body(
                JobListQuery(page=PAGE, source_id="a", statuses=("queued", "running"))
            ),
            queries.jobs_list_body(JobListQuery(page=PAGE, source_id="a", statuses=("failed",))),
            queries.latest_crawl_id_body("a"),
            queries.skipped_list_body("a", PAGE),
            queries.oversize_list_body("a", PAGE),
            *(
                queries.count_body(target, "a")
                for target in COUNT_TARGETS
                if target in JOB_STORE_COUNT_TARGETS
            ),
        ],
        "search-index": [
            queries.extract_failed_list_body("a", PAGE),
            queries.summary_pending_list_body("a", PAGE),
            queries.count_by_source_body(["a"]),
            queries.existing_ids_body(["d"]),
            *(
                queries.count_body(target, "a")
                for target in COUNT_TARGETS
                if target not in JOB_STORE_COUNT_TARGETS
            ),
        ],
    }


def search_bodies() -> list[Body]:
    """Search API の `build_search_body` の出力(キーワード・`source_ids` の有無の 4 通り)。"""
    return [
        build_search_body(
            SearchCriteria(keyword=keyword, source_ids=source_ids, limit=10, offset=0),
            HighlightMarks(start="\ue0000123456789abcdef", end="\ue0010123456789abcdef"),
            AllSources(),
        )
        for keyword in ("経費精算 手順", None)
        for source_ids in (("docs-share", "wiki"), ())
    ]


def load_mappings(index: str) -> Mapping[str, Mapping[str, object]]:
    schema = json.loads((SCHEMA_DIR / f"{index}.json").read_text(encoding="utf-8"))
    return schema["mappings"]


def mapped_type(index: str, field: str) -> str | None:
    properties = load_mappings(index)["properties"]
    assert isinstance(properties, dict)
    definition = properties.get(field)
    return definition["type"] if definition else None


def collect_field_usages(node: object) -> dict[str, set[str]]:
    """クエリ本文で、フィルタ・並べ替え・集計に使う項目(役割 → 項目名の集合)。

    `_source`(読むだけの項目)と `ids`(`_id` の指定)は、マッピングに依存しないので対象外。
    """
    usages: dict[str, set[str]] = {"filter": set(), "sort": set(), "aggregation": set()}
    _collect(node, usages)
    return usages


def _collect(node: object, usages: dict[str, set[str]]) -> None:
    if isinstance(node, list):
        for item in node:
            _collect(item, usages)
        return
    if not isinstance(node, dict):
        return
    for key, value in node.items():
        if key == "_source":
            continue
        if key in {"term", "terms"} and isinstance(value, dict):
            if "field" in value:  # 集計の `terms`: {"field": ..., "size": ...}
                usages["aggregation"].add(str(value["field"]))
            else:  # クエリの `term`・`terms`: {"<項目>": 値}
                usages["filter"].update(value)
            continue
        if key == "max" and isinstance(value, dict):
            usages["aggregation"].add(str(value["field"]))
            continue
        if key == "sort":
            assert isinstance(value, list)
            for entry in value:
                assert isinstance(entry, dict)
                usages["sort"].update(name for name in entry if name not in SORT_PSEUDO_FIELDS)
            continue
        _collect(value, usages)


# --- スキーマが期待どおりであること ---


@pytest.mark.parametrize("index", sorted(EXPECTED_FIELD_TYPES))
def test_the_fields_used_by_the_queries_are_mapped_with_the_expected_types(index: str) -> None:
    for field, expected_type in EXPECTED_FIELD_TYPES[index].items():
        assert mapped_type(index, field) == expected_type, f"{index}.{field}"


@pytest.mark.parametrize("index", sorted(EXPECTED_DYNAMIC))
def test_the_dynamic_mode_is_the_one_the_queries_assume(index: str) -> None:
    """`dynamic: false` の `loreley-jobs` では、未マップの項目は `_source` からだけ読める。"""
    assert load_mappings(index)["dynamic"] == EXPECTED_DYNAMIC[index]


@pytest.mark.parametrize(
    "index", [name for name, mode in EXPECTED_DYNAMIC.items() if mode == "strict"]
)
def test_the_source_fields_the_queries_read_are_mapped_in_a_strict_index(index: str) -> None:
    """`dynamic: strict` の索引は、未マップの項目を持たない。`_source` の `includes`・`excludes` の
    項目名の綴り誤り(常に欠けて返る・除外できない)に気づく。`dynamic: false` の `loreley-jobs` は、
    未マップでも `_source` から読める。
    """
    properties = load_mappings(index)["properties"]
    assert isinstance(properties, dict)
    included: set[str] = set()
    for body in bodies_by_index()[index]:
        source = body.get("_source")
        if isinstance(source, dict):
            included.update(source.get("includes", []))
            included.update(source.get("excludes", []))

    assert included, "no `_source` field list was found (the check would pass for any name)"
    assert included <= set(properties), sorted(included - set(properties))


def test_the_connector_config_is_not_searchable_and_is_excluded_from_the_listing() -> None:
    properties = load_mappings("sources")["properties"]
    assert isinstance(properties, dict)
    assert properties["connector_config"] == {"type": "object", "enabled": False}
    assert queries.sources_all_body()["_source"] == {"excludes": ["connector_config"]}


# --- クエリがスキーマに沿っていること ---


@pytest.mark.parametrize("index", sorted(EXPECTED_FIELD_TYPES))
def test_every_field_the_queries_filter_sort_or_aggregate_on_is_declared_in_the_contract(
    index: str,
) -> None:
    used: set[str] = set()
    for body in bodies_by_index()[index]:
        for fields in collect_field_usages(body).values():
            used |= fields

    assert used <= set(EXPECTED_FIELD_TYPES[index])
    assert used, "the detector found no field (it would miss every violation)"


@pytest.mark.parametrize("index", sorted(EXPECTED_FIELD_TYPES))
def test_the_queries_use_keyword_for_filters_and_keyword_or_date_for_sorts(index: str) -> None:
    for body in bodies_by_index()[index]:
        usages = collect_field_usages(body)
        for field in usages["filter"]:
            assert mapped_type(index, field) == "keyword", f"filter {index}.{field}"
        for field in usages["sort"]:
            assert mapped_type(index, field) in {"keyword", "date"}, f"sort {index}.{field}"


@pytest.mark.parametrize("index", sorted(EXPECTED_FIELD_TYPES))
def test_the_aggregations_use_keyword_for_terms_and_date_for_max(index: str) -> None:
    for body in bodies_by_index()[index]:
        _check_aggregations(index, body)


def _check_aggregations(index: str, node: object) -> None:
    if isinstance(node, list):
        for item in node:
            _check_aggregations(index, item)
        return
    if not isinstance(node, dict):
        return
    for key, value in node.items():
        if key == "aggs":
            assert isinstance(value, dict)
            for aggregation in value.values():
                _check_aggregation(index, aggregation)
        _check_aggregations(index, value)


def _check_aggregation(index: str, aggregation: object) -> None:
    assert isinstance(aggregation, dict)
    terms = aggregation.get("terms")
    if isinstance(terms, dict):
        assert mapped_type(index, str(terms["field"])) == "keyword"
    maximum = aggregation.get("max")
    if isinstance(maximum, dict):
        assert mapped_type(index, str(maximum["field"])) == "date"


def test_the_aggregation_check_covers_both_terms_and_max() -> None:
    jobs_aggregations = collect_field_usages(queries.latest_by_source_body(["a"]))["aggregation"]

    assert jobs_aggregations == {"source_id", "finished_at"}


def test_no_query_reads_the_body_text_or_the_summary() -> None:
    """`content`・`summary` は読まない(C 3.6)。`_source` の項目名にも現れない。"""
    forbidden = {"content", "summary", "connector_config", "finish_notice"}
    for bodies in bodies_by_index().values():
        for body in bodies:
            source = body.get("_source")
            includes = source.get("includes", []) if isinstance(source, dict) else []
            assert forbidden.isdisjoint(includes)


# --- Search API の本文(SC 13.2。SD' 6章 6) ---


def collect_text_field_usages(node: object) -> dict[str, set[str]]:
    """Search の本文で、全文検索・ハイライトに使う項目(役割 → 項目のパスの集合)。

    `multi_match.fields` の各要素は `title^3` のように重みの接尾辞を持つので、`^` 以降を除く。
    `highlight.fields` は、辞書のキーが項目名で、値に `matched_fields` を持てる。`match`・
    `match_phrase`(`highlight_query` の中を含む)は、辞書のキーが項目名。
    """
    usages: dict[str, set[str]] = {
        "multi_match": set(),
        "match": set(),
        "highlight": set(),
        "matched_fields": set(),
    }
    _collect_text_fields(node, usages)
    return usages


def _collect_text_fields(node: object, usages: dict[str, set[str]]) -> None:
    if isinstance(node, list):
        for item in node:
            _collect_text_fields(item, usages)
        return
    if not isinstance(node, dict):
        return
    for key, value in node.items():
        if key == "multi_match" and isinstance(value, dict):
            usages["multi_match"].update(str(field).split("^")[0] for field in value["fields"])
            continue
        if key in {"match", "match_phrase"} and isinstance(value, dict):
            usages["match"].update(value)
            continue
        if key == "highlight" and isinstance(value, dict):
            usages["highlight"].update(value["fields"])
            for settings in value["fields"].values():
                usages["matched_fields"].update(settings.get("matched_fields", []))
        _collect_text_fields(value, usages)


def mapped_property(index: str, field: str) -> Mapping[str, object]:
    properties = load_mappings(index)["properties"]
    assert isinstance(properties, dict)
    return properties[field]


def mapped_sub_field(index: str, path: str) -> Mapping[str, object] | None:
    """`<親>.<サブフィールド>` の定義。親の項目のパスや、定義にないサブフィールドは `None`。"""
    parent, _, sub_field_name = path.partition(".")
    sub_fields = mapped_property(index, parent).get("fields", {})
    assert isinstance(sub_fields, dict)
    return sub_fields.get(sub_field_name)


@pytest.mark.parametrize("field", SEARCH_INDEX_TEXT_FIELDS)
def test_a_text_field_of_the_search_index_is_analyzed_only_in_its_sub_fields(field: str) -> None:
    assert mapped_property("search-index", field) == {
        "type": "text",
        "index": False,
        "fields": {
            name: {"type": "text", "analyzer": analyzer, "index_options": "offsets"}
            for name, analyzer in SUB_FIELD_ANALYZERS.items()
        },
    }


def test_the_search_index_defines_the_japanese_analyzers() -> None:
    schema = json.loads((SCHEMA_DIR / "search-index.json").read_text(encoding="utf-8"))

    assert schema["settings"]["analysis"] == EXPECTED_ANALYSIS


def test_the_search_bodies_cover_both_shapes() -> None:
    """キーワードの有無と `source_ids` の有無の 4 通りが、検査の対象になっている。"""
    queries = [body["query"] for body in search_bodies()]

    assert len(queries) == 4
    assert {"match_all": {}} in queries
    assert sum(1 for query in queries if "must" in query.get("bool", {})) == 2
    assert sum(1 for query in queries if "filter" in query.get("bool", {})) == 2


def test_the_search_bodies_search_the_declared_fields_and_highlight_one_field() -> None:
    searched: set[str] = set()
    for body in search_bodies():
        usages = collect_text_field_usages(body)
        searched |= usages["multi_match"]
        # ハイライトはキーワードの有無を問わず付く(SC 5.3)。
        assert usages["highlight"] == {HIGHLIGHT_FIELD}

    # 空振りしていない(サブフィールド名を除いた項目名が、`SEARCH_FIELDS` と一致する)。
    assert {path.split(".")[0] for path in searched} == {field.name for field in SEARCH_FIELDS}


def test_the_paths_the_search_bodies_search_and_highlight_are_indexed_sub_fields() -> None:
    paths: set[str] = set()
    for body in search_bodies():
        for role_paths in collect_text_field_usages(body).values():
            paths |= role_paths

    for path in paths:
        definition = mapped_sub_field("search-index", path)
        # `offsets` は、unified ハイライタが本文を再解析しないための前提(SAPI-F-3)。
        assert definition is not None, path
        assert definition["analyzer"] == SUB_FIELD_ANALYZERS[path.partition(".")[2]], path
        assert definition["index_options"] == "offsets", path


def test_the_search_bodies_filter_on_keyword_and_sort_on_keyword_or_date() -> None:
    filters: set[str] = set()
    sorts: set[str] = set()
    for body in search_bodies():
        usages = collect_field_usages(body)
        filters |= usages["filter"]
        sorts |= usages["sort"]
        assert usages["aggregation"] == set()

    assert filters == {"source_id"}
    assert sorts == {"source_updated_at", "document_id"}  # `_score` は擬似項目なので除く
    for field in filters:
        assert mapped_type("search-index", field) == "keyword", field
    for field in sorts:
        assert mapped_type("search-index", field) in {"keyword", "date"}, field
        assert field in EXPECTED_FIELD_TYPES["search-index"], field


def test_the_search_bodies_exclude_the_body_text_and_the_excluded_field_is_mapped() -> None:
    """SEP-01 は `content` を読まない(`excludes`)。項目名がマッピングにあること(綴り誤りの検出)。"""
    properties = load_mappings("search-index")["properties"]
    assert isinstance(properties, dict)
    for body in search_bodies():
        assert body["_source"] == {"excludes": ["content"]}
        assert set(body["_source"]["excludes"]) <= set(properties)


def test_the_search_index_is_strict_so_that_a_misspelled_field_cannot_be_written() -> None:
    assert load_mappings("search-index")["dynamic"] == "strict"


def test_the_sort_pseudo_field_filter_does_not_hide_a_mapped_field_in_a_sort() -> None:
    """`_score` だけを除く。ほかの項目(マッピングにないもの)は集計に残り、型の検査で落ちる。"""
    body = {"sort": [{"_score": "desc"}, {"typo_field": "asc"}]}

    assert collect_field_usages(body)["sort"] == {"typo_field"}
    assert mapped_type("search-index", "typo_field") is None


def test_the_text_field_detector_reads_every_place_that_names_a_text_field() -> None:
    body = {
        "query": {
            "bool": {
                "must": [{"multi_match": {"query": "x", "fields": ["a.k^3", "b^2", "c"]}}],
                "should": [{"multi_match": {"query": "x", "fields": ["a.k^3"]}}],
            }
        },
        "highlight": {
            "fields": {"d": {"matched_fields": ["e"]}},
            "highlight_query": {
                "bool": {"should": [{"match": {"f": "x"}}, {"match_phrase": {"g": "x"}}]}
            },
            "type": "unified",
        },
    }

    assert collect_text_field_usages(body) == {
        "multi_match": {"a.k", "b", "c"},
        "match": {"f", "g"},
        "highlight": {"d"},
        "matched_fields": {"e"},
    }


def test_only_a_declared_sub_field_is_resolved_as_a_sub_field() -> None:
    assert mapped_sub_field("search-index", "content.bi") is not None
    assert mapped_sub_field("search-index", "content") is None
    assert mapped_sub_field("search-index", "content.typo") is None


def test_admin_bodies_do_not_contain_the_search_only_pseudo_field_or_text_fields() -> None:
    """`bodies_by_index()` に Search の本文を混ぜていない(Admin の不変条件が弱まっていない)。"""
    for bodies in bodies_by_index().values():
        for body in bodies:
            assert "highlight" not in body
            assert not any(collect_text_field_usages(body).values())
            assert "_score" not in str(body.get("sort", ""))


# --- 検出器の自己テスト(合成のクエリ) ---


def test_the_detector_finds_fields_in_nested_clauses_and_aggregations() -> None:
    body = {
        "query": {
            "bool": {"filter": [{"term": {"a": 1}}, {"terms": {"b": [1]}}, {"ids": {"values": []}}]}
        },
        "sort": [{"c": "asc"}, {"d": "desc"}],
        "_source": {"includes": ["not_a_filter_field"]},
        "aggs": {
            "x": {
                "terms": {"field": "e", "size": 3},
                "aggs": {"y": {"max": {"field": "f"}}, "z": {"top_hits": {"sort": [{"g": "asc"}]}}},
            }
        },
    }

    assert collect_field_usages(body) == {
        "filter": {"a", "b"},
        "sort": {"c", "d", "g"},
        "aggregation": {"e", "f"},
    }


def test_an_unmapped_field_has_no_type() -> None:
    """`dynamic: false` の `loreley-jobs` の `failure_reason` は検索に使えない(`_source` だけ)。"""
    assert mapped_type("jobs", "failure_reason") is None


def test_the_bodies_cover_every_query_builder() -> None:
    """ビルダーを足したのに、この契約テストの対象に入れ忘れることを防ぐ。"""
    builders = {
        name for name in dir(queries) if name.endswith("_body") and not name.startswith("_")
    }
    assert builders == {
        "sources_all_body",
        "latest_by_source_body",
        "jobs_list_body",
        "latest_crawl_id_body",
        "skipped_list_body",
        "oversize_list_body",
        "extract_failed_list_body",
        "summary_pending_list_body",
        "count_by_source_body",
        "count_body",
        "existing_ids_body",
    }


def test_every_field_written_to_a_user_document_is_mapped_in_the_strict_index() -> None:
    """guest の文書は、利用者の項目をすべて持つ。"""
    mappings = load_mappings("users")

    assert mappings["dynamic"] == "strict"
    assert set(user_to_document(guest_record())) <= set(mappings["properties"])
