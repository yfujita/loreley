"""Tool 呼び出しの同時数と回数の制限(MA 4.3)。値は仮値の定数で、状態はメモリにだけ持つ。"""

import time
from collections.abc import Callable

import anyio

MAX_CONCURRENT_CALLS = 4
CALLS_PER_SECOND = 2.0
BURST_CALLS = 10


class CallLimits:
    """プロセス全体で 1 つ作って共有する。"""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        # 超えた分は待つ。待ちの打ち切りは、呼び出し側の期限が行う。
        self.concurrency_slot = anyio.Semaphore(MAX_CONCURRENT_CALLS)
        self._clock = clock
        self._tokens = float(BURST_CALLS)
        self._refilled_at = clock()

    def try_count_call(self) -> bool:
        """回数の上限内なら 1 回分を数えて `True`。超えていれば待たずに `False`。"""
        now = self._clock()
        refill = (now - self._refilled_at) * CALLS_PER_SECOND
        self._tokens = min(float(BURST_CALLS), self._tokens + refill)
        self._refilled_at = now
        if self._tokens < 1:
            return False
        self._tokens -= 1
        return True
