"""並び順(S 3.3。SC 4.8)。"""

from loreley_api.search.base.models import SearchCriteria


def sort_of(criteria: SearchCriteria) -> list[dict[str, object]]:
    """キーワードあり: `_score` の降順。なし: `source_updated_at` の降順(日付なしは末尾)。

    末尾は常に `document_id` の昇順。同点の並びを固定しないと内部順になり、ページをまたいだ
    取りこぼし・重複が起きる。`sort` パラメータを足すときは、この関数が入力で分岐する。
    """
    primary: dict[str, object] = (
        {"_score": "desc"}
        if criteria.keyword is not None
        else {"source_updated_at": {"order": "desc"}}
    )
    return [primary, {"document_id": {"order": "asc"}}]
