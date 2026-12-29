"""検索の本文(OpenSearch の `_search` の body)の組み立て(SEP-01。SC 4.2)。"""

from loreley_api.common.access import SourceAccess
from loreley_api.search.base.models import HighlightMarks, SearchCriteria
from loreley_api.search.query.fields import (
    BIGRAM_PHRASE,
    KUROMOJI_ALL_WORDS,
    KUROMOJI_PHRASE,
    SEARCH_SOURCE_EXCLUDES,
    SearchStage,
    boosted_field_names,
)
from loreley_api.search.query.filters import build_filters
from loreley_api.search.query.highlight import highlight_settings
from loreley_api.search.query.sorting import sort_of


def build_search_body(
    criteria: SearchCriteria, marks: HighlightMarks, access: SourceAccess
) -> dict[str, object]:
    """毎回新しい辞書を返す(定数の辞書を共有して、呼び出し側の変更が次の呼び出しに残らないように)。

    `marks` は省略できない: 既定値を置くと、固定の目印が本番の経路に入りうる(SD' 4.6)。
    `access` も省略できない: 閲覧範囲の当て忘れを、全件の検索にしないため。
    """
    return {
        "query": _query_of(criteria, access),
        "from": criteria.offset,
        "size": criteria.limit,
        # 正確な件数(`total`)のため。上限で切らない(SC 4.9)。
        "track_total_hits": True,
        "_source": {"excludes": list(SEARCH_SOURCE_EXCLUDES)},
        "sort": sort_of(criteria),
        "highlight": highlight_settings(criteria.keyword, marks),
    }


def _query_of(criteria: SearchCriteria, access: SourceAccess) -> dict[str, object]:
    filters = build_filters(criteria, access)
    if criteria.keyword is None:
        # キーワードも絞り込みもなければ全件。`zero_terms_query` は使わない(SC 4.2)。
        return {"bool": {"filter": filters}} if filters else {"match_all": {}}

    # kuromoji の語の AND か、検索語全体の 2-gram のフレーズ(語の区切りに合わない部分一致)。
    either_match: dict[str, object] = {
        "bool": {
            "should": [
                _multi_match(criteria.keyword, KUROMOJI_ALL_WORDS),
                _multi_match(criteria.keyword, BIGRAM_PHRASE),
            ],
            "minimum_should_match": 1,
        }
    }
    clause: dict[str, list[dict[str, object]]] = {
        # `must` を外さない: `should` だけだと必須でなくなり、どちらにも当たらない `q` が全件になる
        # (SC 4.4)。
        "must": [either_match],
        # 同じ語順で並ぶ文書への加点。
        "should": [_multi_match(criteria.keyword, KUROMOJI_PHRASE)],
    }
    if filters:
        clause["filter"] = filters
    return {"bool": clause}


def _multi_match(keyword: str, stage: SearchStage) -> dict[str, object]:
    body: dict[str, object] = {
        "query": keyword,
        "type": stage.match_type,
        "fields": boosted_field_names(stage.sub_field),
        "boost": stage.boost,
    }
    if stage.operator is not None:
        body["operator"] = stage.operator
    return {"multi_match": body}
