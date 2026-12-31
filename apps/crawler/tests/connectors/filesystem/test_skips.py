"""走査中の個別の失敗のスキップ・再試行・`root` の再確認(FS 設計書 4.4・4.6。10章 #34〜#41)。

`root` の失敗と Crawler の側の障害がスキップに化けないことも確かめる。
"""

import errno
import logging
import os
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

import pytest

from loreley_crawler.connectors.filesystem import DirEntryLike
from loreley_crawler.connectors.filesystem import enumeration as filesystem_enumeration
from loreley_crawler.connectors.interface import (
    ConnectorError,
    ConnectorInterrupted,
    EnumerationSkip,
    EnumerationSkipReason,
    ErrorCategory,
)
from tests.connectors.filesystem.support import create_connector, drain_all, write_file
from tests.fakes.fake_fs_ops import (
    IS_DIR,
    IS_FILE,
    REALPATH,
    SCANDIR,
    STAT,
    ScriptedFsOps,
)
from tests.fakes.session_stream import Completed, open_stream

ENUMERATION_LOGGER = "loreley_crawler.connectors.filesystem.enumeration"


def io_error(code: int = errno.EIO) -> OSError:
    return OSError(code, "injected")


def denied() -> OSError:
    return io_error(errno.EACCES)


def enumerate_all(connector) -> tuple[set[str], list[EnumerationSkip]]:
    refs, skips, terminal = drain_all(open_stream(connector))
    assert terminal == Completed(), terminal
    return {ref.external_id for ref in refs}, skips


def scans_of(fs: ScriptedFsOps, path: Path) -> int:
    return [call.key for call in fs.behavior.calls_of(SCANDIR)].count(str(path))


# --- 再試行 ----------------------------------------------------------------------------------


@pytest.mark.parametrize(("operation", "path"), [(SCANDIR, "docs"), (IS_DIR, "docs/a.md")])
def test_a_temporary_error_that_goes_away_is_not_a_skip(
    operation: str, path: str, tmp_path: Path
) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    waits: list[float] = []
    connector = create_connector(tmp_path, fs, sleep=waits.append)
    fs.behavior.inject(operation, io_error(), key=str(tmp_path / path), times=2)

    ids, skips = enumerate_all(connector)

    assert (ids, skips) == ({"docs/a.md"}, [])
    # 1 秒、2 秒の順に待つ(確認点のために 1 秒ずつ)。
    assert waits == [1, 1, 1]


def test_a_temporary_error_is_skipped_after_three_attempts(tmp_path: Path) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    fs.behavior.inject(SCANDIR, io_error(), key=str(tmp_path / "docs"), times=None)

    _, [skip] = enumerate_all(connector)

    assert skip.reason is EnumerationSkipReason.UNREACHABLE
    assert scans_of(fs, tmp_path / "docs") == 3


@pytest.mark.parametrize("code", [errno.EACCES, errno.ENOENT])
def test_a_permanent_error_is_tried_only_once(code: int, tmp_path: Path) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    waits: list[float] = []
    connector = create_connector(tmp_path, fs, sleep=waits.append)
    fs.behavior.inject(SCANDIR, io_error(code), key=str(tmp_path / "docs"), times=None)

    enumerate_all(connector)

    assert (scans_of(fs, tmp_path / "docs"), waits) == (1, [])


