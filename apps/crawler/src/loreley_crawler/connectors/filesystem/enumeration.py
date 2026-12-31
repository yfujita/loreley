"""1 つのディレクトリを調べる列挙(FS 設計書 4章・9.1。案: CFS-P-5〜8・12・44〜47)。

未走査のディレクトリの管理は `crawl` が行う(後に見つけたものから調べる、深さ優先)。ここは 1 つの
ディレクトリの一覧を読み、サブディレクトリと文書を返す。

`os.walk`・`glob`・`pathlib` の `rglob` は使わない(`OSError` を握りつぶし、権限のない
ディレクトリを黙って飛ばすため。I-30)。`FsOps.scandir` を直接使い、`root` 以外の読めなかった
対象は `EnumerationSkip` で申告して走査を続ける(FS 4.4・4.6。interface 3.3 の 2b)。`root` の
失敗と資源の不足は、列挙の失敗にする。一時的なエラーは、申告の前にここで再試行する(`crawl` は
ディレクトリの途中からやり直せないため)。

メモリに載るのは処理中の 1 ディレクトリのエントリ一覧だけで、文書の全件は持たない
(interface 3.3 の 6)。
"""

import logging
import random
import time
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from enum import Enum, auto
from functools import partial

from loreley_crawler.common.display_text import format_display_text
from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.common.retry import RandomSource, RetryPolicy, Sleep, run_with_retry
from loreley_crawler.connectors.filesystem.config import FileSystemConfig, has_default_extension
from loreley_crawler.connectors.filesystem.errors import (
    BROKEN_LINK_ERRNOS,
    RELOCATED_MESSAGE,
    UNREACHABLE_ERRNOS,
    classify_enumeration_skip,
    describe_os_error,
    describe_path,
    translating_root_errors,
)
from loreley_crawler.connectors.filesystem.fs_ops import DirEntryLike, FsOps
from loreley_crawler.connectors.filesystem.paths import is_inside, is_real_path_allowed, join_path
from loreley_crawler.connectors.filesystem.patterns import matches_any
from loreley_crawler.connectors.interface import (
    RESOURCE_EXHAUSTED_ERRNOS,
    ConnectorError,
    ConnectorInterrupted,
    DocumentRef,
    EnumerationSession,
    EnumerationSkip,
    EnumerationSkipReason,
    ErrorCategory,
    ErrorScope,
    ExplorationOrder,
    FoundTarget,
    TargetExplored,
    to_connector_error,
)

logger = ContextLogger(logging.getLogger(__name__))

# 一時的なエラーの再試行(FS 4.6)。回数は最初の 1 回を含む。総数は、列挙 1 回の合計の上限。
_RETRY_POLICY = RetryPolicy(
    max_attempts=3,
    initial_backoff_seconds=1,
    backoff_multiplier=2,
    max_backoff_seconds=30,
    jitter_ratio=0.2,
)
_RETRY_BUDGET = 100

_DIRECTORY_UNREADABLE = "ディレクトリを読み取れない"
_ENTRY_UNREADABLE = "エントリを判定できない"
_EMPTY_ROOT_ON_RESUME = "再開しようとしたが、ルートが空である(マウントが外れている可能性がある)"

DeviceAndInode = tuple[int, int]


class _EntryKind(Enum):
    FILE = auto()
    DIRECTORY = auto()


@dataclass
class _Directory:
    """走査中のディレクトリ。"""

    path: str
    relative_path: str  # `root` は空文字列
    # `root` からここまでのディレクトリの (st_dev, st_ino)。ディレクトリを指すリンクに初めて
    # 出会ったときに求める(4.2)。保存すると、再マウントでデバイス番号が変わったときに
    # ループを見逃すため、走査をまたいで持たない。
    ancestors: frozenset[DeviceAndInode] | None = None

    @property
    def relative_prefix(self) -> str:
        return f"{self.relative_path}/" if self.relative_path else ""


@dataclass
class EnumerationSummary:
    """列挙の終了時にログへ出す件数(9.4)。ファイル名は持たない。"""

    directories_scanned: int = 0
    documents_returned: int = 0
    ignored_hidden: int = 0
    ignored_symlink: int = 0
    ignored_other_kind: int = 0
    ignored_excluded: int = 0
    ignored_not_included: int = 0
    ignored_broken_symlink: int = 0
    ignored_outside_root: int = 0
    ignored_ancestor_loop: int = 0
    skipped: int = 0


