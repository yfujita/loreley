"""CIT-90・CIT-91: クロール中の Crawler の強制終了と、再開(`resume_if_available`)。

目的:
    クロールの途中で Crawler が `SIGKILL` で落ちても、起動し直して再開を指定すると、保存した進捗から
    完了し、文書の欠落・重複・誤削除がないことを、実 OpenSearch・実 Indexer で確かめる。単体テストの
    停止の総当たりは、ストアと Indexer が fake で、プロセスも実際には落ちない。

参照する設計書の章:
    - crawl-state-v0.1.md 5(再開)、6(終了)、7(停止位置ごとの再開)、8(掃除)
    - crawler-architecture-v0.6.md 5.8(起動時の回復)

共通の前提:
    1 回目のクロールを完了させた後、全文書を期限切れ(`ttl` を超える過去の `last_seen_at`)にする。
    2 回目を途中で止めて再開するので、再開が処理済みの文書に `last-seen` を送り直さなければ、
    見つかっている文書が削除される。あわせて 1 件をソースから消し、その 1 件だけは削除されることで、
    「削除の判断が動いていないので何も消えなかった」ではないことを確かめる。
    `compose.test.yaml` の `CHUNK_SIZE=5` により、探索の途中でも 5 件ごとに登録が進む。
"""

from typing import Any

import httpx
import pytest

from crawler_container import kill_crawler, pause_crawler, start_crawler
from support import (
    SEARCH_INDEX,
    CrawlerApi,
    OpenSearchProbe,
    SourceDirectory,
    compute_document_id,
    parse_instant,
    poll_until,
    run_crawl,
    start_job_ok,
    wait_for_job,
    wait_for_lock_released,
)
from web_support import (
    WebSite,
    expire_documents,
    html_page,
    register_web_source,
    respond,
    start_crawl,
)

pytestmark = pytest.mark.usefixtures("restorable_crawler")

# Web: 起点(ソースのディレクトリ)からリンクするページ。`gate` で、応答を返し終えないようにして止める。
PAGES_BEFORE_GATE = [f"p{number:02d}" for number in range(8)]
PAGES_AFTER_GATE = ["p08", "p09"]
GATE_PAGE = "gate"
REMOVED_PAGE = "removed"
START_PAGE = ""
# 応答ヘッダを 1 バイトずつ送り続ける間隔。受信のタイムアウト(3 秒)より短いので、1 要求の期限
# (10 秒)まで Crawler はこの要求を待つ。
GATE_TRICKLE_INTERVAL_SECONDS = 1.0

# FS: ディレクトリごとのファイル数。登録が数十回に分かれ、止める前に終わらない件数にする。
FS_DIRECTORIES = 20
FS_FILES_PER_DIRECTORY = 15
FS_REMOVED_FILE = "removed.txt"
# 止める時点で、状態に登録済みがあること(再開が `last-seen` を送り直す対象になる)を求める件数。
MIN_REGISTERED_BEFORE_KILL = 10

# 途中の状態になるのを待つ上限と間隔。止める前にクロールが終わらないよう、短い間隔で見る。
INTERRUPTION_WAIT_TIMEOUT_SECONDS = 60.0
INTERRUPTION_POLL_INTERVAL_SECONDS = 0.05
CLEANUP_WAIT_TIMEOUT_SECONDS = 30.0
CLEANUP_POLL_INTERVAL_SECONDS = 0.2
# 索引済みの文書を取得する件数の上限(データの件数より多くする)。
LISTING_SIZE = 1_000


