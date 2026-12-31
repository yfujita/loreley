"""再開で処理し直す、前にスキップした文書・対象の扱い(crawl-state の 5.6)。

再試行の失敗は連続スキップに数えない。代わりに、データソースに届くことを確かめる。
"""

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

from loreley_crawler.connectors.filesystem import FileSystemConnectorType, FileSystemSettings
from loreley_crawler.connectors.interface import ConnectorError, ErrorCategory
from loreley_crawler.connectors.registry import WEB
from loreley_crawler.documents import DocumentsSettings
from loreley_crawler.infrastructure.indexer_client import FailureType
from tests.connectors.filesystem.support import write_file
from tests.connectors.web.site_support import connector_type as web_connector_type
from tests.connectors.web.site_support import error_status, html, reply, site
from tests.crawl.resume_support import SMALL_SETTINGS, World
from tests.crawl.support import document_id_of
from tests.fakes.fake_connector import CHECK_SOURCE, FETCH, FakeConnector, FakeConnectorType
from tests.fakes.fake_fs_ops import OPEN, SCANDIR, ScriptedFsOps

LIMIT = 3
# 上限(3)以上の失敗を、成功と交互に置く。最初の試行は失敗せず、調べ直すと失敗だけが並ぶ。
FAILING = ("d00", "d02", "d04", "d06")
FILES = {f"d{i:02d}": f"d{i:02d}".encode() for i in range(8)}
DENIED = ConnectorError.of(ErrorCategory.FETCH_PERMISSION_DENIED, "denied")


def limited(world: World) -> World:
    world.settings = replace(SMALL_SETTINGS, consecutive_skip_limit=LIMIT)
    return world


def fetch_world(failing: Sequence[str] = FAILING) -> World:
    connector = FakeConnector.of(FILES)
    for name in failing:
        connector.behavior.inject(FETCH, DENIED, key=name, times=None)
    return limited(World(FakeConnectorType(connector), DocumentsSettings()))


def connector_of(world: World) -> FakeConnector:
    connector = world.connector_type.connector
    assert isinstance(connector, FakeConnector)
    return connector


def cancel_before_the_finish_notice(world: World) -> None:
    """すべてを処理して保存した後、終了通知の前に取り消す(残るのは再試行だけになる)。"""
    world.run_attempt(
        prepare=lambda store, context: store.behavior.before(
            "iterate_document_ids",
            lambda: world.jobs.cancel_requests.request(context.job_id),
        )
    )
    assert world.job_body()["status"] == "cancelled"


def cancel_at_fetch(world: World, name: str) -> None:
    connector_of(world).behavior.before(
        FETCH, lambda: world.jobs.cancel_requests.request(world.last_job_id), key=name
    )


def pending_documents(world: World) -> list:
    return [d for d in world.state.documents.values() if d.status.value == "pending"]


def num_source_checks(world: World) -> int:
    return len(connector_of(world).behavior.calls_of(CHECK_SOURCE))


def assert_completed_with_skips(world: World, num_skipped: int) -> None:
    job = world.job_body()
    assert (job["status"], job.get("failure_reason")) == ("succeeded", None)
    assert job["registration"]["skipped_count"] == num_skipped
    assert world.indexer.judgements[-1].verdict == "deleted"
    assert len(world.indexer.judgements[-1].skipped_ids) == num_skipped


def test_retried_documents_that_still_fail_do_not_count_as_consecutive_skips() -> None:
    world = fetch_world()
    cancel_before_the_finish_notice(world)

    world.run_attempt()

    assert world.job_body()["resume"]["mode"] == "resumed"
    assert_completed_with_skips(world, len(FAILING))
    # 上限の件数ごとと、完了の前に確かめる。
    assert num_source_checks(world) == 2


def test_retried_documents_that_the_indexer_still_rejects_do_not_count() -> None:
    world = fetch_world(failing=())
    for name in FAILING:
        world.indexer.registration_failures[name] = FailureType.DOCUMENT_REJECTED
    cancel_before_the_finish_notice(world)

    world.run_attempt()

    assert world.job_body()["resume"]["mode"] == "resumed"
    assert_completed_with_skips(world, len(FAILING))


