"""処理対象のログ(FS 設計書 9.4。10章 #29〜#33)。"""

import errno
import logging
from pathlib import Path

import pytest

from loreley_crawler.common.log_context import log_context
from loreley_crawler.connectors.filesystem import FileSystemSettings
from loreley_crawler.connectors.interface import (
    ConnectorError,
    DocumentRef,
    ErrorCategory,
)
from tests.connectors.filesystem.support import (
    create_connector,
    drain,
    drain_all,
    write_file,
)
from tests.fakes.fake_fs_ops import IS_DIR, OPEN, SCANDIR, ScriptedFsOps
from tests.fakes.session_stream import Completed, open_stream, without_stage

LOGGER_PREFIX = "loreley_crawler.connectors.filesystem."
MAX_BYTES = 10_000
SCANNING = "scanning a directory: path="
READING = "reading a file: path="


@pytest.fixture(autouse=True)
def capture_info(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)


def messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        without_stage(r.getMessage()) for r in caplog.records if r.name.startswith(LOGGER_PREFIX)
    ]


def targets(caplog: pytest.LogCaptureFixture, prefix: str) -> list[str]:
    return [m.removeprefix(prefix) for m in messages(caplog) if m.startswith(prefix)]


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [without_stage(r.getMessage()) for r in caplog.records if r.levelno == logging.WARNING]


def fail_twice(connector) -> None:
    """列挙が失敗し、呼び直しても同じ失敗になることを確かめる。"""
    stream = open_stream(connector)
    with pytest.raises(Exception) as first:  # 分類前の例外も対象
        while not isinstance(stream.next(), Completed):
            pass
    with pytest.raises(type(first.value)):
        stream.next()


# --- #29 開始前の出力 ---


def test_the_directory_is_logged_before_it_is_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    logged: list[list[str]] = []
    for directory in (tmp_path, tmp_path / "docs"):
        fs.behavior.before(
            SCANDIR, lambda: logged.append(targets(caplog, SCANNING)), key=str(directory)
        )

    drain(open_stream(connector))

    assert logged == [["."], [".", "docs"]]


