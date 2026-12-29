"""ログイン試行の制限(ユーザー名ごと)。状態はメモリに持つ(`api` は単一プロセス)。"""

import math
import threading
from collections import OrderedDict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from loreley_api.common.clock import Clock
from loreley_api.identity.errors import TooManyAttemptsError

MAX_FAILURES = 5
FAILURE_WINDOW = timedelta(minutes=15)
BLOCK_DURATION = timedelta(seconds=60)
MAX_TRACKED_USERNAMES = 10_000


@dataclass
class _Failures:
    # 失敗した(または結果待ちの)試行を予約した時刻。古い順。
    reserved_at: list[datetime] = field(default_factory=list)
    blocked_until: datetime | None = None


class LoginAttempt:
    """予約した 1 回の試行。`succeed`・`fail` のどちらも呼ばずに抜けると、予約を返す。"""

    def __init__(self) -> None:
        self.is_succeeded = False
        self.is_failed = False

    def succeed(self) -> None:
        self.is_succeeded = True

    def fail(self) -> None:
        self.is_failed = True


class LoginThrottle:
    def __init__(self, clock: Clock, *, max_usernames: int = MAX_TRACKED_USERNAMES) -> None:
        self._clock = clock
        self._max_usernames = max_usernames
        self._lock = threading.Lock()
        self._failures: OrderedDict[str, _Failures] = OrderedDict()

    @contextmanager
    def attempt(self, username: str) -> Iterator[LoginAttempt]:
        """照合の前に 1 回分を予約する。遮断中は `TooManyAttemptsError`。

        結果が出てから数えると、同時に送られた要求が全部、上限の確認を通ってしまう。
        """
        failures, reserved_at = self._reserve(username)
        attempt = LoginAttempt()
        try:
            yield attempt
        finally:
            if attempt.is_succeeded:
                self._reset(username)
            elif not attempt.is_failed:
                self._release(failures, reserved_at)

    def _reserve(self, username: str) -> tuple[_Failures, datetime]:
        with self._lock:
            now = self._clock.now()
            failures = self._failures.get(username)
            if failures is not None and failures.blocked_until is not None:
                if now < failures.blocked_until:
                    remaining = (failures.blocked_until - now).total_seconds()
                    raise TooManyAttemptsError(retry_after_seconds=math.ceil(remaining))
                # 遮断が明けたら数え直す。
                failures = None
            if failures is None:
                failures = self._failures[username] = _Failures()
            self._failures.move_to_end(username)
            while len(self._failures) > self._max_usernames:
                self._failures.popitem(last=False)
            failures.reserved_at = [
                reserved for reserved in failures.reserved_at if now - reserved < FAILURE_WINDOW
            ]
            failures.reserved_at.append(now)
            if len(failures.reserved_at) >= MAX_FAILURES:
                failures.blocked_until = now + BLOCK_DURATION
            return failures, now

    def _reset(self, username: str) -> None:
        with self._lock:
            self._failures.pop(username, None)

    def _release(self, failures: _Failures, reserved_at: datetime) -> None:
        with self._lock:
            # 数え直した後の別の記録からは引かない(古い記録を持ったままなので、影響がない)。
            if reserved_at in failures.reserved_at:
                failures.reserved_at.remove(reserved_at)
            if len(failures.reserved_at) < MAX_FAILURES:
                failures.blocked_until = None