def test_after_the_retry_budget_the_walk_goes_on_without_retrying(tmp_path: Path) -> None:
    directories = [f"d{index:02}" for index in range(52)]
    for name in directories:
        write_file(tmp_path, f"{name}/a.md")
    write_file(tmp_path, "ok.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    for name in directories:
        fs.behavior.inject(SCANDIR, io_error(), key=str(tmp_path / name), times=None)

    ids, skips = enumerate_all(connector)

    assert ids == {"ok.md"}
    assert len(skips) == 52
    attempts = sorted(scans_of(fs, tmp_path / name) for name in directories)
    # 合計 100 回のリトライを使い切るまでは 3 回ずつ、その後は 1 回だけ試す。
    assert attempts == [1, 1] + [3] * 50


@pytest.mark.parametrize("follow_symlinks", [False, True])
def test_a_temporary_error_at_the_root_is_retried(follow_symlinks: bool, tmp_path: Path) -> None:
    write_file(tmp_path, "a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs, follow_symlinks=follow_symlinks)
    fs.behavior.inject(SCANDIR, io_error(), key=str(tmp_path))
    fs.behavior.inject(STAT, io_error(), key=str(tmp_path))

    assert enumerate_all(connector) == ({"a.md"}, [])


# --- root の再確認 ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("operation", "path"), [(SCANDIR, "docs"), (IS_DIR, "docs/a.md")], ids=["directory", "entry"]
)
@pytest.mark.parametrize(
    ("root_error", "category"),
    [
        (errno.EIO, ErrorCategory.SOURCE_UNREACHABLE),
        (errno.ENOENT, ErrorCategory.SOURCE_NOT_FOUND),
        (errno.EACCES, ErrorCategory.SOURCE_ACCESS_DENIED),
    ],
)
def test_the_root_that_cannot_be_read_any_more_fails_instead_of_skipping(
    operation: str, path: str, root_error: int, category: ErrorCategory, tmp_path: Path
) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)

    def lose_the_share() -> None:
        fs.behavior.inject(SCANDIR, io_error(root_error), key=str(tmp_path), times=None)

    fs.behavior.before(operation, lose_the_share, key=str(tmp_path / path))
    fs.behavior.inject(operation, denied(), key=str(tmp_path / path))

    _, skips, terminal = drain_all(open_stream(connector))

    assert skips == []
    assert terminal.category is category


class CountingScandirOps(ScriptedFsOps):
    """`scandir` の結果から取り出した件数を、パスごとに記録する。"""

    def __init__(self) -> None:
        super().__init__()
        self.num_entries_read: list[tuple[str, int]] = []

    def scandir(self, path: str) -> AbstractContextManager[Iterator[DirEntryLike]]:
        return self._counting(path, super().scandir(path))

    @contextmanager
    def _counting(
        self, path: str, scandir: AbstractContextManager[Iterator[DirEntryLike]]
    ) -> Iterator[Iterator[DirEntryLike]]:
        num_read = 0

        def counted(entries: Iterator[DirEntryLike]) -> Iterator[DirEntryLike]:
            nonlocal num_read
            for entry in entries:
                num_read += 1
                yield entry

        with scandir as entries:
            yield counted(entries)
        self.num_entries_read.append((path, num_read))


def test_checking_the_root_reads_only_its_first_entry(tmp_path: Path) -> None:
    for name in ["a.md", "b.md", "c.md", "docs/d.md"]:
        write_file(tmp_path, name)
    fs = CountingScandirOps()
    connector = create_connector(tmp_path, fs)
    fs.num_entries_read.clear()
    fs.behavior.inject(SCANDIR, denied(), key=str(tmp_path / "docs"))

    enumerate_all(connector)

    assert fs.num_entries_read == [(str(tmp_path), 4), (str(tmp_path), 1)]


def test_an_empty_root_passes_the_check(tmp_path: Path) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)

    def empty_the_root() -> None:
        (tmp_path / "docs" / "a.md").unlink()
        (tmp_path / "docs").rmdir()

    fs.behavior.before(SCANDIR, empty_the_root, key=str(tmp_path / "docs"))

    ids, [skip] = enumerate_all(connector)

    assert (ids, skip.reason) == (set(), EnumerationSkipReason.NOT_FOUND)


def test_a_temporary_error_while_checking_the_root_is_retried(tmp_path: Path) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)

    def fail_the_next_read_of_the_root() -> None:
        fs.behavior.inject(SCANDIR, io_error(), key=str(tmp_path))

    fs.behavior.before(SCANDIR, fail_the_next_read_of_the_root, key=str(tmp_path / "docs"))
    fs.behavior.inject(SCANDIR, denied(), key=str(tmp_path / "docs"))

    ids, [skip] = enumerate_all(connector)

    assert (ids, skip.display_name) == (set(), "docs")


# --- 一覧の途中の失敗 -------------------------------------------------------------------------