class OsCallRetrier:
    """列挙 1 回分の OS の呼び出しの再試行。集合 T の errno だけを再試行する(FS 4.6)。

    各試行の前と待ちの間に `interrupt` を呼び、真なら `ConnectorInterrupted` を送出する。
    """

    def __init__(
        self,
        *,
        interrupt: Callable[[], bool] | None = None,
        sleep: Sleep = time.sleep,
        random_source: RandomSource = random.random,
    ) -> None:
        self._interrupt = interrupt
        self._sleep = sleep
        self._random_source = random_source
        self.retries_used = 0

    def with_unused_budget(self) -> "OsCallRetrier":
        """同じ設定で、総数をまだ使っていないもの。"""
        return OsCallRetrier(
            interrupt=self._interrupt, sleep=self._sleep, random_source=self._random_source
        )

    def run[T](self, operation: Callable[[], T]) -> T:
        return run_with_retry(
            operation,
            policy=_RETRY_POLICY,
            is_retryable_error=self._take_retry,
            checkpoint=self._raise_if_interrupted,
            sleep=self._sleep,
            random_source=self._random_source,
        )

    def _take_retry(self, error: Exception) -> bool:
        """再試行するなら、総数を 1 使う(`run_with_retry` は最後の試行では呼ばない)。"""
        is_temporary = isinstance(error, OSError) and error.errno in UNREACHABLE_ERRNOS
        if not is_temporary or self.retries_used >= _RETRY_BUDGET:
            return False
        self.retries_used += 1
        return True

    def _raise_if_interrupted(self) -> None:
        if self._interrupt is not None and self._interrupt():
            raise ConnectorInterrupted