def test_web_crawl_killed_midway_is_resumed_without_losing_or_wrongly_deleting_documents(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, source_id: str, web_site: WebSite
) -> None:
    """【何を確認するか】(CIT-90)
    Web のクロールを探索の途中で `SIGKILL` し、起動し直して再開すると、完了し、文書の欠落・重複・
    誤削除がなく、保存した状態が消えること。

    【前提と手順】
    前提: 起点のページが、`p00`〜`p07`・`gate`・`p08`・`p09`・`removed` にリンクする。
    手順:
      1. 1 回目のクロール(13 件)の後、全文書を期限切れにし、起点から `removed` へのリンクを消す。
      2. `gate` が応答を返し終えないようにして 2 回目を起動する。`gate` への要求を観測したら
         Crawler を一時停止し、途中であることを確かめてから `SIGKILL` する。
      3. `gate` を通常の応答に戻し、Crawler を起動し、再開を指定して起動する。

    【期待する結果とその根拠】
    - 手順 2: 実行の記録が `active`、登録済みの文書と未探索の対象がある(crawl-state 2 章)。
    - 起動後: 2 回目のジョブは `failed`(`crawler_restart`)で、何も削除されていない。
    - 手順 3: `resume.mode=resumed` で完了する。索引は `removed` を除く 12 件で、すべて再開の開始より
      後の `last_seen_at` を持つ(5.3。期限切れのまま残らない)。削除は `removed` の 1 件だけ。
      中断前に登録したページは、もう一度要求しない。状態の記録は残らない(6.2・8 章)。
    """
    kept_pages = [START_PAGE, *PAGES_BEFORE_GATE, GATE_PAGE, *PAGES_AFTER_GATE]

    def define_start_page(*linked: str) -> None:
        links = [web_site.url(name) for name in linked]
        web_site.define(START_PAGE, html_page(*links, text="start page"))

    for name in [*kept_pages[1:], REMOVED_PAGE]:
        web_site.define(name, html_page(text=f"page {name} of the site"))
    define_start_page(*kept_pages[1:], REMOVED_PAGE)
    register_web_source(crawler_api, source_id, [web_site.url(START_PAGE)])

    # 1. 1 回目: 全ページを登録し、期限切れにする
    run_crawl(crawler_api, opensearch, source_id)
    expected_urls = {web_site.url(name) for name in kept_pages}
    first_urls = expected_urls | {web_site.url(REMOVED_PAGE)}
    assert set(_indexed_external_ids(opensearch, source_id)) == first_urls
    expire_documents(opensearch, source_id)
    define_start_page(*kept_pages[1:])
    web_site.define(REMOVED_PAGE, respond(404))

    # 2. 2 回目: `gate` で止まっている間に落とす
    num_gate_requests = len(web_site.requests_to(GATE_PAGE))
    web_site.define(GATE_PAGE, respond(trickle_interval_secs=GATE_TRICKLE_INTERVAL_SECONDS))
    interrupted_job_id = start_crawl(crawler_api, source_id)
    poll_until(
        lambda: len(web_site.requests_to(GATE_PAGE)),
        lambda num_requests: num_requests > num_gate_requests,
        timeout_secs=INTERRUPTION_WAIT_TIMEOUT_SECONDS,
        poll_interval_secs=INTERRUPTION_POLL_INTERVAL_SECONDS,
        what="the crawl reaching the gate page",
    )
    # 確かめている間に 1 要求の期限が切れて先へ進まないよう、凍結してから状態を読む。
    pause_crawler()
    _assert_stopped_midway(opensearch, source_id, interrupted_job_id)
    assert opensearch.count_crawl_state(source_id, record_type="target", status="pending") > 0, (
        "the gate page and the pages after it must still be unexplored"
    )
    kill_crawler()
    web_site.define(GATE_PAGE, html_page(text=f"page {GATE_PAGE} of the site"))
    start_crawler()
    _assert_interrupted_by_restart(opensearch, interrupted_job_id, source_id, first_urls)
    num_requests_of_first_page = len(web_site.requests_to("p00"))

    # 3. 再開
    resumed_job = _resume_crawl(crawler_api, opensearch, source_id, interrupted_job_id)

    _assert_completed_by_resume(
        opensearch,
        resumed_job,
        interrupted_job_id=interrupted_job_id,
        expected_external_ids=expected_urls,
    )
    assert len(web_site.requests_to("p00")) == num_requests_of_first_page, (
        "a page registered before the kill must not be requested again"
    )


