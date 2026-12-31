"""クロールの途中の状態ストアの障害を、クロール全体で通す(crawl-state の 3.3・11章)。

一時的な失敗は、再試行で同じ結果になる。続く失敗は `store_unavailable` で終え、列挙完了の終了通知を
送らず、次のジョブが続きから(実行の記録がなければ新規で)完了できる。
"""

from pathlib import Path

import pytest

from loreley_crawler.common.errors import StoreUnavailableError
from loreley_crawler.infrastructure.indexer_client import FinishOutcome
from tests.crawl.resume_support import FusedStore, World
from tests.crawl.test_resume_kill import WORLDS, WorldFactory, outcome_of, uninterrupted
from tests.fakes.fake_indexer_client import FINISH_CRAWL
from tests.jobs.support import SOURCE_ID

# 新規のクロールが呼ぶ操作。識別子エラーは台本の Connector、転送先の問い合わせは Web だけが起こす。
NEW_CRAWL_OPERATIONS = [
    *(
        ("scripted", operation)
        for operation in (
            "load_run",
            "save_run",
            "add_targets",
            "summarize",
            "take_pending_targets",
            "add_documents",
            "add_invalid_documents",
            "settle_targets",
            "take_pending_documents",
            "settle_documents",
            "list_invalid_documents",
            "find_document_statuses",
            "iterate_document_ids",
        )
    ),
    ("web", "find_target"),
]
# 再開の判定と準備が呼ぶ操作。
RESUME_OPERATIONS = [
    ("scripted", operation)
    for operation in (
        "load_run",
        "summarize",
        "save_run",
        "return_skipped_to_pending",
        "iterate_document_ids",
    )
]
SCENARIOS = [
    *((kind, operation, False) for kind, operation in NEW_CRAWL_OPERATIONS),
    *((kind, operation, True) for kind, operation in RESUME_OPERATIONS),
]


def prepare_world(build: WorldFactory, operations: list[str], *, is_resume: bool) -> World:
    """再開の場合は、途中で止めた実行を残しておく。"""
    world = build()
    if is_resume:
        assert not world.run_attempt(stop_at=len(operations) // 2, resume=False)
        assert SOURCE_ID in world.state.runs
        world.interrupt_for()
    return world


def run_with_fault(
    world: World, operation: str, *, is_resume: bool, times: int | None
) -> FusedStore:
    stores: list[FusedStore] = []

    def prepare(store: FusedStore, _context: object) -> None:
        stores.append(store)
        store.behavior.inject(operation, StoreUnavailableError("down"), times=times)

    assert world.run_attempt(resume=is_resume, prepare=prepare)
    return stores[0]


@pytest.mark.parametrize(("kind", "operation", "is_resume"), SCENARIOS)
def test_a_temporary_store_failure_does_not_change_the_result(
    kind: str, operation: str, is_resume: bool, tmp_path: Path
) -> None:
    with WORLDS[kind](tmp_path) as build:
        expected, operations = uninterrupted(build)
        world = prepare_world(build, operations, is_resume=is_resume)

        store = run_with_fault(world, operation, is_resume=is_resume, times=1)

        assert len(store.behavior.calls_of(operation)) >= 2
        assert world.job_body()["resume"]["mode"] == ("resumed" if is_resume else "new")
        assert outcome_of(world) == expected


@pytest.mark.parametrize(("kind", "operation", "is_resume"), SCENARIOS)
def test_a_lasting_store_failure_stops_the_crawl_without_completing_it(
    kind: str, operation: str, is_resume: bool, tmp_path: Path
) -> None:
    with WORLDS[kind](tmp_path) as build:
        expected, operations = uninterrupted(build)
        world = prepare_world(build, operations, is_resume=is_resume)

        run_with_fault(world, operation, is_resume=is_resume, times=None)

        job = world.job_body()
        assert (job["status"], job["failure_reason"]) == ("failed", "store_unavailable")
        assert FinishOutcome.ENUMERATION_COMPLETED not in [
            call.arguments["outcome"]
            for call in world.indexer.calls_of(FINISH_CRAWL)
            if call.arguments["crawl_id"] == world.last_job_id
        ]
        has_record = SOURCE_ID in world.state.runs
        world.interrupt_for()
        assert world.run_attempt()
        assert world.job_body()["resume"]["mode"] == ("resumed" if has_record else "new")
        assert outcome_of(world) == expected


@pytest.mark.parametrize("times", [1, None])
def test_a_failure_to_remove_the_record_does_not_fail_the_finished_crawl(
    times: int | None, tmp_path: Path
) -> None:
    with WORLDS["scripted"](tmp_path) as build:
        expected, operations = uninterrupted(build)
        world = prepare_world(build, operations, is_resume=False)

        store = run_with_fault(world, "remove_run", is_resume=False, times=times)

        assert store.behavior.calls_of("remove_run")
        assert world.job_body()["status"] == expected.status
        assert {d: stored.content for d, stored in world.indexer.index.items()} == expected.index
        assert (SOURCE_ID in world.state.runs) == (times is None)
        # 消せなかった記録が残っていても、次のクロールは同じ結果で終え、状態を残さない。
        assert world.run_attempt()
        assert outcome_of(world).index == expected.index
        assert world.job_body()["status"] == expected.status
