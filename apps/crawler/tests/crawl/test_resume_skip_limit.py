"""連続スキップの上限で失敗した実行の再開(crawl-state の 6.3)。

失敗の前に直近のスキップを書かないと、再開が同じものを数え直して、同じ場所で失敗し続ける。書き出しの
条件は既定値のまま、時計は固定にする(件数でも時間でも書き出されない状況を作る)。
"""

from pathlib import Path

import pytest

from loreley_crawler.common.errors import StoreUnavailableError
from loreley_crawler.connectors.filesystem import FileSystemConnectorType, FileSystemSettings
from loreley_crawler.connectors.interface import ConnectorError, ErrorCategory
from loreley_crawler.crawl import CrawlSettings
from loreley_crawler.crawl_state import DocumentStatus, TargetStatus
from loreley_crawler.documents import DocumentsSettings
from loreley_crawler.infrastructure.indexer_client import FailureType
from tests.connectors.filesystem.support import write_file
from tests.crawl.resume_support import World
from tests.crawl.support import document_id_of
from tests.fakes.fake_connector import FETCH, FakeConnector, FakeConnectorType
from tests.fakes.fake_fs_ops import IS_DIR, SCANDIR, ScriptedFsOps

DEFAULT_LIMIT = CrawlSettings().consecutive_skip_limit
# 上限の 2 回分を超える失敗が並んだ後に、成功する文書がある。
FAILING = tuple(f"bad{i:02d}" for i in range(2 * DEFAULT_LIMIT + 5))
SUCCEEDING = tuple(f"ok{i}" for i in range(3))
DENIED = ConnectorError.of(ErrorCategory.FETCH_PERMISSION_DENIED, "denied")


def failing_documents_world(stage: str) -> World:
    connector = FakeConnector.of({name: name.encode() for name in (*FAILING, *SUCCEEDING)})
    world = World(FakeConnectorType(connector), DocumentsSettings(), settings=CrawlSettings())
    for name in FAILING:
        if stage == "fetch":
            connector.behavior.inject(FETCH, DENIED, key=name, times=None)
        else:
            world.indexer.registration_failures[name] = FailureType.DOCUMENT_REJECTED
    return world


def num_skipped_documents(world: World) -> int:
    return sum(d.status is DocumentStatus.SKIPPED for d in world.state.documents.values())


def num_skipped_targets(world: World) -> int:
    return sum(t.status is TargetStatus.SKIPPED for t in world.state.targets.values())


def failure_of(world: World) -> tuple[str, str | None]:
    job = world.job_body()
    return job["status"], job.get("failure_reason")


@pytest.mark.parametrize("stage", ["fetch", "index"])
def test_each_resume_moves_past_the_documents_that_hit_the_skip_limit(stage: str) -> None:
    world = failing_documents_world(stage)

    progress = []
    for _ in range(2):
        world.run_attempt()
        assert failure_of(world) == ("failed", "skip_limit_exceeded")
        progress.append(num_skipped_documents(world))
    world.run_attempt()

    assert progress == [DEFAULT_LIMIT, 2 * DEFAULT_LIMIT]
    assert world.job_body()["resume"]["mode"] == "resumed"
    assert failure_of(world) == ("succeeded", None)
    assert world.job_body()["registration"]["skipped_count"] == len(FAILING)
    assert set(world.indexer.index) == {document_id_of(name) for name in SUCCEEDING}


def fs_world(root: Path, fs: ScriptedFsOps, limit: int) -> World:
    return World(
        FileSystemConnectorType(fs, FileSystemSettings(), sleep=lambda _secs: None),
        DocumentsSettings(),
        connector_config={"root": str(root)},
        settings=CrawlSettings(consecutive_skip_limit=limit),
    )


def test_each_resume_moves_past_the_directories_that_hit_the_skip_limit(tmp_path: Path) -> None:
    # 上限を、確定待ちを書き出す件数(20)より小さくして、件数での書き出しが起きないようにする。
    limit = 5
    root = tmp_path / "root"
    write_file(root, "ok.txt")
    fs = ScriptedFsOps()
    for i in range(2 * limit + 2):
        write_file(root, f"locked{i:02d}/file.txt")
        fs.behavior.inject(
            SCANDIR, PermissionError(13, "denied"), key=str(root / f"locked{i:02d}"), times=None
        )
    world = fs_world(root, fs, limit)

    progress = []
    for _ in range(2):
        world.run_attempt()
        assert failure_of(world) == ("failed", "enumeration_failed")
        progress.append(num_skipped_targets(world))
    world.run_attempt()

    assert progress == [limit, 2 * limit]
    assert failure_of(world) == ("succeeded", None)
    assert set(world.indexer.index) == {document_id_of("ok.txt")}


def unjudgeable_entries_world(root: Path, directory: str) -> tuple[World, list[str]]:
    """1 つのディレクトリに、上限を超える判定できないエントリと、読める文書がある。"""
    fs = ScriptedFsOps()
    good = [f"{directory}good{i}.txt" for i in range(8)]
    for name in good:
        write_file(root, name)
    for i in range(DEFAULT_LIMIT + 5):
        name = f"{directory}broken{i:02d}.txt"
        write_file(root, name)
        fs.behavior.inject(IS_DIR, PermissionError(13, "denied"), key=str(root / name), times=None)
    return fs_world(root, fs, DEFAULT_LIMIT), good


@pytest.mark.parametrize("directory", ["", "many/"])
def test_a_resume_completes_a_directory_that_hit_the_skip_limit(
    directory: str, tmp_path: Path
) -> None:
    world, good = unjudgeable_entries_world(tmp_path / "root", directory)

    world.run_attempt()
    assert failure_of(world) == ("failed", "enumeration_failed")
    assert num_skipped_targets(world) == 1
    world.run_attempt()

    assert failure_of(world) == ("succeeded", None)
    assert set(world.indexer.index) == {document_id_of(name) for name in good}


@pytest.mark.parametrize("stage", ["fetch", "index"])
def test_a_failure_to_save_keeps_the_skip_limit_as_the_reason(stage: str) -> None:
    world = failing_documents_world(stage)

    world.run_attempt(
        prepare=lambda store, _context: store.behavior.inject(
            "settle_documents", StoreUnavailableError("down"), times=None
        )
    )

    assert failure_of(world) == ("failed", "skip_limit_exceeded")
    assert num_skipped_documents(world) == 0


def test_a_failure_to_save_keeps_the_enumeration_failure_as_the_reason(tmp_path: Path) -> None:
    world, _good = unjudgeable_entries_world(tmp_path / "root", "")

    world.run_attempt(
        prepare=lambda store, _context: store.behavior.inject(
            "settle_targets", StoreUnavailableError("down"), times=None
        )
    )

    assert failure_of(world) == ("failed", "enumeration_failed")
    assert num_skipped_targets(world) == 0
