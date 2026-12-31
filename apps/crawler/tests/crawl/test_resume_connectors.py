"""実物の Connector(FS・Web)で、中断の間にソースが変わる場合などの再開。"""

import shutil
from pathlib import Path
from typing import Any

from loreley_crawler.connectors.filesystem import FileSystemConnectorType, FileSystemSettings
from loreley_crawler.connectors.registry import WEB
from loreley_crawler.crawl_state import TargetStatus
from loreley_crawler.documents import DocumentsSettings
from tests.connectors.filesystem.support import write_file
from tests.connectors.web.site_support import connector_type as web_connector_type
from tests.connectors.web.site_support import html, site
from tests.crawl.resume_support import World
from tests.crawl.support import document_id_of
from tests.fakes.fake_fs_ops import OPEN, SCANDIR, ScriptedFsOps


def fs_world(root: Path, fs: ScriptedFsOps, **config: Any) -> World:
    return World(
        FileSystemConnectorType(fs, FileSystemSettings(), sleep=lambda _secs: None),
        DocumentsSettings(),
        connector_config={"root": str(root), **config},
    )


def cancel_first_job_midway(world: World, fs: ScriptedFsOps, paths: list[Path]) -> None:
    """最初のジョブを、2 件を登録した後の次の取得で取り消す。"""

    def cancel_if_midway() -> None:
        if world.num_attempts == 1 and len(world.indexer.index) >= 2:
            world.jobs.cancel_requests.request(world.last_job_id)

    for path in paths:
        fs.behavior.before(OPEN, cancel_if_midway, key=str(path))


def test_files_deleted_and_links_swapped_during_the_interruption(tmp_path: Path) -> None:
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    names = ["one/a.txt", "one/b.txt", "two/c.txt", "two/d.txt", "three/e.txt", "three/f.txt"]
    for name in names:
        write_file(root, name, name.encode())
        write_file(outside, name, b"secret")
    fs = ScriptedFsOps()
    world = fs_world(root, fs, follow_symlinks=False)
    cancel_first_job_midway(world, fs, [root / name for name in names])
    world.run_attempt()
    assert world.job_body()["status"] == "cancelled"
    done = [name for name in names if document_id_of(name) in world.indexer.index]
    not_done = [name for name in names if name not in done]
    assert done and len(not_done) >= 2
    removed_done, removed_pending = done[0], not_done[0]
    swapped_directory = not_done[-1].split("/")[0]
    (root / removed_done).unlink()
    (root / removed_pending).unlink()
    shutil.rmtree(root / swapped_directory)
    (root / swapped_directory).symlink_to(outside / swapped_directory)

    assert world.run_attempt()

    assert world.job_body()["resume"]["mode"] == "resumed"
    assert world.job_body()["status"] in ("succeeded", "partially_succeeded")
    assert all(d.content != b"secret" for d in world.indexer.index.values())
    # 処理済みの文書は、消えても期限(TTL)までは残る。
    assert document_id_of(removed_done) in world.indexer.index
    assert document_id_of(removed_pending) not in world.indexer.index
    assert world.indexer.judgements[-1].verdict == "deleted"


def test_an_emptied_root_fails_the_resumed_crawl_without_touching_the_state(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    for name in ("a.txt", "b.txt", "c.txt", "d.txt"):
        write_file(root, name)
    fs = ScriptedFsOps()
    world = fs_world(root, fs)
    cancel_first_job_midway(
        world, fs, [root / name for name in ("a.txt", "b.txt", "c.txt", "d.txt")]
    )
    world.run_attempt()
    num_indexed = len(world.indexer.index)
    run = world.state.runs["docs"]
    hidden = tmp_path / "hidden"
    root.rename(hidden)
    root.mkdir()
    world.interrupt_for()

    world.run_attempt()

    assert world.job_body()["failure_reason"] == "enumeration_failed"
    assert world.state.runs["docs"] == run
    assert len(world.indexer.index) == num_indexed
    assert world.indexer.judgements == []
    root.rmdir()
    hidden.rename(root)
    assert world.run_attempt()
    assert world.job_body()["resume"]["mode"] == "resumed"
    assert len(world.indexer.index) == 4


def test_resuming_from_a_skipped_root_does_not_scan_the_settled_directories_again(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    for name in ("one/a.txt", "one/b.txt", "two/c.txt", "two/d.txt"):
        write_file(root, name)
    fs = ScriptedFsOps()
    world = fs_world(root, fs)
    names = ("one/a.txt", "one/b.txt", "two/c.txt", "two/d.txt")
    cancel_first_job_midway(world, fs, [root / name for name in names])
    world.run_attempt()
    settled = {
        key: target
        for key, target in world.state.targets.items()
        if target.status is TargetStatus.DONE
    }
    root_key = next(key for key, target in settled.items() if target.seq == 1)
    other_settled = [key for key in settled if key != root_key]
    assert other_settled
    # ルートの走査が途中で失敗し、子は確定した状態。
    world.state.targets[root_key] = type(settled[root_key])(
        key=settled[root_key].key,
        seq=1,
        status=TargetStatus.SKIPPED,
        visited=False,
        failure=None,
        counted=False,
        secret_url_excluded_count=0,
    )
    scanned: list[str] = []
    for directory in (root, root / "one", root / "two"):
        fs.behavior.before(
            SCANDIR, lambda path=str(directory): scanned.append(path), key=str(directory)
        )

    assert world.run_attempt()

    rescanned = {path for path in scanned if path != str(root)}
    # 確定済みのディレクトリは、もう走査しない。
    assert len(rescanned) <= 2 - len(other_settled)
    assert len(world.indexer.index) == 4
    assert world.indexer.judgements[-1].verdict == "deleted"


def test_the_page_limit_gives_the_same_count_with_and_without_interruption(
    tmp_path: Path,
) -> None:
    pages = {"/": html("/a", "/b", "/c")} | {
        path: html(f"{path}/1", f"{path}/2") for path in ("/a", "/b", "/c")
    }
    pages |= {f"{path}/{i}": html() for path in ("/a", "/b", "/c") for i in (1, 2)}
    with site(pages) as web_site:

        def build() -> World:
            return World(
                web_connector_type(),
                DocumentsSettings(),
                connector_key=WEB,
                connector_config={"start_urls": [web_site.url("/")], "max_pages": 5},
            )

        def outcome(world: World) -> tuple[int, list[str], str]:
            job = world.job_body()
            codes = [warning["code"] for warning in job["warnings"]]
            last = world.indexer.judgements[-1]
            return last.enumerated_count, codes, last.verdict

        reference = build()
        assert reference.run_attempt(stop_at=10**9, resume=False)
        expected = outcome(reference)
        num_operations = len(reference.fuse.operations)
        assert expected == (5, ["page_limit_reached"], "deleted")

        for stop_at in range(1, num_operations + 1):
            world = build()
            assert not world.run_attempt(stop_at=stop_at)
            world.interrupt_for()
            assert world.run_attempt(), stop_at
            assert outcome(world) == expected, stop_at