def test_the_file_is_logged_before_it_is_opened(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    logged: list[list[str]] = []
    fs.behavior.before(
        OPEN, lambda: logged.append(targets(caplog, READING)), key=str(tmp_path / "docs/a.md")
    )

    connector.fetch(DocumentRef("docs/a.md", "docs/a.md"), MAX_BYTES)

    assert logged == [["docs/a.md"]]


# --- #30 出る対象 ---


def test_every_scanned_directory_is_logged_and_no_excluded_name(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "a.md")
    write_file(tmp_path, "docs/deep/b.md")
    write_file(tmp_path, "SECRET-NAME-skipped/c.md")
    write_file(tmp_path, "SECRET-NAME-d.rst")

    drain(open_stream(create_connector(tmp_path, exclude_patterns=["SECRET-NAME-skipped"])))

    assert sorted(targets(caplog, SCANNING)) == [".", "docs", "docs/deep"]
    assert "directories=3" in caplog.text
    assert "SECRET-NAME" not in caplog.text


def test_a_rejected_locator_is_not_logged(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    connector = create_connector(tmp_path)

    with pytest.raises(ConnectorError):
        connector.fetch(DocumentRef("../x", "../x"), MAX_BYTES)

    assert targets(caplog, READING) == []


def test_every_line_of_the_connector_carries_the_log_context(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "a.md")
    connector = create_connector(tmp_path)

    with log_context(job_id="J"):
        refs, _ = drain(open_stream(connector))
        connector.fetch(refs[0], MAX_BYTES)

    logged = messages(caplog)
    assert len(logged) == 3  # 走査・件数・読み取り
    assert all(message.startswith("[job_id=J") for message in logged)


# --- #31 列挙の失敗 ---


@pytest.mark.parametrize(
    ("operation", "path"), [(SCANDIR, "docs/private"), (IS_DIR, "docs/private/a.md")]
)
def test_a_shortage_below_the_root_is_warned_once_with_the_directory_being_scanned(
    operation: str, path: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "docs/private/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    fs.behavior.inject(operation, OSError(errno.EMFILE, "SECRET message"), key=str(tmp_path / path))

    fail_twice(connector)

    assert warnings(caplog) == [
        "enumeration failed: path=docs/private reason=connector_internal_error "
        "detail=想定外の例外: OSError EMFILE"
    ]


def test_skipped_targets_are_not_warned_by_the_connector(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # スキップの WARN は `crawl` が出す。走査の行は、再試行と root の再確認では増えない。
    write_file(tmp_path, "docs/a.md")
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    fs.behavior.inject(SCANDIR, OSError(errno.EIO, "io"), key=str(tmp_path / "docs"), times=None)

    drain_all(open_stream(connector))

    assert warnings(caplog) == []
    assert targets(caplog, SCANNING) == [".", "docs"]
    assert "directories=1 documents=0 skipped=1 retries=2 " in caplog.text


@pytest.mark.parametrize(
    ("operation", "config", "code", "logged"),
    [
        (SCANDIR, {}, errno.EIO, "reason=source_unreachable"),
        (SCANDIR, {}, errno.EACCES, "reason=source_access_denied"),
        (SCANDIR, {}, errno.ENOENT, "reason=source_not_found"),
        (
            SCANDIR,
            {},
            errno.EMFILE,
            "reason=connector_internal_error detail=想定外の例外: OSError EMFILE",
        ),
    ],
)
def test_a_failed_root_is_warned_without_its_absolute_path(
    operation: str,
    config: dict,
    code: int,
    logged: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs, **config)
    fs.behavior.inject(operation, OSError(code, "SECRET message"), key=str(tmp_path), times=None)

    stream = open_stream(connector)
    for _ in range(2):
        with pytest.raises((ConnectorError, OSError)):
            stream.next()

    assert warnings(caplog) == [f"enumeration failed: path=. {logged}"]
    assert str(tmp_path) not in caplog.text


def test_an_unexpected_exception_is_warned_with_its_type_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    fs.behavior.inject(SCANDIR, RuntimeError("SECRET message"), key=str(tmp_path))

    fail_twice(connector)

    assert warnings(caplog) == [
        "enumeration failed: path=. reason=connector_internal_error "
        "detail=想定外の例外: RuntimeError"
    ]
    assert "SECRET" not in caplog.text


def test_a_completed_or_closed_enumeration_is_not_warned(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "a.md")
    write_file(tmp_path, "b.md")
    connector = create_connector(tmp_path)

    drain(open_stream(connector))
    stream = open_stream(connector)
    stream.next()
    stream.close()
    with pytest.raises(RuntimeError):
        stream.next()

    assert warnings(caplog) == []


def test_a_keyboard_interrupt_is_not_warned_as_a_failed_enumeration(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    fs.behavior.inject(SCANDIR, KeyboardInterrupt(), key=str(tmp_path))

    with pytest.raises(KeyboardInterrupt):
        open_stream(connector).next()

    assert warnings(caplog) == []


# --- #32 漏洩しないこと ・#33 display_name ---


def test_a_name_with_a_newline_stays_on_one_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_file(tmp_path, "x\ny/a\nb.md", b"SECRET content")
    connector = create_connector(tmp_path)

    refs, _ = drain(open_stream(connector))
    [ref] = refs
    connector.fetch(ref, MAX_BYTES)

    assert ref.external_id == "x\ny/a\nb.md"
    assert ref.locator == "x\ny/a\nb.md"
    assert ref.display_name == "x\\ny/a\\nb.md"
    assert targets(caplog, SCANNING) == [".", "x\\ny"]
    assert targets(caplog, READING) == ["x\\ny/a\\nb.md"]
    assert "SECRET" not in caplog.text
    assert str(tmp_path) not in caplog.text


def test_a_lone_surrogate_is_replaced_in_the_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    fs = ScriptedFsOps()
    connector = create_connector(tmp_path, fs)
    name = "a\udc80.md"
    fs.behavior.inject(OPEN, OSError(errno.ENOENT, "gone"), key=f"{tmp_path}/{name}")

    with pytest.raises(ConnectorError) as exc_info:
        connector.fetch(DocumentRef(name, name), MAX_BYTES)

    assert exc_info.value.category is ErrorCategory.FETCH_NOT_FOUND
    assert targets(caplog, READING) == ["a�.md"]


def test_long_paths_are_truncated(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    write_file(tmp_path, "directory-name/file-name.md")
    connector = create_connector(tmp_path, settings=FileSystemSettings(message_path_max_chars=8))

    refs, _ = drain(open_stream(connector))
    connector.fetch(refs[0], MAX_BYTES)

    assert refs[0].display_name == "director"
    assert targets(caplog, SCANNING) == [".", "director"]
    assert targets(caplog, READING) == ["director"]
