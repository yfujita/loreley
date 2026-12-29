"""ブロッキング処理のスレッドへの受け渡し(C 8.1。AAA-P-33)。

ハンドラ(`async def`)は、ブロッキングの I/O(OpenSearch・Crawler・プローブ)を、区分ごとの
上限つきでスレッドに渡す。待っている要求はイベントループの上で待ち(スレッドを占有しない)、
1 つの区分の遅延が他の区分に波及しない。**`anyio` を直接 import してよい唯一の場所**(D R5)。

- `run`: 1 回の呼び出し。終わるまで待つ(キャンセルされてもスレッドの終了を待つ。既定)。
- `run_all`: 複数の呼び出しを並行に実行し、全体の期限で打ち切る(EP-13)。期限を過ぎた呼び出しは
  `abandon_on_cancel=True` で放棄して戻る(anyio 4.16.0 の既定 `False` では、キャンセルがスレッドの
  終了まで効かず、期限で応答できないため。AAM-P-27)。放棄してもスレッドは中断できず、自身の
  タイムアウトまで走り続ける。放棄の時点で区分のトークンは返るので、そのスレッドは区分の上限の
  外に残りうる。
"""

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

import anyio
from anyio import CapacityLimiter, to_thread

# 同時実行の上限(設定にしない。C 8.1)。単一管理者の通常利用を前提に妥当と判断した値で、
# 負荷試験はしていない。放棄したスレッドはこの上限の外に残りうる(複数のリクエストが重なった
# ときの総数は保証しない)。
CATEGORY_OPENSEARCH = "opensearch"
CATEGORY_CRAWLER = "crawler"
CATEGORY_PROBE = "probe"
# EP-15(任意の GET/HEAD の中継)専用。内容が予測できず、1 回で最大約 20 秒スレッドを占有しうるので、
# 既存の管理機能の読み取り(`opensearch`)の枠を食わないよう分け、上限も小さくする。
CATEGORY_OPENSEARCH_REQUEST = "opensearch_request"
# Search API の読み取り(SEP-01〜03)専用。Admin の `opensearch` の枠を食わないよう分け、
# 値 16 は仮値(実測で見直す)。
CATEGORY_SEARCH = "search"
# 認証・認可の読み書き(資格情報の検証、セッション・トークン・利用者の操作)。
CATEGORY_AUTH = "auth"
# パスワードのハッシュの計算を含む操作。1 回で 64 MiB を使うので、同時に 2 件まで。
CATEGORY_PASSWORD_HASH = "password_hash"
DEFAULT_CATEGORY_LIMITS: Mapping[str, int] = {
    CATEGORY_OPENSEARCH: 16,
    CATEGORY_CRAWLER: 4,
    CATEGORY_PROBE: 8,
    CATEGORY_OPENSEARCH_REQUEST: 4,
    CATEGORY_SEARCH: 16,
    CATEGORY_AUTH: 16,
    CATEGORY_PASSWORD_HASH: 2,
}
# 枠の空きを待てる `run` の呼び出しの数の上限。ない区分は、いくつでも待つ。
# ハッシュの計算は遅いうえに未ログインで呼べる(ログイン)ので、待ちを際限なく積ませない。
DEFAULT_QUEUE_LIMITS: Mapping[str, int] = {CATEGORY_PASSWORD_HASH: 20}


class BlockingQueueFullError(Exception):
    """区分の待ちが上限に達していて、呼び出しを始めなかった。共通のハンドラが 503 にする。"""

    def __init__(self, category: str) -> None:
        super().__init__(f"the blocking queue is full: {category}")
        self.category = category


@dataclass(frozen=True)
class Abandoned:
    """`run_all` の期限までに終わらなかった呼び出し。呼び出し側が `timeout` などとして扱う。"""


class BlockingRunner:
    """区分ごとの `CapacityLimiter` で、ブロッキングの呼び出しをスレッドに渡す。"""

    def __init__(
        self,
        category_limits: Mapping[str, int] = DEFAULT_CATEGORY_LIMITS,
        queue_limits: Mapping[str, int] = DEFAULT_QUEUE_LIMITS,
    ) -> None:
        self._limiters = {
            category: CapacityLimiter(limit) for category, limit in category_limits.items()
        }
        self._queue_limits = queue_limits
        # `run` の実行中と待ちの数。`CapacityLimiter` の待ちの数は、`to_thread.run_sync` が枠を
        # 取る前に一度譲るため、同時に来た呼び出しを数え漏らすので使わない。
        self._num_calls: Counter[str] = Counter()

    async def run[T](self, category: str, function: Callable[..., T], *args: object) -> T:
        """`function(*args)` を `category` の枠でスレッドに渡し、終わるまで待つ。

        待ちに上限のある区分で上限に達していたら、待たずに `BlockingQueueFullError`。
        """
        limiter = self._limiter_of(category)
        queue_limit = self._queue_limits.get(category)
        if (
            queue_limit is not None
            and self._num_calls[category] >= limiter.total_tokens + queue_limit
        ):
            raise BlockingQueueFullError(category)
        self._num_calls[category] += 1
        try:
            return await to_thread.run_sync(function, *args, limiter=limiter)
        finally:
            self._num_calls[category] -= 1

    async def run_all[T](
        self, category: str, calls: Sequence[Callable[[], T]], deadline_seconds: float
    ) -> list[T | Abandoned]:
        """`calls` を並行に実行し、`calls` と同じ順の結果を返す。

        `deadline_seconds` までに終わらなかった呼び出し(枠の空きを待っていたものを含む)は
        `Abandoned`。呼び出しが例外を出したときは、他の呼び出しが終わった(または期限が来た)後に、
        最初の例外をそのまま送出する(Reader・プローブは例外を漏らさない前提で、想定外の扱い)。
        """
        limiter = self._limiter_of(category)
        results: list[T | Abandoned] = [Abandoned()] * len(calls)
        errors: list[Exception] = []

        async def run_one(index: int, call: Callable[[], T]) -> None:
            try:
                results[index] = await to_thread.run_sync(
                    call, abandon_on_cancel=True, limiter=limiter
                )
            except Exception as error:
                errors.append(error)

        with anyio.move_on_after(deadline_seconds):
            async with anyio.create_task_group() as task_group:
                for index, call in enumerate(calls):
                    task_group.start_soon(run_one, index, call)
        if errors:
            raise errors[0]
        return results

    def _limiter_of(self, category: str) -> CapacityLimiter:
        limiter = self._limiters.get(category)
        if limiter is None:
            raise ValueError(f"unknown blocking category: {category}")
        return limiter