def test_the_retry_marks_survive_another_interruption() -> None:
    world = fetch_world()
    cancel_before_the_finish_notice(world)
    cancel_at_fetch(world, "d00")  # 戻した後、どれも確定しないうちに止める。
    world.run_attempt()
    assert world.job_body()["status"] == "cancelled"
    assert all(d.is_retry for d in world.state.documents.values() if d.status.value == "pending")

    world.run_attempt()

    assert_completed_with_skips(world, len(FAILING))


def test_a_new_crawl_counts_the_same_failures() -> None:
    world = fetch_world(failing=("d00", "d01", "d02"))

    world.run_attempt()

    assert world.job_body()["failure_reason"] == "skip_limit_exceeded"
    assert num_source_checks(world) == 0


def test_documents_returned_because_they_were_not_found_are_counted_as_usual() -> None:
    world = fetch_world(failing=())
    cancel_before_the_finish_notice(world)
    for name in ("d00", "d01", "d02"):
        del world.indexer.index[document_id_of(name)]
        connector_of(world).behavior.inject(FETCH, DENIED, key=name, times=None)

    world.run_attempt()

    assert world.job_body()["failure_reason"] == "skip_limit_exceeded"


def test_an_outage_is_found_while_only_retries_are_failing() -> None:
    world = fetch_world()
    cancel_before_the_finish_notice(world)
    connector = connector_of(world)
    connector.behavior.inject(
        CHECK_SOURCE, ConnectorError.of(ErrorCategory.SOURCE_UNREACHABLE, "down"), times=None
    )
    connector.fetch_calls.clear()

    world.run_attempt()

    job = world.job_body()
    assert (job["status"], job["failure_reason"]) == ("failed", "enumeration_failed")
    assert len(connector.fetch_calls) == LIMIT
    assert world.indexer.judgements == []
    assert world.state.runs["docs"][0].status.value == "active"


def test_an_outage_with_few_remaining_items_does_not_complete_a_resumed_crawl() -> None:
    world = fetch_world(failing=())
    cancel_at_fetch(world, "d06")
    world.run_attempt()
    connector = connector_of(world)
    for name in ("d06", "d07"):
        connector.behavior.inject(FETCH, DENIED, key=name, times=None)
    connector.behavior.inject(
        CHECK_SOURCE, ConnectorError.of(ErrorCategory.SOURCE_UNREACHABLE, "down")
    )

    world.run_attempt()

    assert world.job_body()["failure_reason"] == "enumeration_failed"
    assert world.indexer.judgements == []


# --- 列挙の側(実物の Connector) ---


def assert_resumed_past_the_limit(world: World, num_enumeration_skips: int) -> None:
    job = world.job_body()
    assert (job["status"], job.get("failure_reason")) == ("succeeded", None)
    (skips,) = [w for w in job["warnings"] if w["code"] == "enumeration_errors_skipped"]
    assert skips["count"] == num_enumeration_skips
    assert world.indexer.judgements[-1].verdict == "deleted"


def attempt_then_resume(world: World, between: Callable[[], None] = lambda: None) -> None:
    """最初の試行は打ち切りの上限を大きくして、終了通知の前まで進める。"""
    world.settings = replace(SMALL_SETTINGS, consecutive_skip_limit=100)
    cancel_before_the_finish_notice(world)
    limited(world)
    between()
    world.run_attempt()


def fs_world(root: Path, fs: ScriptedFsOps) -> World:
    return World(
        FileSystemConnectorType(fs, FileSystemSettings(), sleep=lambda _secs: None),
        DocumentsSettings(),
        connector_config={"root": str(root)},
    )


