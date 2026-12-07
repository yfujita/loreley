"""SEP-01・SEP-02 の応答(S 3.4・4.2)。S にない項目は足さない。"""

from pydantic import BaseModel, ConfigDict


class ResponseModel(BaseModel):
    """応答の DTO の基底。生成後は変更しない。"""

    model_config = ConfigDict(frozen=True)


class DocumentSearchItem(ResponseModel):
    """SEP-01 の `items[]` の 1 件。`sort` の値・`content` 全文などは返さない(S 3.4)。"""

    document_id: str
    source_id: str
    # 空文字がありうる(S 2.6 の注)。
    title: str
    # 強調の印のないプレーンな文字列。本文がなければ `[]`(S 2.2)。
    digest: list[str]
    summary: str | None
    url: str | None
    path: str | None
    # `indexed`・`extract_failed` 以外の文字列も、そのまま返す(S 2.6)。
    index_status: str
    source_updated_at: str | None
    # 同じ検索の中での相対値。キーワードなしは `null`。
    score: float | None


class DocumentSearchResponse(ResponseModel):
    items: list[DocumentSearchItem]
    # 除外前のヒット数。`items` の件数と一致しないことがある(S 2.2)。
    total: int
    limit: int
    offset: int


class DocumentContentResponse(ResponseModel):
    """SEP-02 の応答。本文を持たない文書(`extract_failed` など)は `content` が `null`(S 4.2)。"""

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
