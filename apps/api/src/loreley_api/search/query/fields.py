"""検索対象のフィールドと重み・段、`_source` の絞り込み(SC 3.3・4.3)。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchField:
    name: str
    weight: int


@dataclass(frozen=True)
class SearchStage:
    """当て方の段 1 つ(サブフィールドと `multi_match` の型・boost)。"""

    sub_field: str
    match_type: str
    boost: int
    operator: str | None = None


# 検索に使うサブフィールド(マッピングの multi-fields の名前)。単語単位と、文字 2-gram。
KUROMOJI = "kuromoji"
BIGRAM = "bi"

# 重みは仮値で、評価(別タスク)で調整する(S 2.7)。どの段もこの表から `fields` を作る。
SEARCH_FIELDS: tuple[SearchField, ...] = (
    SearchField("title", 3),
    SearchField("summary", 2),
    SearchField("content", 1),
)

# boost は BM25 のスコアに掛ける重みで、段の順を常には保証しない(S 3.2)。
# 段やフィールドを足すと語に比例する句が増えるので、`max_clause_count`(1,024)を測り直す(SC 4.9)。
# `cross_fields` は、全フィールドが同じアナライザのときだけ意図どおりに動く(SC 4.3)。
KUROMOJI_PHRASE = SearchStage(KUROMOJI, "phrase", boost=8)
KUROMOJI_ALL_WORDS = SearchStage(KUROMOJI, "cross_fields", boost=4, operator="and")
BIGRAM_PHRASE = SearchStage(BIGRAM, "phrase", boost=2)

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


def boosted_field_names(sub_field: str) -> list[str]:
    """`multi_match` の `fields`。重み 1 は接尾辞なし(`title.bi^3`・`content.bi`)。"""
    return [
        f"{field.name}.{sub_field}^{field.weight}"
        if field.weight != 1
        else f"{field.name}.{sub_field}"
        for field in SEARCH_FIELDS
    ]
