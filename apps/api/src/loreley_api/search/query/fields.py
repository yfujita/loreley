"""検索対象のフィールドと重み、`_source` の絞り込み(SC 3.3・4.3)。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchField:
    name: str
    weight: int


# 重みは仮値で、評価(別タスク)で調整する(S 2.7)。`must`・`should` の両方がこの表から作る。
# フィールドを足すと `q` の最大長(256 コードポイント)の余裕が縮む。`max_clause_count`(1,024)の
# 静的テスト(`tests/search/query/test_fields.py`)が、足したときに再検証を促す。
# `cross_fields` は、全フィールドが同じアナライザのときだけ意図どおりに動く(SC 4.3)。
SEARCH_FIELDS: tuple[SearchField, ...] = (
    SearchField("title", 3),
    SearchField("summary", 2),
    SearchField("content", 1),
)

# SEP-01 は本文を読まない(最大 5 MiB 級)。ハイライトは `_source` の絞り込みと独立に動く(SC 3.3)。
SEARCH_SOURCE_EXCLUDES: tuple[str, ...] = ("content",)

# SEP-02 が読む項目(SC 3.3)。`document_id` は `_id` から取る。
FETCH_SOURCE_INCLUDES: tuple[str, ...] = (
    "source_id",
    "title",
    "url",
    "path",
    "index_status",
    "content",
    "truncated",
)


def boosted_field_names() -> list[str]:
    """`multi_match` の `fields`。重み 1 は接尾辞なし(`title^3`・`summary^2`・`content`)。"""
    return [
        f"{field.name}^{field.weight}" if field.weight != 1 else field.name
        for field in SEARCH_FIELDS
    ]