def test_file_crawl_killed_midway_is_resumed_without_losing_or_wrongly_deleting_documents(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    registered_source: SourceDirectory,
) -> None:
    """【何を確認するか】(CIT-91)
    File System のクロールを途中で `SIGKILL` し、起動し直して再開すると、完了し、文書の欠落・重複・
    誤削除がなく、保存した状態が消えること。

    【前提と手順】
    前提: 20 ディレクトリに 15 件ずつ(300 件)と、直下の `removed.txt`。
    手順:
      1. 1 回目のクロール(301 件)の後、全文書を期限切れにし、`removed.txt` を消す。
      2. 2 回目を起動し、状態の登録済みが 10 件以上になったら Crawler を一時停止して、途中である
         ことを確かめてから `SIGKILL` する。
      3. Crawler を起動し、再開を指定して起動する。

    【期待する結果とその根拠】
    - 手順 2: 実行の記録が `active` で、未処理の文書か未探索のディレクトリがある。
    - 起動後: 2 回目のジョブは `failed`(`crawler_restart`)で、何も削除されていない。
    - 手順 3: `resume.mode=resumed` で完了する。索引は 300 件で、すべて再開の開始より後の
      `last_seen_at` を持つ。削除は `removed.txt` の 1 件だけ。状態の記録は残らない。
    """
    source_id = registered_source.source_id
    relative_paths = [
        f"dir{directory:02d}/file{number:02d}.txt"
        for directory in range(FS_DIRECTORIES)
        for number in range(FS_FILES_PER_DIRECTORY)
    ]
    for path in [*relative_paths, FS_REMOVED_FILE]:
        registered_source.write(path, f"content of {path}\n".encode())

    # 1. 1 回目: 全ファイルを登録し、期限切れにする
    run_crawl(crawler_api, opensearch, source_id)
    first_paths = {*relative_paths, FS_REMOVED_FILE}
    assert set(_indexed_external_ids(opensearch, source_id)) == first_paths
    expire_documents(opensearch, source_id)
    registered_source.remove(FS_REMOVED_FILE)

    # 2. 2 回目: 途中で凍結して、状態を確かめてから落とす
    interrupted_job_id = start_job_ok(
        crawler_api.start_crawl(source_id), job_type="crawl", source_id=source_id
    )

    def count_registered_in_state() -> int:
        run = opensearch.fetch_crawl_run(source_id)
        if run is None or run["job_id"] != interrupted_job_id:
            return 0
        return opensearch.count_crawl_state(source_id, record_type="document", status="registered")

    poll_until(
        count_registered_in_state,
        lambda num_registered: num_registered >= MIN_REGISTERED_BEFORE_KILL,
        timeout_secs=INTERRUPTION_WAIT_TIMEOUT_SECONDS,
        poll_interval_secs=INTERRUPTION_POLL_INTERVAL_SECONDS,
        what=f"the crawl registering {MIN_REGISTERED_BEFORE_KILL} documents",
    )
    pause_crawler()
    _assert_stopped_midway(opensearch, source_id, interrupted_job_id)
    num_unfinished = sum(
        opensearch.count_crawl_state(source_id, record_type=record_type, status="pending")
        for record_type in ("document", "target")
    )
    assert num_unfinished > 0, "the crawl must have unfinished documents or directories"
    kill_crawler()
    start_crawler()
    _assert_interrupted_by_restart(opensearch, interrupted_job_id, source_id, first_paths)

    # 3. 再開
    resumed_job = _resume_crawl(crawler_api, opensearch, source_id, interrupted_job_id)

    _assert_completed_by_resume(
        opensearch,
        resumed_job,
        interrupted_job_id=interrupted_job_id,
        expected_external_ids=set(relative_paths),
    )


def _indexed_external_ids(opensearch: OpenSearchProbe, source_id: str) -> list[str]:
    """索引済みの文書の `external_id`(重複があれば、重複したまま返す)。"""
    hits = opensearch.source_documents(source_id, size=LISTING_SIZE)
    return [hit["_source"]["external_id"] for hit in hits]


def _assert_stopped_midway(opensearch: OpenSearchProbe, source_id: str, job_id: str) -> None:
    """ジョブが実行中で、実行の記録が再開できる状態にあり、一部の文書が登録済みであること。"""
    job = opensearch.fetch_job(job_id)
    assert job is not None and job["status"] == "running", f"the crawl must be running: {job}"
    run = opensearch.fetch_crawl_run(source_id)
    assert run is not None and (run["job_id"], run["status"]) == (job_id, "active"), (
        f"the run of this job must be saved as active: {run}"
    )
    num_registered = opensearch.count_crawl_state(
        source_id, record_type="document", status="registered"
    )
    assert num_registered > 0, "some documents must already be registered"