def test_unreadable_directories_and_files_do_not_stop_a_resumed_fs_crawl(tmp_path: Path) -> None:
    root = tmp_path / "root"
    fs = ScriptedFsOps()
    for i in range(4):
        write_file(root, f"ok{i}/file.txt")
        write_file(root, f"locked{i}/file.txt")
        write_file(root, f"ok{i}/unreadable.txt")
        fs.behavior.inject(
            SCANDIR, PermissionError(13, "denied"), key=str(root / f"locked{i}"), times=None
        )
        fs.behavior.inject(
            OPEN,
            PermissionError(13, "denied"),
            key=str(root / f"ok{i}/unreadable.txt"),
            times=None,
        )
    world = fs_world(root, fs)

    attempt_then_resume(world)

    assert_resumed_past_the_limit(world, 4)
    assert world.job_body()["registration"]["skipped_count"] == 4


FORBIDDEN_PAGES = tuple(f"/no{i}" for i in range(4))


def web_world(start_url: str) -> World:
    return World(
        web_connector_type(),
        DocumentsSettings(),
        connector_key=WEB,
        connector_config={"start_urls": [start_url]},
    )


def forbidding_site() -> dict:
    pages = {"/": html(*(f"/ok{i}" for i in range(4)), *FORBIDDEN_PAGES)}
    pages |= {f"/ok{i}": html() for i in range(4)}
    pages |= {path: error_status("403 Forbidden") for path in FORBIDDEN_PAGES}
    return pages


def test_forbidden_pages_do_not_stop_a_resumed_web_crawl() -> None:
    with site(forbidding_site()) as web_site:
        world = web_world(web_site.url("/"))

        attempt_then_resume(world)

    assert_resumed_past_the_limit(world, len(FORBIDDEN_PAGES))


def test_a_site_that_is_down_at_the_resume_changes_nothing() -> None:
    with site(forbidding_site()) as web_site:
        world = web_world(web_site.url("/"))

        def take_the_site_down() -> None:
            for path in web_site.pages:
                web_site.pages[path] = error_status("503 Service Unavailable")

        world.settings = replace(SMALL_SETTINGS, consecutive_skip_limit=100)
        cancel_before_the_finish_notice(world)
        run = world.state.runs["docs"]
        take_the_site_down()

        world.run_attempt()

    job = world.job_body()
    assert (job["status"], job["failure_reason"]) == ("failed", "enumeration_failed")
    assert world.state.runs["docs"] == run
    assert world.indexer.judgements == []


def test_a_site_that_goes_down_during_the_retries_does_not_complete() -> None:
    with site(forbidding_site()) as web_site:
        world = web_world(web_site.url("/"))

        def take_the_site_down_after_the_first_request() -> None:
            start_page = web_site.pages["/"]

            def serve_once(exchange: object) -> None:
                for path in web_site.pages:
                    web_site.pages[path] = error_status("503 Service Unavailable")
                start_page(exchange)

            web_site.pages["/"] = serve_once

        attempt_then_resume(world, take_the_site_down_after_the_first_request)
        num_requests = Counter(web_site.requested_paths)

    # 再開では、上限の件数を調べ直したら停止に気づき、残りは要求しない(最初の試行の 1 回だけ)。
    assert [num_requests[path] > 1 for path in FORBIDDEN_PAGES] == [True] * LIMIT + [False]
    job = world.job_body()
    assert (job["status"], job["failure_reason"]) == ("failed", "enumeration_failed")
    assert world.indexer.judgements == []


# --- 強制削除を指定した再開(crawl-state の 5.6) ---


def forced_attempt_then_resume(world: World, between: Callable[[], None] = lambda: None) -> None:
    world.run_attempt(
        force_delete=True,
        prepare=lambda store, context: store.behavior.before(
            "iterate_document_ids",
            lambda: world.jobs.cancel_requests.request(context.job_id),
        ),
    )
    assert world.job_body()["status"] == "cancelled"
    between()
    world.run_attempt(force_delete=True)
    assert world.job_body()["resume"]["mode"] == "resumed"


