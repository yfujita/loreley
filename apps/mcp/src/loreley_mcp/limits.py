"""Tool 呼び出しの同時数と回数の制限(MA 4.3、認証・認可設計書 13.2)。

値は定数で、状態はメモリにだけ持つ。
"""

import hashlib
import time
from collections.abc import Callable

import anyio

MAX_CONCURRENT_CALLS = 4
# トークンごとの回数。1 人の連続呼び出しで、ほかの利用者を止めないために分ける。
CALLS_PER_SECOND = 2.0
BURST_CALLS = 10
# 全体の回数。でたらめなトークンを変えながら送られたときの上限。
TOTAL_CALLS_PER_SECOND = 10.0
TOTAL_BURST_CALLS = 30


class _RateBucket:
    """1 秒あたり `rate` 回で回復し、`burst` 回まで続けて呼べる枠。"""

    def __init__(self, *, rate: float, burst: int, now: float) -> None:
        self._rate = rate
        self._burst = float(burst)
        self._remaining = self._burst
        self._refilled_at = now

    def refill(self, now: float) -> None:
        refilled = self._remaining + (now - self._refilled_at) * self._rate
        self._remaining = min(self._burst, refilled)
        self._refilled_at = now

    @property
    def has_call(self) -> bool:
        return self._remaining >= 1

    @property
    def is_full(self) -> bool:
        return self._remaining >= self._burst

    def take(self) -> None:
        self._remaining -= 1


class CallLimits:
    """プロセス全体で 1 つ作って共有する。"""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        # 超えた分は待つ。待ちの打ち切りは、呼び出し側の期限が行う。
        self.concurrency_slot = anyio.Semaphore(MAX_CONCURRENT_CALLS)
        self._clock = clock
        self._total_bucket = _RateBucket(
            rate=TOTAL_CALLS_PER_SECOND, burst=TOTAL_BURST_CALLS, now=clock()
        )
        # キーはトークンの SHA-256(生のトークンは持たない)。
        self._token_buckets: dict[bytes, _RateBucket] = {}

    @property
    def num_token_buckets(self) -> int:
        return len(self._token_buckets)

    def try_count_call(self, token: str) -> bool:
        """回数の上限内なら 1 回分を数えて `True`。超えていれば待たずに `False`。

        拒否した呼び出しは、どちらの枠も使わず、新しい枠も作らない。
        """
        now = self._clock()
        self._discard_refilled_buckets(now)
        key = hashlib.sha256(token.encode()).digest()
        token_bucket = self._token_buckets.get(key) or _RateBucket(
            rate=CALLS_PER_SECOND, burst=BURST_CALLS, now=now
        )
        self._total_bucket.refill(now)
        if not (token_bucket.has_call and self._total_bucket.has_call):
            return False
        token_bucket.take()
        self._total_bucket.take()
        self._token_buckets[key] = token_bucket
        return True

    def _discard_refilled_buckets(self, now: float) -> None:
        """満タンに戻った枠は、新しく作る枠と同じなので捨てる。

        枠は全体の上限内の呼び出しでしか増えないので、数は増え続けず、毎回の走査も軽い。
        """
        for key, bucket in list(self._token_buckets.items()):
            bucket.refill(now)
            if bucket.is_full:
                del self._token_buckets[key]