class InterruptedListingOps(ScriptedFsOps):
    """`broken` の一覧は、1 件返した後で `OSError` になる。"""

    def __init__(self, broken: Path) -> None:
        super().__init__()
        self._broken = str(broken)

    def scandir(self, path: str) -> AbstractContextManager[Iterator[DirEntryLike]]:
        if path != self._broken:
            return super().scandir(path)
        return self._failing(super().scandir(path))

    @contextmanager
    def _failing(
        self, scandir: AbstractContextManager[Iterator[DirEntryLike]]
    ) -> Iterator[Iterator[DirEntryLike]]:
        def first_then_fail(entries: Iterator[DirEntryLike]) -> Iterator[DirEntryLike]:
            yield next(entries)
            raise denied()

        with scandir as entries:
            yield first_then_fail(entries)


def test_the_entries_listed_before_the_listing_failed_are_discarded(tmp_path: Path) -> None:
    write_file(tmp_path, "docs/a.md")
    write_file(tmp_path, "docs/b.md")
    fs = InterruptedListingOps(tmp_path / "docs")

    ids, [skip] = enumerate_all(create_connector(tmp_path, fs))

    assert ids == set()
    assert skip.display_name == "docs"


# --- 連続の件数 ------------------------------------------------------------------------------


class OrderedOps(ScriptedFsOps):
    """一覧を、指定した名前の順にする(指定のない名前は後ろ)。判定の順で結果が変わるテスト用。"""

    def __init__(self, order: list[str]) -> None:
        super().__init__()
        self._order = order

    def scandir(self, path: str) -> AbstractContextManager[Iterator[DirEntryLike]]:
        return self._ordered(super().scandir(path))

    @contextmanager
    def _ordered(
        self, scandir: AbstractContextManager[Iterator[DirEntryLike]]
    ) -> Iterator[Iterator[DirEntryLike]]:
        with scandir as entries:
            yield iter(sorted(entries, key=self._position))

    def _position(self, entry: DirEntryLike) -> int:
        return self._order.index(entry.name) if entry.name in self._order else len(self._order)


def consecutive_counts(root: Path, fs: ScriptedFsOps, **config) -> list[int]:
    _, skips = enumerate_all(create_connector(root, fs, **config))
    return [skip.consecutive_count for skip in skips]


def deny(fs: ScriptedFsOps, operation: str, *paths: Path) -> None:
    for path in paths:
        fs.behavior.inject(operation, denied(), key=str(path), times=None)


def test_unreadable_sibling_directories_count_up(tmp_path: Path) -> None:
    names = ["x1", "x2", "x3"]
    for name in names:
        write_file(tmp_path, f"{name}/a.md")
    fs = ScriptedFsOps()
    deny(fs, SCANDIR, *(tmp_path / name for name in names))

    assert consecutive_counts(tmp_path, fs) == [1, 2, 3]


def test_a_directory_that_was_read_resets_the_count(tmp_path: Path) -> None:
    # 走査はスタックの順なので、ディレクトリの中の順で並びを固定する。
    write_file(tmp_path, "a/x1/f.md")
    write_file(tmp_path, "b/x2/f.md")
    fs = ScriptedFsOps()
    deny(fs, SCANDIR, tmp_path / "a" / "x1", tmp_path / "b" / "x2")

    assert consecutive_counts(tmp_path, fs) == [1, 1]


def test_names_and_listed_types_do_not_reset_the_count(tmp_path: Path) -> None:
    for name in ["bad1.md", "bad2.md", "plain.md", ".hidden.md", "excluded.md"]:
        write_file(tmp_path, name)
    os.symlink(tmp_path / "plain.md", tmp_path / "link.md")  # たどらないリンク
    fs = OrderedOps(["bad1.md", "plain.md", ".hidden.md", "excluded.md", "link.md", "bad2.md"])
    deny(fs, IS_DIR, tmp_path / "bad1.md", tmp_path / "bad2.md")

    assert consecutive_counts(tmp_path, fs, exclude_patterns=["excluded.md"]) == [1, 2]


def test_a_listed_directory_does_not_reset_the_count_before_it_is_read(tmp_path: Path) -> None:
    write_file(tmp_path, "bad1.md")
    write_file(tmp_path, "bad2.md")
    (tmp_path / "directory").mkdir()
    fs = OrderedOps(["bad1.md", "directory", "bad2.md"])
    deny(fs, IS_DIR, tmp_path / "bad1.md", tmp_path / "bad2.md")

    assert consecutive_counts(tmp_path, fs) == [1, 2]


