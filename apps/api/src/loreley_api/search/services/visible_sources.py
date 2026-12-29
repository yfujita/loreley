"""利用者に保存した権限を、いま有効な閲覧範囲にする(認証・認可の設計書 12.1)。

SEP-01〜03 は、必ずここを通した結果で絞り込む。
"""

from collections.abc import Collection

from loreley_api.common.access import (
    AllSources,
    GrantedSourceAccess,
    GrantedSources,
    SelectedSources,
    SourceAccess,
)
from loreley_api.common.concurrency import CATEGORY_SEARCH, BlockingRunner
from loreley_api.common.results import Failed
from loreley_api.infrastructure.opensearch import SourcesReader
from loreley_api.search.base.errors import SearchUnavailableError


class VisibleSourceResolver:
    def __init__(self, *, sources: SourcesReader, runner: BlockingRunner) -> None:
        self._sources = sources
        self._runner = runner

    async def resolve(
        self, granted: GrantedSourceAccess, *, candidates: Collection[str] | None = None
    ) -> SourceAccess:
        """`candidates` は判定が要る `source_id`(`None` は権限の全部)。結果はその範囲だけになる。

        現在の `registration_id` は、refresh を待たない読み取り(`mget`)で毎回確かめる。読めなければ
        `SearchUnavailableError`(許可にしない)。
        """
        if isinstance(granted, AllSources):
            return granted
        grants = frozenset(
            grant for grant in granted.grants if candidates is None or grant.source_id in candidates
        )
        if not grants:
            return SelectedSources(frozenset())
        result = await self._runner.run(
            CATEGORY_SEARCH,
            self._sources.get_registrations,
            sorted(grant.source_id for grant in grants),
        )
        if isinstance(result, Failed):
            raise SearchUnavailableError()
        return GrantedSources(grants).effective(result.value)
