"""Search のテストが共有する、ドメインの型の作成(既定値つき)。"""

from loreley_api.search.base.models import SearchCriteria


def search_criteria(
    *,
    keyword: str | None = None,
    source_ids: tuple[str, ...] = (),
    limit: int = 10,
    offset: int = 0,
) -> SearchCriteria:
    return SearchCriteria(keyword=keyword, source_ids=source_ids, limit=limit, offset=offset)