def test_a_forced_resume_does_not_complete_while_a_target_is_still_unreadable() -> None:
    # 起点は正常で、配下の 1 ページだけが止まり続ける。その先の古い文書は、期限を過ぎている。
    pages = {"/": html("/ok", "/broken"), "/ok": html()}
    pages["/broken"] = error_status("503 Service Unavailable")
    with site(pages) as web_site:
        world = web_world(web_site.url("/"))
        world.seed_indexed("behind-the-broken-page", "old-document")

        forced_attempt_then_resume(world)

    job = world.job_body()
    assert (job["status"], job["failure_reason"]) == ("failed", "enumeration_failed")
    assert "強制削除" in job["failure_detail"]
    assert "old-document" in world.indexer.index
    assert world.indexer.judgements == []
    assert world.state.runs["docs"][0].status.value == "active"


def test_a_forced_resume_completes_when_the_skipped_target_has_recovered() -> None:
    pages = {"/": html("/ok", "/broken"), "/ok": html()}
    pages["/broken"] = error_status("503 Service Unavailable")
    with site(pages) as web_site:
        world = web_world(web_site.url("/"))

        forced_attempt_then_resume(world, lambda: web_site.pages.__setitem__("/broken", html()))

    assert world.job_body()["status"] == "succeeded"
    assert world.indexer.judgements[-1].verdict == "deleted"


def test_a_forced_resume_completes_when_only_documents_are_skipped() -> None:
    # 文書のスキップは終了通知の除外に入るので、削除から守られる。
    world = fetch_world()

    forced_attempt_then_resume(world)

    assert_completed_with_skips(world, len(FAILING))


def test_a_forced_resume_counts_a_retry_that_max_pages_left_unchecked() -> None:
    # 別ホストの robots.txt が読めない対象は要求数に入らないので、再開では調べ直す前に打ち切る。
    robots_down = {"/robots.txt": error_status("503 Service Unavailable")}
    with site(robots_down) as other:
        pages = {"/": html(other.url("/x", host="other.test"), "/a", "/b", "/c")}
        pages |= {path: html() for path in ("/a", "/b", "/c")}
        with site(pages) as main:
            world = web_world(main.url("/"))
            world.connector_config |= {
                "max_pages": 3,
                "include_prefixes": [main.url("/"), other.url("/", host="other.test")],
            }
            world.seed_source()
            world.seed_indexed("behind-the-unchecked-page", "old-document")

            forced_attempt_then_resume(world)

    job = world.job_body()
    assert (job["status"], job["failure_reason"]) == ("failed", "enumeration_failed")
    assert "old-document" in world.indexer.index


# --- 中断の間の変化 ---


def test_a_document_that_shrank_during_the_interruption_is_registered() -> None:
    pages = {"/": html("/a.pdf"), "/a.pdf": reply(b"x" * 500, content_type="application/pdf")}
    with site(pages) as web_site:
        world = web_world(web_site.url("/"))
        world.documents_settings = DocumentsSettings(max_raw_bytes=200)
        world.run_attempt(
            prepare=lambda store, context: store.behavior.before(
                "take_pending_documents",
                lambda: world.jobs.cancel_requests.request(context.job_id),
            )
        )
        assert world.job_body()["status"] == "cancelled"
        assert [d.document.size_hint for d in pending_documents(world)].count(500) == 1
        web_site.pages["/a.pdf"] = reply(b"y" * 100, content_type="application/pdf")

        world.run_attempt()

    job = world.job_body()
    assert (job["status"], job["resume"]["mode"]) == ("succeeded", "resumed")
    assert job["registration"]["oversize_count"] == 0
    assert b"y" * 100 in [d.content for d in world.indexer.index.values()]


def test_missing_pending_documents_fail_the_crawl_instead_of_looping() -> None:
    world = fetch_world(failing=())
    world.settings = replace(world.settings, chunk_size=1)

    world.run_attempt(
        prepare=lambda store, context: store.behavior.before(
            "take_pending_documents", world.state.documents.clear
        )
    )

    job = world.job_body()
    assert (job["status"], job["failure_reason"]) == ("failed", "internal_error")
    assert "クロール状態の不整合" in job["failure_detail"]
    assert world.indexer.judgements == []
