"""SEP-03 の応答(S 5.2)。

返さないもの(安全性。S 5.2): `job_id`・`failure_reason`・`stalled`・ロック・`schedule_cron`・TTL・
しきい値・`min_delete_count`・`connector_config`・認証情報・`delete_job`・`updated_at`。
項目を足すときは、`tests/search/routers/test_list_search_sources.py` のキー集合の検査も直す。
"""

from loreley_api.search.schemas.documents import ResponseModel


class SearchLastCrawl(ResponseModel):
    """最新の `crawl` ジョブの要約。`status` は保存値で、`stalled` の導出はしない(S 5.2)。"""

    status: str | None
    started_at: str | None
    finished_at: str | None


class SearchSourceItem(ResponseModel):
    source_id: str
    connector_type: str
    description: str | None
    # `active`・`deleting` 以外の文字列も、そのまま返す(S 5.2)。
    status: str
    document_count: int
    last_crawl: SearchLastCrawl | None
    last_completed_at: str | None


class SearchSourceListResponse(ResponseModel):
    items: list[SearchSourceItem]
