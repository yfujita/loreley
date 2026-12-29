"""SEP-03 データソース一覧(SC 8。SD' 4.5・5.3)。"""

import logging

from loreley_api.common.access import GrantedSourceAccess
from loreley_api.common.concurrency import CATEGORY_SEARCH, BlockingRunner
from loreley_api.common.results import Failed
from loreley_api.infrastructure.opensearch import JobsReader, SearchIndexReader, SourcesReader
from loreley_api.search.base.errors import SearchUnavailableError
from loreley_api.search.base.models import SourceSummary
from loreley_api.search.base.visibility import is_visible
from loreley_api.search.derivation.source_summary import read_source_summary
from loreley_api.search.services.visible_sources import VisibleSourceResolver

logger = logging.getLogger(__name__)


class SourceListService:
    def __init__(
        self,
        *,
        sources: SourcesReader,
        jobs: JobsReader,
        search_index: SearchIndexReader,
        runner: BlockingRunner,
        visible_sources: VisibleSourceResolver,
    ) -> None:
        self._sources = sources
        self._jobs = jobs
        self._search_index = search_index
        self._runner = runner
        self._visible_sources = visible_sources

    async def list_sources(self, granted: GrantedSourceAccess) -> tuple[SourceSummary, ...]:
        """閲覧範囲の中のデータソースを `source_id` の昇順で返す。件数とジョブも、その分だけ読む。

        1 つでも読み取りが失敗したら、全体を `SearchUnavailableError`。

        直列に読み、最初の `Failed` で打ち切る。`run_all` は使わない: 期限が必須で、期限切れの
        `Abandoned` が「リクエスト全体の期限なし」(S 2.7)と衝突しうるため(SD' 4.5)。
        """
        listed = await self._runner.run(CATEGORY_SEARCH, self._sources.list_all)
        if isinstance(listed, Failed):
            raise SearchUnavailableError()
        access = await self._visible_sources.resolve(granted)
        records = sorted(
            (record for record in listed.value if is_visible(record.record_id, access)),
            key=lambda record: record.record_id,
        )
        if not records:
            return ()
        source_ids = [record.record_id for record in records]

        summaries = await self._runner.run(CATEGORY_SEARCH, self._jobs.latest_by_source, source_ids)
        if isinstance(summaries, Failed):
            raise SearchUnavailableError()
        counts = await self._runner.run(
            CATEGORY_SEARCH, self._search_index.count_by_source, source_ids
        )
        if isinstance(counts, Failed):
            raise SearchUnavailableError()

        rows: list[SourceSummary] = []
        for record in records:
            jobs_summary = summaries.value.get(record.record_id)
            latest_crawl = jobs_summary.latest_crawl if jobs_summary is not None else None
            row = read_source_summary(
                record.record_id,
                record.source,
                latest_crawl=latest_crawl.source if latest_crawl is not None else None,
                last_completed_epoch_millis=(
                    jobs_summary.last_completed_epoch_millis if jobs_summary is not None else None
                ),
                document_count=counts.value[record.record_id],
            )
            if isinstance(row, SourceSummary):
                rows.append(row)
                continue
            # 読めなかった値・設定の詳細は出さない(`source_id` と項目名だけ。S 2.6)。
            logger.error(
                "search source has unreadable fields: outcome=excluded source_id=%s fields=%s",
                row.record_id,
                ",".join(row.field_names),
            )
        return tuple(rows)