def _assert_interrupted_by_restart(
    opensearch: OpenSearchProbe, job_id: str, source_id: str, indexed_before: set[str]
) -> None:
    """起動時の回復がジョブを失敗にし、中断したクロールは何も削除していないこと。"""
    job = wait_for_job(opensearch, job_id)
    assert (job["status"], job["failure_reason"]) == ("failed", "crawler_restart"), (
        f"the startup recovery must fail the interrupted job: {job}"
    )
    wait_for_lock_released(opensearch, source_id)
    assert set(_indexed_external_ids(opensearch, source_id)) == indexed_before, (
        "the interrupted crawl must not delete any document"
    )


def _resume_crawl(
    api: CrawlerApi, opensearch: OpenSearchProbe, source_id: str, interrupted_job_id: str
) -> dict[str, Any]:
    """再開を指定して起動し、`succeeded` まで待つ。ジョブ記録を返す。"""
    response: httpx.Response = api.start_crawl(source_id, resume_if_available=True)
    job_id = start_job_ok(response, job_type="crawl", source_id=source_id)
    assert job_id != interrupted_job_id, "the resumed crawl must be a new job"
    job = wait_for_job(opensearch, job_id)
    assert job["status"] == "succeeded", (
        f"the resumed crawl must succeed: status={job['status']} "
        f"failure_reason={job.get('failure_reason')} failure_detail={job.get('failure_detail')}"
    )
    wait_for_lock_released(opensearch, source_id)
    return job


def _assert_completed_by_resume(
    opensearch: OpenSearchProbe,
    job: dict[str, Any],
    *,
    interrupted_job_id: str,
    expected_external_ids: set[str],
) -> None:
    """再開したジョブ `job` が、欠落・重複・誤削除なく完了し、状態を残していないこと。"""
    source_id = job["source_id"]
    resume = job["resume"]
    assert (resume["mode"], resume["run_id"], resume["resumed_from_job_id"], resume["attempt"]) == (
        "resumed",
        interrupted_job_id,
        interrupted_job_id,
        2,
    ), f"the job must resume the interrupted run: {resume}"
    assert resume["inherited_registered_count"] > 0, f"progress must be inherited: {resume}"

    expected_count = len(expected_external_ids)
    registration = job["registration"]
    assert registration["partial"] is False, f"the registration must be final: {registration}"
    assert (registration["enumerated_count"], registration["created_count"]) == (
        expected_count,
        0,
    ), f"every document was already indexed and must be counted once: {registration}"

    # 欠落・重複がない
    external_ids = _indexed_external_ids(opensearch, source_id)
    assert sorted(external_ids) == sorted(expected_external_ids)
    document_ids = {
        compute_document_id(source_id, external_id) for external_id in expected_external_ids
    }
    hits = opensearch.source_documents(source_id, size=LISTING_SIZE)
    assert {hit["_id"] for hit in hits} == document_ids
    # 期限切れのまま残った文書がない(残っていれば、次のクロールで削除される)
    queued_at = parse_instant(job["queued_at"])
    stale = [
        hit["_source"]["external_id"]
        for hit in hits
        if parse_instant(hit["_source"]["last_seen_at"]) < queued_at
    ]
    assert stale == [], f"every document must be seen by the resumed crawl: {stale}"

    # 削除の判断は動き、ソースから消した 1 件だけを消した
    result = opensearch.fetch_deletion_result(job["job_id"])
    assert result is not None and result["status"] == "deleted", f"deletion must run: {result}"
    assert (result["target_count"], result["deleted_count"]) == (1, 1), (
        f"only the removed document may be deleted: {result}"
    )
    interrupted_result = opensearch.fetch_deletion_result(interrupted_job_id)
    assert interrupted_result is None or interrupted_result["status"] != "deleted", (
        f"the interrupted crawl must not delete: {interrupted_result}"
    )

    # 状態は掃除され(ジョブの後の合間に行われる)、検索の索引には混ざらない
    poll_until(
        lambda: opensearch.count_crawl_state(source_id),
        lambda num_records: num_records == 0,
        timeout_secs=CLEANUP_WAIT_TIMEOUT_SECONDS,
        poll_interval_secs=CLEANUP_POLL_INTERVAL_SECONDS,
        what=f"the crawl state of {source_id} being cleaned up",
    )
    aliased = opensearch.request("GET", f"/_alias/{SEARCH_INDEX}").json()
    assert all("crawl-state" not in index_name for index_name in aliased), (
        f"the search alias must not include the crawl state index: {list(aliased)}"
    )
