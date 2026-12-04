"""削除の再実行(EP-05 の `rerun_of`)が成り立つ削除ジョブか(B 3.5)。

古い削除ジョブからの再実行で、再登録された同じ `source_id` のデータソースを消さないための判定。
データソースが `deleting` かどうかは、`rerun.source_condition_of` で先に確かめる。
`decide_rerun`(EP-10 の `rerunnable`。`crawl` ジョブ用)とは別で、そちらは変えない。
"""

from loreley_api.admin.base.codes import JobStatus


def is_rerunnable_delete_job(
    *, rerun_of: str, latest_delete_job_id: str | None, latest_delete_status: JobStatus | None
) -> bool:
    """`rerun_of` が、そのデータソースの最新の削除ジョブの ID で、保存上 `failed` のときだけ真。

    最新の削除ジョブがない(`None`)・読めない状態(`None`)は偽。リース切れ(保存上は `running`)も
    偽で、先にロックを解放する(EP-08)。
    """
    if latest_delete_job_id is None or latest_delete_job_id != rerun_of:
        return False
    return latest_delete_status is JobStatus.FAILED
