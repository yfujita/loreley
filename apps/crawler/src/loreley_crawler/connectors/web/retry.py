"""通信の失敗の分類と、列挙中のリトライ (a)(Web 設計書 7.5。CW-K-7・8・15、CW-P-18)。

失敗の型をここに置くのは、リトライの対象の判断がこの分類そのもので、`transport` はこのモジュールより
上の層(`transport` → `retry` の一方向。設計 12.1)だから。

`fetch` の要求はリトライしない(Crawler のリトライに任せる)ので、`EnumerationRetrier` は
列挙だけで使う。
"""

import copy
import logging
import random
import time
from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol

from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.common.retry import RandomSource, RetryPolicy, Sleep
from loreley_crawler.connectors.web.pacing import (
    RETRY_AFTER_STATUS_CODES,
    Interrupt,
    parse_retry_after,
    wait_interruptibly,
)
from loreley_crawler.connectors.web.settings import WebSettings

logger = ContextLogger(logging.getLogger("loreley_crawler.connectors.web"))

RETRYABLE_STATUS_CODES = frozenset({408, 429, 502, 503, 504})
_BACKOFF_MULTIPLIER = 2
_JITTER_RATIO = 0.2


class FailureKind(StrEnum):
    """応答が得られなかった理由(状態コードのある応答は失敗にせず、呼び出し側が分類する)。"""

    CONNECT = "connect"  # 名前解決・接続・TLS の確立の失敗
    TIMEOUT = "timeout"  # 接続・受信のタイムアウト、1 要求の期限切れ
    TRUNCATED = "truncated"  # 通信の途中の切断、`Content-Length` に満たない終了
    TLS_VERIFICATION = "tls_verification"
    ADDRESS_DENIED = "address_denied"
    BAD_RESPONSE = "bad_response"  # 状態行・ヘッダの不正
    DECODE_ERROR = "decode_error"  # `Content-Encoding` の展開の失敗
    BODY_TOO_LARGE = "body_too_large"
    REDIRECT_LOOP = "redirect_loop"
    TOO_MANY_REDIRECTS = "too_many_redirects"
    # Crawler の側の資源の不足(ソケット・名前解決のスレッドなど)。対象の失敗と区別する。
    RESOURCE_EXHAUSTED = "resource_exhausted"

    @property
    def is_retryable(self) -> bool:
        return self in (
            FailureKind.CONNECT,
            FailureKind.TIMEOUT,
            FailureKind.TRUNCATED,
            FailureKind.RESOURCE_EXHAUSTED,
        )


class TransportError(Exception):
    """要求が失敗した。

    `detail` は例外の型名・errno 名などで、例外のメッセージ・URL・応答の内容を含まない(設計 10.2)。
    `url` は失敗した段の URL そのままなので、説明文・ログには表示形にして使う。
    """

    def __init__(self, kind: FailureKind, detail: str, url: str) -> None:
        super().__init__(kind, detail, url)
        self.kind = kind
        self.detail = detail
        self.url = url

    def __str__(self) -> str:
        return f"{self.kind}: {self.detail}"


class RetryableResponse(Protocol):
    @property
    def status(self) -> int: ...

    def header(self, name: str) -> str | None: ...


def _utc_now() -> datetime:
    return datetime.now(UTC)


class EnumerationRetrier:
    """列挙 1 回につき 1 つ作る(リトライの総数の上限を、列挙の全体で数えるため)。"""

    def __init__(
        self,
        settings: WebSettings,
        *,
        interrupt: Interrupt | None = None,
        sleep: Sleep = time.sleep,
        random_source: RandomSource = random.random,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._policy = RetryPolicy(
            max_attempts=settings.retry_max_attempts,
            # 設定は 2 つの大小関係を検査しないので、初期値が上限を超えるときは上限に合わせる。
            initial_backoff_seconds=min(
                settings.retry_backoff_initial_seconds, settings.retry_backoff_max_seconds
            ),
            backoff_multiplier=_BACKOFF_MULTIPLIER,
            max_backoff_seconds=settings.retry_backoff_max_seconds,
            jitter_ratio=_JITTER_RATIO,
        )
        self._budget = settings.enumeration_retry_budget
        self._retry_after_max_secs = settings.retry_after_max_seconds
        self._interrupt = interrupt
        self._sleep = sleep
        self._random_source = random_source
        self._now = now
        self.retries_used = 0

    def with_unused_budget(self) -> "EnumerationRetrier":
        """同じ設定で、総数をまだ使っていないもの。"""
        retrier = copy.copy(self)
        retrier.retries_used = 0
        return retrier

    def run[ResponseT: RetryableResponse](
        self, operation: Callable[[], ResponseT], *, display_url: str
    ) -> ResponseT:
        """一時的な失敗の間、`operation` を繰り返す。`display_url` はログに出す表示形。

        尽きたとき(試行回数・総数・`Retry-After` の上限)は、最後の応答を返すか、最後の
        `TransportError` を送出する。したがって、ここから出た一時的な失敗は「尽きた」もの。
        """
        attempt = 1
        while True:
            try:
                response = operation()
            except TransportError as error:
                if not error.kind.is_retryable:
                    raise
                delay_secs = self._next_delay_secs(attempt, retry_after_secs=None)
                if delay_secs is None:
                    raise
                reason = str(error)
            else:
                if response.status not in RETRYABLE_STATUS_CODES:
                    return response
                delay_secs = self._next_delay_secs(attempt, self._retry_after_secs(response))
                if delay_secs is None:
                    return response
                reason = f"HTTP {response.status}"
            self.retries_used += 1
            logger.info(
                "リトライする(%s 回目の失敗: %s。%.1f 秒待つ): %s",
                attempt,
                reason,
                delay_secs,
                display_url,
            )
            wait_interruptibly(delay_secs, interrupt=self._interrupt, sleep=self._sleep)
            attempt += 1

    def _retry_after_secs(self, response: RetryableResponse) -> float | None:
        if response.status not in RETRY_AFTER_STATUS_CODES:
            return None
        return parse_retry_after(response.header("retry-after"), self._now())

    def _next_delay_secs(self, attempt: int, retry_after_secs: float | None) -> float | None:
        """次のリトライの前に待つ秒数。これ以上リトライしないときは None。"""
        if attempt >= self._policy.max_attempts or self.retries_used >= self._budget:
            return None
        backoff_secs = self._policy.backoff_seconds(attempt, self._random_source)
        if retry_after_secs is None:
            return backoff_secs
        if retry_after_secs > self._retry_after_max_secs:
            return None
        return max(backoff_secs, retry_after_secs)
