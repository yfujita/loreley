"""フィルタ句(`bool.filter`)を作る関数の並び(SC 4.7・4.10)。"""

from collections.abc import Callable

from loreley_api.search.base.models import SearchCriteria

type FilterBuilder = Callable[[SearchCriteria], dict[str, object] | None]


def source_ids_filter(criteria: SearchCriteria) -> dict[str, object] | None:
    """`source_ids` の OR(`terms`)。指定がなければ句を作らない。

    存在しない ID は 0 件になる(エラーにしない)。`source_id` は `keyword` なので、NFC などの
    正規化は要らない。
    """
    if not criteria.source_ids:
        return None
    return {"terms": {"source_id": list(criteria.source_ids)}}


# 条件(文書形式・更新日など)を足すときは、関数を 1 つ足し、`criteria` に値の規則を足す(S 2.3)。
FILTER_BUILDERS: tuple[FilterBuilder, ...] = (source_ids_filter,)


def build_filters(criteria: SearchCriteria) -> list[dict[str, object]]:
    clauses = (build(criteria) for build in FILTER_BUILDERS)
    return [clause for clause in clauses if clause is not None]