@dataclass
class _Walker:
    """`FileSystemEnumerationSession` の走査の本体。"""

    config: FileSystemConfig
    fs: FsOps
    root_real: str
    path_max_chars: int
    retrier: OsCallRetrier
    summary: EnumerationSummary = field(default_factory=EnumerationSummary)
    # 走査中のディレクトリの、ログに出す相対パス(ルートは `.`)。列挙の失敗のログにも使う。
    scanning_path: str = "."
    # 共有から読めたことが確かなときだけ 0 に戻す。一覧の名前と種別だけの判定は、共有が止まった
    # 後も成功するので、戻さない(FS 4.6)。
    consecutive_skips: int = 0
    # 走査中のディレクトリが、前にスキップしたものの調べ直し(中のスキップは数えない)。
    is_retry: bool = False

    def walk(
        self, relative_path: str, *, is_retry: bool
    ) -> Iterator[FoundTarget | DocumentRef | EnumerationSkip]:
        """1 つのディレクトリを走査する。サブディレクトリは `FoundTarget` で返す。"""
        self.is_retry = is_retry
        is_root = relative_path == ""
        path = self.config.root if is_root else join_path(self.config.root, relative_path)
        directory = _Directory(path, relative_path)
        self.scanning_path = self._display_path(relative_path or ".")
        entries = self._read_directory(directory)
        if entries is None:
            return
        if isinstance(entries, EnumerationSkip):
            yield entries
            return
        self.consecutive_skips = 0
        self.summary.directories_scanned += 1
        for entry in entries:
            found = self._examine(entry, directory)
            if found is None:
                continue
            if isinstance(found, DocumentRef):
                self.summary.documents_returned += 1
            yield found

    def ensure_root_has_entries(self) -> None:
        """再開の前に、`root` が読めて空でないことを確かめる(FS 3.3。CFS-P-46)。

        読み終えた `root` は走査し直さないので、マウントが外れて空のディレクトリが見えていても、
        残りの対象が「見つからない」スキップになるだけで、クロールが完了しうる。走査で再試行の総数を
        使い切った後でも、一時的な失敗 1 回でクロールを失敗させないように、総数は数え直す。
        """
        retrier = self.retrier.with_unused_budget()
        with translating_root_errors(self.config.root, max_chars=self.path_max_chars):
            first_entry = retrier.run(self._read_first_entry_of_root)
        if first_entry is None:
            raise ConnectorError.of(ErrorCategory.SOURCE_UNREACHABLE, _EMPTY_ROOT_ON_RESUME)

    def _read_directory(self, directory: _Directory) -> list[DirEntryLike] | EnumerationSkip | None:
        """エントリの一覧。祖先へのループになっていて走査しないときは None。"""
        # 応答しない共有でも対象が分かるように、読み取りの前に出す。
        logger.info("scanning a directory: path=%s", self.scanning_path)
        # 全件読み切って閉じる。走査の途中で fd を開いたままにしない(9.2)。
        # 一覧の途中で失敗したら、読めた分は捨てる。
        list_entries = partial(self._list, directory.path)
        if directory.relative_path == "":
            with translating_root_errors(self.config.root, max_chars=self.path_max_chars):
                return self.retrier.run(list_entries)
        relocated = self._skip_if_relocated(directory)
        if relocated is not None:
            return relocated
        try:
            if self.config.follow_symlinks and self.retrier.run(
                partial(self._has_become_ancestor_loop, directory)
            ):
                self.consecutive_skips = 0
                self.summary.ignored_ancestor_loop += 1
                return None
            return self.retrier.run(list_entries)
        except OSError as error:
            failure = error
        return self._skip(failure, _DIRECTORY_UNREADABLE, directory.relative_path)

    def _skip_if_relocated(self, directory: _Directory) -> EnumerationSkip | None:
        """見つけた後で、途中のディレクトリがリンクに差し替わっていたら開かない(FS 4.7)。"""
        try:
            real_path = self.retrier.run(partial(self.fs.realpath_strict, directory.path))
        except OSError as error:
            return self._skip(error, _DIRECTORY_UNREADABLE, directory.relative_path)
        if is_real_path_allowed(
            real_path,
            root_real=self.root_real,
            relative_path=directory.relative_path,
            follow_symlinks=self.config.follow_symlinks,
        ):
            return None
        message = describe_path(
            RELOCATED_MESSAGE, directory.relative_path, max_chars=self.path_max_chars
        )
        return self._record_skip(EnumerationSkipReason.NOT_FOUND, message, directory.relative_path)

    def _has_become_ancestor_loop(self, directory: _Directory) -> bool:
        """見つけた後で、経路が祖先へのリンクに差し替わったか(FS 4.2。4.7)。

        判定の規則は、見つけたときと同じ(リンクで入るディレクトリが、手前のどれかと同じ)。
        """
        real_path = self.fs.realpath_strict(directory.path)
        if real_path == join_path(self.root_real, directory.relative_path):
            return False  # 経路にリンクがない
        path = self.config.root
        parent_real = self.root_real
        ancestors = {self._device_and_inode(path)}
        for name in directory.relative_path.split("/"):
            path = join_path(path, name)
            real = self.fs.realpath_strict(path)
            identity = self._device_and_inode(path)
            is_link = real != join_path(parent_real, name)
            if is_link and identity in ancestors:
                return True
            ancestors.add(identity)
            parent_real = real
        return False

    def _list(self, path: str) -> list[DirEntryLike]:
        with self.fs.scandir(path) as iterator:
            return list(iterator)

    def _examine(
        self, entry: DirEntryLike, directory: _Directory
    ) -> FoundTarget | DocumentRef | EnumerationSkip | None:
        """エントリを判定する。判定できなければスキップにする(4.4)。"""
        relative_path = directory.relative_prefix + entry.name
        try:
            return self.retrier.run(partial(self._judge, entry, directory, relative_path))
        except OSError as error:
            failure = error
        return self._skip(failure, _ENTRY_UNREADABLE, relative_path)

    def _skip(self, error: OSError, phrase: str, relative_path: str) -> EnumerationSkip:
        if error.errno in RESOURCE_EXHAUSTED_ERRNOS:
            raise error  # Crawler の側の障害を、個別の対象の失敗にしない
        message = describe_os_error(phrase, error, relative_path, max_chars=self.path_max_chars)
        return self._record_skip(classify_enumeration_skip(error), message, relative_path)

    def _record_skip(
        self, reason: EnumerationSkipReason, message: str, relative_path: str
    ) -> EnumerationSkip:
        self._ensure_root_readable()
        if not self.is_retry:
            self.consecutive_skips += 1
        self.summary.skipped += 1
        return EnumerationSkip(
            reason=reason,
            message=message,
            display_name=self._display_path(relative_path),
            consecutive_count=self.consecutive_skips,
            is_retry=self.is_retry,
        )

    def _ensure_root_readable(self) -> None:
        """共有全体の障害・マウント外れを、個別の対象の失敗と取り違えない(FS 4.6)。"""
        scanning_path = self.scanning_path
        self.scanning_path = "."  # ここで失敗したら、root の失敗としてログに出す
        with translating_root_errors(self.config.root, max_chars=self.path_max_chars):
            self.retrier.run(self._read_first_entry_of_root)
        self.scanning_path = scanning_path

    def _read_first_entry_of_root(self) -> DirEntryLike | None:
        # スキップのたびに全件を読むと、直下が大きい `root` で負荷が大きい。
        with self.fs.scandir(self.config.root) as iterator:
            return next(iterator, None)

    def _judge(
        self, entry: DirEntryLike, directory: _Directory, relative_path: str
    ) -> FoundTarget | DocumentRef | None:
        if not self.config.include_hidden and entry.name.startswith("."):
            self.summary.ignored_hidden += 1
            return None
        match_key = unicodedata.normalize("NFC", relative_path) if self.config.uses_patterns else ""
        # 種別の判定より先に除外する。読めないリンクも、除外すればスキップにならないようにする。
        if matches_any(self.config.exclude_patterns, match_key):
            # 除外に一致したディレクトリは開かず、配下も走査しない。
            self.summary.ignored_excluded += 1
            return None
        kind = self._classify(entry)
        if kind is None:
            return None
        if kind is _EntryKind.DIRECTORY:
            return self._judge_directory(entry, directory, relative_path)
        if entry.is_symlink():  # リンクの先を読めた(FS 4.6)
            self.consecutive_skips = 0
        included = has_default_extension(entry.name) or matches_any(
            self.config.include_patterns, match_key
        )
        if not included:
            self.summary.ignored_not_included += 1
            return None
        # `external_id` も `locator` も OS の名前を加工しない(NFC・置換は共通処理。8.1)。
        return DocumentRef(
            external_id=relative_path,
            locator=relative_path,
            size_hint=None,
            display_name=self._display_path(relative_path),
        )

    def _classify(self, entry: DirEntryLike) -> _EntryKind | None:
        """通常ファイルとディレクトリだけを対象にする。FIFO などは開くと戻らないので対象外。"""
        if not entry.is_symlink():
            if entry.is_dir(follow_symlinks=False):
                return _EntryKind.DIRECTORY
            if entry.is_file(follow_symlinks=False):
                return _EntryKind.FILE
            # FIFO・ソケット・デバイスと、判定の前に消えたエントリ。
            self.summary.ignored_other_kind += 1
            return None
        if not self.config.follow_symlinks:
            self.summary.ignored_symlink += 1
            return None
        return self._classify_symlink(entry)

    def _classify_symlink(self, entry: DirEntryLike) -> _EntryKind | None:
        try:
            if not is_inside(self.root_real, self.fs.realpath(entry.path)):
                self.summary.ignored_outside_root += 1
                return None
            if entry.is_dir():
                return _EntryKind.DIRECTORY
            if entry.is_file():
                return _EntryKind.FILE
        except OSError as error:
            if error.errno not in BROKEN_LINK_ERRNOS:
                raise  # 先の親が通れない EACCES など。無視せずスキップとして申告する。
        # 壊れたリンク(先がない・循環・先に至る途中が通常ファイル)と、通常でない種別の先。
        self.summary.ignored_broken_symlink += 1
        return None

    def _judge_directory(
        self, entry: DirEntryLike, directory: _Directory, relative_path: str
    ) -> FoundTarget | None:
        if not self.config.follow_symlinks:
            return FoundTarget(relative_path)
        device_and_inode = self._device_and_inode(entry.path)
        # 祖先へのループは、リンクで入るディレクトリだけが起こす。
        is_ancestor_loop = entry.is_symlink() and device_and_inode in self._ancestors_of(directory)
        self.consecutive_skips = 0  # `stat` まで成功した(FS 4.6)
        if is_ancestor_loop:
            self.summary.ignored_ancestor_loop += 1
            return None
        return FoundTarget(relative_path)

    def _ancestors_of(self, directory: _Directory) -> frozenset[DeviceAndInode]:
        if directory.ancestors is None:
            names = directory.relative_path.split("/") if directory.relative_path else []
            paths = [self.config.root] + [
                join_path(self.config.root, "/".join(names[:depth]))
                for depth in range(1, len(names) + 1)
            ]
            directory.ancestors = frozenset(self._device_and_inode(path) for path in paths)
        return directory.ancestors

    def _display_path(self, relative_path: str) -> str:
        return format_display_text(relative_path, max_chars=self.path_max_chars)

    def _device_and_inode(self, path: str) -> DeviceAndInode:
        file_stat = self.fs.stat(path)
        return (file_stat.device, file_stat.inode)


