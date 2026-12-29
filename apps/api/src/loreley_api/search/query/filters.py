"""フィルタ句(`bool.filter`)を作る関数の並び(SC 4.7・4.10)。"""

from collections.abc import Callable

from loreley_api.common.access import AllSources, SourceAccess
from loreley_api.search.base.models import SearchCriteria
from loreley_api.search.base.visibility import selected_search_targets

type FilterBuilder = Callable[[SearchCriteria, SourceAccess], dict[str, object] | None]


def source_ids_filter(criteria: SearchCriteria, access: SourceAccess) -> dict[str, object] | None:
    """`source_ids` の OR(`terms`)。要求の指定と閲覧範囲の積集合。

    句を作らないのは、閲覧範囲が `all` で指定もないときだけ。`selected` の対象が空でも句を作る
    (何にも一致しない)。存在しない ID は 0 件になる(エラーにしない)。`source_id` は `keyword`
    なので、NFC などの正規化は要らない。
    """
    if not isinstance(access, AllSources):
        return _terms_of(selected_search_targets(criteria.source_ids, access))
    if not criteria.source_ids:
        return None
    return _terms_of(list(criteria.source_ids))


def _terms_of(source_ids: list[str]) -> dict[str, object]:
    return {"terms": {"source_id": source_ids}}


# 条件(文書形式・更新日など)を足すときは、関数を 1 つ足し、`criteria` に値の規則を足す(S 2.3)。
FILTER_BUILDERS: tuple[FilterBuilder, ...] = (source_ids_filter,)


def build_filters(criteria: SearchCriteria, access: SourceAccess) -> list[dict[str, object]]:
    clauses = (build(criteria, access) for build in FILTER_BUILDERS)
    return [clause for clause in clauses if clause is not None]