def test_links_that_lead_nowhere_do_not_reset_the_count(tmp_path: Path) -> None:
    root = tmp_path / "root"
    write_file(tmp_path, "outside.md")
    bad = [f"bad{index}.md" for index in range(3)]
    for name in bad:
        write_file(root, name)
    os.symlink(root / "missing", root / "broken.md")
    os.symlink(tmp_path / "outside.md", root / "outside.md")
    fs = OrderedOps(["bad0.md", "broken.md", "bad1.md", "outside.md", "bad2.md"])
    deny(fs, IS_DIR, *(root / name for name in bad))

    assert consecutive_counts(root, fs, follow_symlinks=True) == [1, 2, 3]


@pytest.mark.parametrize("target", ["file.md", "directory"])
def test_a_link_whose_target_was_found_resets_the_count(target: str, tmp_path: Path) -> None:
    write_file(tmp_path, "file.md")
    (tmp_path / "directory").mkdir()
    write_file(tmp_path, "bad1.md")
    write_file(tmp_path, "bad2.md")
    os.symlink(tmp_path / target, tmp_path / "link")
    fs = OrderedOps(["bad1.md", "link", "bad2.md", "directory", "file.md"])
    deny(fs, IS_DIR, tmp_path / "bad1.md", tmp_path / "bad2.md")
    # リンクでないディレクトリの `stat` は、ここでは数え直しに使わせない。
    fs.behavior.inject(IS_DIR, False, key=str(tmp_path / "directory"), times=None)

    assert consecutive_counts(tmp_path, fs, follow_symlinks=True) == [1, 1]


def test_a_directory_whose_stat_succeeded_resets_the_count(tmp_path: Path) -> None:
    write_file(tmp_path, "bad1.md")
    write_file(tmp_path, "bad2.md")
    (tmp_path / "directory").mkdir()
    fs = OrderedOps(["bad1.md", "directory", "bad2.md"])
    deny(fs, IS_DIR, tmp_path / "bad1.md", tmp_path / "bad2.md")

    assert consecutive_counts(tmp_path, fs, follow_symlinks=True) == [1, 1]


def test_links_whose_stat_keeps_failing_count_up(tmp_path: Path) -> None:
    # リンクの先の種別は分かっても、`stat` に失敗したエントリでは数え直さない。
    (tmp_path / "directory").mkdir()
    names = ["link1", "link2", "link3"]
    for name in names:
        os.symlink(tmp_path / "directory", tmp_path / name)
    fs = OrderedOps([*names, "directory"])
    deny(fs, STAT, *(tmp_path / name for name in names))

    assert consecutive_counts(tmp_path, fs, follow_symlinks=True) == [1, 2, 3]


# --- 除外の順 --------------------------------------------------------------------------------


def test_an_excluded_link_is_not_examined_at_all(tmp_path: Path) -> None:
    write_file(tmp_path, "ok.md")
    os.symlink(tmp_path / "ok.md", tmp_path / "link.md")
    fs = ScriptedFsOps()
    link = str(tmp_path / "link.md")
    for operation in (REALPATH, IS_DIR, IS_FILE, STAT):
        fs.behavior.inject(operation, denied(), key=link, times=None)
    connector = create_connector(tmp_path, fs, follow_symlinks=True, exclude_patterns=["link.md"])

    assert enumerate_all(connector) == ({"ok.md"}, [])
    examined = [
        call for call in fs.behavior.calls_of(REALPATH, IS_DIR, IS_FILE, STAT) if call.key == link
    ]
    assert examined == []


# --- Crawler の側の障害は、列挙の失敗 ----------------------------------------------------------


@pytest.mark.parametrize(("operation", "path"), [(SCANDIR, "docs"), (IS_DIR, "docs/a.md")])
@pytest.mark.parametrize("code", [errno.EMFILE, errno.ENFILE, errno.ENOMEM])
def test_running_out_of_resources_is_raised_without_retry_or_skip(
    code: int, operation: str, path: str, tmp_path: Path
) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    fs.behavior.inject(operation, io_error(code), key=str(tmp_path / path), times=None)
    stream = open_stream(connector)

    # 分類しないので、共通処理が `connector_internal_error` にする。
    for _ in range(2):
        with pytest.raises(OSError) as failure:
            stream.next()
        assert failure.value.errno == code
    assert [call.key for call in fs.behavior.calls_of(operation)].count(str(tmp_path / path)) == 1


