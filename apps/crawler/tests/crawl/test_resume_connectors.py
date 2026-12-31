"""実物の Connector(FS・Web)で、中断の間にソースが変わる場合などの再開。"""

import shutil
import unicodedata
from pathlib import Path
from typing import Any

from loreley_crawler.connectors.filesystem import FileSystemConnectorType, FileSystemSettings
from loreley_crawler.connectors.registry import WEB
from loreley_crawler.crawl_state import TargetStatus
from loreley_crawler.documents import DocumentsSettings
from loreley_crawler.infrastructure.indexer_client import IndexerRejected
from tests.connectors.filesystem.support import write_file
from tests.connectors.web.site_support import connector_type as web_connector_type
from tests.connectors.web.site_support import html, redirect, reply, site
from tests.crawl.resume_support import World
from tests.crawl.support import document_id_of
from tests.fakes.fake_fs_ops import IS_DIR, OPEN, SCANDIR, ScriptedFsOps
from tests.fakes.fake_indexer_client import FINISH_CRAWL, REGISTER_DOCUMENTS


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
    assert not rescanned & {str(root / key) for _ref, key in other_settled}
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


def fail_the_first_finish_notice(world: World) -> None:
    """列挙と登録を終えた後で失敗させて、実行の記録を残す。"""
    world.indexer.behavior.inject(FINISH_CRAWL, IndexerRejected(409, "rejected"))


def test_files_added_and_updated_during_the_interruption(tmp_path: Path) -> None:
    root = tmp_path / "root"
    directories = ("one", "two", "three")
    names = [f"{directory}/{name}.txt" for directory in directories for name in ("a", "b")]
    for name in names:
        write_file(root, name, b"old")
    fs = ScriptedFsOps()
    world = fs_world(root, fs)
    cancel_first_job_midway(world, fs, [root / name for name in names])
    world.run_attempt()
    assert world.job_body()["status"] == "cancelled"
    scanned = {t.key for t in world.state.targets.values() if t.status is TargetStatus.DONE}
    scanned_directory = next(d for d in directories if d in scanned)
    pending_directory = next(d for d in directories if d not in scanned)
    registered = next(n for n in names if document_id_of(n) in world.indexer.index)
    pending = next(n for n in names if document_id_of(n) not in world.indexer.index)
    added_to_scanned = f"{scanned_directory}/added.txt"
    added_to_pending = f"{pending_directory}/added.txt"
    for name in (added_to_scanned, added_to_pending, registered, pending):
        write_file(root, name, b"new")

    assert world.run_attempt()

    assert world.job_body()["resume"]["mode"] == "resumed"
    assert world.job_body()["status"] == "succeeded"
    index = world.indexer.index
    # 走査と登録が済んだ分は、中断の時点のまま。残りは、再開の時点の内容を取り込む。
    assert document_id_of(added_to_scanned) not in index
    assert index[document_id_of(added_to_pending)].content == b"new"
    assert index[document_id_of(registered)].content == b"old"
    assert index[document_id_of(pending)].content == b"new"

    assert world.run_attempt(resume=False)

    assert index[document_id_of(added_to_scanned)].content == b"new"
    assert index[document_id_of(registered)].content == b"new"


def test_a_directory_skipped_before_the_interruption_is_scanned_by_the_resume(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    write_file(root, "one/a.txt")
    write_file(root, "two/b.txt")
    fs = ScriptedFsOps()
    fs.behavior.inject(SCANDIR, PermissionError(13, "denied"), key=str(root / "two"))
    world = fs_world(root, fs)
    fail_the_first_finish_notice(world)
    world.run_attempt()
    assert document_id_of("two/b.txt") not in world.indexer.index

    assert world.run_attempt()

    assert world.job_body()["resume"]["mode"] == "resumed"
    assert world.job_body()["status"] == "succeeded"
    assert document_id_of("two/b.txt") in world.indexer.index


def test_renaming_to_another_normalization_during_the_interruption_starts_over(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    decomposed = unicodedata.normalize("NFD", "caf\u00e9.txt")
    composed = unicodedata.normalize("NFC", decomposed)
    write_file(root, decomposed)
    write_file(root, "unjudgeable.txt")
    fs = ScriptedFsOps()
    # 判定できないエントリがあるディレクトリは、再開で走査し直す。
    fs.behavior.inject(
        IS_DIR, PermissionError(13, "denied"), key=str(root / "unjudgeable.txt"), times=None
    )
    world = fs_world(root, fs)
    fail_the_first_finish_notice(world)
    world.run_attempt()
    indexed = dict(world.indexer.index)
    assert document_id_of(composed) in indexed
    # 正規化の違いを区別しないファイルシステムでは、別の名前を経ないと名前が変わらない。
    (root / decomposed).rename(root / "renaming")
    (root / "renaming").rename(root / composed)

    world.run_attempt()

    assert world.job_body()["failure_reason"] == "external_id_collision"
    run, _version = world.state.runs["docs"]
    assert run.unresumable_reason == "external_id_collision"
    assert world.indexer.index == indexed
    assert world.indexer.judgements == []

    world.run_attempt()

    assert world.job_body()["resume"]["mode"] == "new"
    assert world.job_body()["status"] in ("succeeded", "partially_succeeded")
    assert document_id_of(composed) in world.indexer.index


def test_web_pages_changed_during_the_interruption_are_not_taken_in() -> None:
    paths = [f"/docs/{name}" for name in "abcdef"]
    pages = {"/docs/": html(*paths), "/outside": html()} | {path: html() for path in paths}
    with site(pages) as web_site:
        world = World(
            web_connector_type(),
            DocumentsSettings(),
            connector_key=WEB,
            connector_config={"start_urls": [web_site.url("/docs/")]},
        )
        world.indexer.behavior.before(
            REGISTER_DOCUMENTS,
            lambda: world.jobs.cancel_requests.request(world.last_job_id),
        )
        world.run_attempt()
        assert world.job_body()["status"] == "cancelled"
        pending = [p for p in paths if document_id_of(web_site.url(p)) not in world.indexer.index]
        gone, moved, disallowed = pending[:3]
        del web_site.pages[gone]
        web_site.pages[moved] = redirect("/outside")
        web_site.pages["/robots.txt"] = reply(
            f"User-agent: *\nDisallow: {disallowed}\n", content_type="text/plain"
        )
        num_requests = len(web_site.requested_paths)

        assert world.run_attempt()

        assert world.job_body()["resume"]["mode"] == "resumed"
        assert world.job_body()["status"] in ("succeeded", "partially_succeeded")
        requested = web_site.requested_paths[num_requests:]
        assert gone in requested and moved in requested
        assert disallowed not in requested
        assert "/outside" not in requested
        indexed = set(world.indexer.index)
        assert not indexed & {
            document_id_of(web_site.url(p)) for p in (gone, moved, disallowed, "/outside")
        }
        assert {document_id_of(web_site.url(p)) for p in pending[3:]} <= indexed
