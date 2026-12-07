"""ドメインの型(frozen dataclass。pydantic を使わない)。

応答モデル(`schemas`)とは別で、ルーターが詰め替える(SC 2.4 の条件 2)。`null` を取りうる項目は
`None`。入力の型(`*Criteria`)は検証済みで、`criteria` の関数だけが作る(慣習。SD' 4.5)。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchCriteria:
    """SEP-01 の検証済みの検索条件。"""

    # 前後の空白を除き NFC にした文字列。キーワードなしは `None`。
    keyword: str | None
    source_ids: tuple[str, ...]
    limit: int
    offset: int


@dataclass(frozen=True)
class FetchCriteria:
    """SEP-02 の検証済みの取得条件。"""

    document_id: str
    offset: int
    max_length: int


@dataclass(frozen=True)
class HighlightMarks:
    """ハイライトの目印(SC 5.2)。当たりの位置を `digest` の組み立てに伝えるための内部用の文字列。

    検索 1 回ごとに作り、`query`(`pre_tags`・`post_tags`)と `derivation`(目印を除く)に
    同じ値を渡す。応答・ログに出さない。空文字や同じ値を渡さないのは呼ぶ側の責任(検査しない)。
    """

    start: str
    end: str


@dataclass(frozen=True)
class SearchHit:
    """SEP-01 の `items[]` の 1 件。"""

    document_id: str
    source_id: str
    title: str
    digest: tuple[str, ...]
    summary: str | None
    url: str | None
    path: str | None
    # `indexed`・`extract_failed` 以外の文字列も、そのまま持つ(未知の値を通す。S 2.6)。
    index_status: str
    source_updated_at: str | None
    score: float | None


@dataclass(frozen=True)
class SearchPage:
    """SEP-01 の結果。`total` は除外前のヒット数で、`items` の件数と一致しないことがある。"""

    items: tuple[SearchHit, ...]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True)
class DocumentContent:
    """SEP-02 の結果。本文を持たない文書(`extract_failed` など)は `content` が `None`。"""

    document_id: str
    source_id: str
    title: str
    url: str | None
    path: str | None
    index_status: str
    content: str | None
    offset: int
    length: int
    total_length: int | None
    next_offset: int | None
    truncated: bool


@dataclass(frozen=True)
class LastCrawl:
    """SEP-03 の `last_crawl`。保存値のまま(`stalled` の導出はしない。S 5.2)。"""

    status: str | None
    started_at: str | None
    finished_at: str | None


@dataclass(frozen=True)
class SourceSummary:
    """SEP-03 の `items[]` の 1 件。"""

    source_id: str
    connector_type: str
    description: str | None
    status: str
    document_count: int
    last_crawl: LastCrawl | None
    last_completed_at: str | None


@dataclass(frozen=True)
class UnreadableRecord:
    """契約で非 null の項目が読めない(キーなし・型違い)記録。値は持たない(ログに出さない)。

    一覧では、この記録の行を除外する。SEP-02 では、形の異常として扱う(`services` が決める)。
    """

    # 索引の `_id`(SEP-01・02 は `document_id`、SEP-03 は `source_id`)。
    record_id: str
    # 読めたときだけ。
    source_id: str | None
    # 読めなかった項目名(応答の項目名)。
    field_names: tuple[str, ...]