# --- 中断 ------------------------------------------------------------------------------------


@pytest.mark.parametrize("cancel_while_waiting", [False, True], ids=["between", "while-waiting"])
def test_an_interruption_is_neither_a_skip_nor_a_failure(
    cancel_while_waiting: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    interrupted: list[bool] = []

    def cancel(_secs: float) -> None:
        interrupted.append(True)

    connector = create_connector(tmp_path, fs, interrupt=lambda: bool(interrupted), sleep=cancel)
    fs.behavior.inject(SCANDIR, io_error(), key=str(tmp_path / "docs"), times=None)
    stream = open_stream(connector)
    if not cancel_while_waiting:
        interrupted.append(True)

    for _ in range(2):
        with pytest.raises(ConnectorInterrupted):
            stream.next()

    assert scans_of(fs, tmp_path / "docs") == int(cancel_while_waiting)
    assert [r for r in caplog.records if r.levelno == logging.WARNING] == []


# --- 漏洩しないこと ----------------------------------------------------------------------------


def test_a_skip_has_neither_the_root_path_nor_raw_control_characters(tmp_path: Path) -> None:
    name = "x\ny"
    write_file(tmp_path, f"{name}/a.md")
    fs = ScriptedFsOps()
    deny(fs, SCANDIR, tmp_path / name)

    _, [skip] = enumerate_all(create_connector(tmp_path, fs))

    assert skip.message == "ディレクトリを読み取れない: EACCES: `x\\ny`"
    assert skip.display_name == "x\\ny"


def test_the_summary_counts_the_skips_and_retries(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "docs/a.md")
    write_file(tmp_path, "locked/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    deny(fs, SCANDIR, tmp_path / "locked")
    fs.behavior.inject(SCANDIR, io_error(), key=str(tmp_path / "docs"))
    caplog.set_level(logging.INFO, logger=ENUMERATION_LOGGER)

    enumerate_all(connector)

    assert "directories=2 documents=1 skipped=1 retries=1 " in caplog.text


# --- 再試行 ----------------------------------------------------------------------------------


def test_a_skip_in_a_retried_directory_is_marked_and_does_not_count(tmp_path: Path) -> None:
    fs = ScriptedFsOps()
    for name in ("a", "b", "c"):
        write_file(tmp_path, f"{name}/file.txt")
        fs.behavior.inject(
            SCANDIR, PermissionError(13, "denied"), key=str(tmp_path / name), times=None
        )
    connector = create_connector(tmp_path, fs)
    session = connector.open_enumeration(find_visited=lambda _key: None, resumed=False)

    def skip_of(name: str, *, is_retry: bool) -> tuple[int, bool]:
        items = session.explore(name, is_retry=is_retry)
        (skip,) = [item for item in items if isinstance(item, EnumerationSkip)]
        return skip.consecutive_count, skip.is_retry

    assert skip_of("a", is_retry=True) == (0, True)
    assert skip_of("b", is_retry=False) == (1, False)
    assert skip_of("c", is_retry=True) == (1, True)


def test_the_source_check_retries_after_the_enumeration_budget_is_used_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(filesystem_enumeration, "_RETRY_BUDGET", 1)
    write_file(tmp_path, "a/file.txt")
    fs = ScriptedFsOps()
    fs.behavior.inject(SCANDIR, OSError(errno.EIO, "io"), key=str(tmp_path / "a"))
    connector = create_connector(tmp_path, fs)
    session = connector.open_enumeration(find_visited=lambda _key: None, resumed=False)
    list(session.explore("a", is_retry=False))  # 総数の 1 回を使う。
    fs.behavior.inject(SCANDIR, OSError(errno.EIO, "io"), key=str(tmp_path))

    session.ensure_source_available()


def test_the_source_check_fails_when_the_root_has_become_empty(tmp_path: Path) -> None:
    entry = write_file(tmp_path, "file.txt")
    connector = create_connector(tmp_path)
    session = connector.open_enumeration(find_visited=lambda _key: None, resumed=False)
    session.ensure_source_available()

    entry.unlink()

    with pytest.raises(ConnectorError):
        session.ensure_source_available()
