"""ホストごとの要求の間隔と、中断できる待ち(Web 設計書 7.3・11.3)。"""

import logging
import math
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.common.retry import Sleep, wait_with_checkpoint
from loreley_crawler.connectors.interface import ConnectorInterrupted

logger = ContextLogger(logging.getLogger("loreley_crawler.connectors.web"))

type Interrupt = Callable[[], bool]
# (スキーム, ホスト, ポート)
type Origin = tuple[str, str, int]

# `Retry-After` をペーシングに反映する状態コード。
RETRY_AFTER_STATUS_CODES = frozenset({429, 503})

_DELTA_SECONDS = re.compile(r"[0-9]+")


def raise_if_interrupted(interrupt: Interrupt | None) -> None:
    if interrupt is not None and interrupt():
        raise ConnectorInterrupted


def wait_interruptibly(seconds: float, *, interrupt: Interrupt | None, sleep: Sleep) -> None:
    """`seconds` 待つ。待ちは 1 秒以下に刻み、刻みの前と待ちの後に中断を確かめる。"""
    wait_with_checkpoint(seconds, checkpoint=lambda: raise_if_interrupted(interrupt), sleep=sleep)
    raise_if_interrupted(interrupt)


def parse_retry_after(value: str | None, now: datetime) -> float | None:
    """`Retry-After`(秒数か HTTP 日付)を、待つ秒数にする。負・解釈できない値は None。"""
    if value is None:
        return None
    text = value.strip()
    if _DELTA_SECONDS.fullmatch(text):
        # 桁数が極端な値は整数に変換せず、「上限を超える指定」として扱う。
        return int(text) if len(text) <= 9 else math.inf
    try:
        retry_at = parsedate_to_datetime(text)
    except (TypeError, ValueError, OverflowError):
        return None
    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=UTC)
    delay_secs = (retry_at - now).total_seconds()
    return delay_secs if delay_secs >= 0 else None


class Pacer:
    """ホストごとに「次に要求を送ってよい時刻」を持つ。Connector のインスタンスごとに 1 つ作る。"""

    def __init__(
        self,
        interval_secs: float,
        *,
        crawl_delay_max_secs: float,
        retry_after_max_secs: float,
        interrupt: Interrupt | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Sleep = time.sleep,
    ) -> None:
        self._interval_secs = interval_secs
        self._crawl_delay_max_secs = crawl_delay_max_secs
        self._retry_after_max_secs = retry_after_max_secs
        self._interrupt = interrupt
        self._monotonic = monotonic
        self._sleep = sleep
        self._next_request_at: dict[Origin, float] = {}
        self._crawl_delay_secs: dict[Origin, float] = {}

    def wait(self, origin: Origin) -> None:
        """要求の前に呼ぶ。中断の確認を兼ねる(待ちがなくても 1 回は確かめる)。"""
        wait_secs = self._next_request_at.get(origin, 0.0) - self._monotonic()
        wait_interruptibly(wait_secs, interrupt=self._interrupt, sleep=self._sleep)

    def finished(self, origin: Origin) -> None:
        """応答を受け終えた(または失敗した)ときに呼ぶ。"""
        interval_secs = max(self._interval_secs, self._crawl_delay_secs.get(origin, 0.0))
        self._postpone(origin, interval_secs)

    def defer(self, origin: Origin, retry_after_secs: float) -> None:
        """429・503 の `Retry-After` を受け取ったときに呼ぶ。"""
        if retry_after_secs > self._retry_after_max_secs:
            logger.warning(
                "Retry-After が上限を超えたので、上限の %s 秒にする", self._retry_after_max_secs
            )
        self._postpone(origin, min(retry_after_secs, self._retry_after_max_secs))

    def set_crawl_delay(self, origin: Origin, delay_secs: float) -> None:
        if delay_secs > self._crawl_delay_max_secs:
            logger.warning(
                "Crawl-delay が上限を超えたので、上限の %s 秒にする", self._crawl_delay_max_secs
            )
        self._crawl_delay_secs[origin] = min(delay_secs, self._crawl_delay_max_secs)

    def _postpone(self, origin: Origin, delay_secs: float) -> None:
        next_at = self._monotonic() + delay_secs
        self._next_request_at[origin] = max(self._next_request_at.get(origin, 0.0), next_at)