class FileSystemEnumerationSession(EnumerationSession):
    """列挙 1 回分。対象のキーは `root` からの相対パス(`root` は空文字列)。

    失敗(例外)の後の `explore` は、同じ例外を再送出する(調べ終えたことにしないため)。
    """

    order = ExplorationOrder.NEWEST_FIRST
    max_counted_targets = None

    def __init__(
        self,
        *,
        config: FileSystemConfig,
        fs: FsOps,
        root_real: str,
        path_max_chars: int,
        retrier: OsCallRetrier,
        resumed: bool,
    ) -> None:
        self._walker = _Walker(config, fs, root_real, path_max_chars, retrier)
        self._failure: BaseException | None = None
        self._is_closed = False
        self._is_summary_logged = False
        if resumed:
            self._walker.ensure_root_has_entries()

    def start_targets(self) -> tuple[str, ...]:
        return ("",)

    def explore(
        self, target: str, *, is_retry: bool = False
    ) -> Iterator[FoundTarget | DocumentRef | EnumerationSkip | TargetExplored]:
        self._ensure_usable()
        items = self._walker.walk(target, is_retry=is_retry)
        while True:
            try:
                item = next(items, None)
            except BaseException as error:
                self._failure = error
                # 中断は失敗ではない。
                if isinstance(error, Exception) and not isinstance(error, ConnectorInterrupted):
                    self._log_failure(error)
                raise
            if item is None:
                break
            yield item
            self._ensure_usable()
        yield TargetExplored()

    def ensure_source_available(self) -> None:
        self._ensure_usable()
        self._walker.ensure_root_has_entries()

    def finish_exploration(self, *, truncated: bool) -> None:
        if not self._is_summary_logged:
            self._is_summary_logged = True
            self._log_summary()

    def close(self) -> None:
        # 列挙は完了にも失敗にもならず、未完了のまま終わる(interface 3.3 の 1)。
        self._is_closed = True

    def _ensure_usable(self) -> None:
        if self._is_closed:
            raise RuntimeError("enumeration session is closed")
        if self._failure is not None:
            raise self._failure

    def _log_failure(self, error: Exception) -> None:
        if not isinstance(error, ConnectorError):
            # 例外のメッセージは出さず、型名と errno 名だけにする。
            error = to_connector_error(error, ErrorScope.SOURCE)
        path = self._walker.scanning_path
        # ほかの分類は `root` の読み取りの失敗で、説明文が `root` の絶対パスを含む。
        if error.category is ErrorCategory.CONNECTOR_INTERNAL_ERROR:
            logger.warning(
                "enumeration failed: path=%s reason=%s detail=%s",
                path,
                error.category.value,
                error.message,
            )
        else:
            logger.warning("enumeration failed: path=%s reason=%s", path, error.category.value)

    def _log_summary(self) -> None:
        summary = self._walker.summary
        logger.info(
            "file system enumeration completed: directories=%d documents=%d "
            "skipped=%d retries=%d "
            "ignored(hidden=%d symlink=%d other_kind=%d excluded=%d not_included=%d "
            "broken_symlink=%d outside_root=%d ancestor_loop=%d)",
            summary.directories_scanned,
            summary.documents_returned,
            summary.skipped,
            self._walker.retrier.retries_used,
            summary.ignored_hidden,
            summary.ignored_symlink,
            summary.ignored_other_kind,
            summary.ignored_excluded,
            summary.ignored_not_included,
            summary.ignored_broken_symlink,
            summary.ignored_outside_root,
            summary.ignored_ancestor_loop,
        )
