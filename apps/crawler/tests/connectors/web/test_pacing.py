"""ペーシングと中断できる待ち(Web 設計書 7.3・11.3・13.1)。時計と待ちは差し替える。"""

import logging
import math
from datetime import UTC, datetime

import pytest

from loreley_crawler.connectors.interface import ConnectorInterrupted
from loreley_crawler.connectors.web.pacing import Pacer, parse_retry_after

SITE = ("https", "site.test", 443)
OTHER = ("https", "other.test", 443)


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def sleep(self, secs: float) -> None:
        self.slept.append(secs)
        self.now += secs

    def waited(self, pacer: Pacer, origin=SITE) -> float:
        before = self.now
        pacer.wait(origin)
        return self.now - before


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def new_pacer(clock: FakeClock, interval_secs: float = 2.5, interrupt=None) -> Pacer:
    return Pacer(
        interval_secs,
        crawl_delay_max_secs=30,
        retry_after_max_secs=120,
        interrupt=interrupt,
        monotonic=lambda: clock.now,
        sleep=clock.sleep,
    )


def test_the_first_request_to_a_host_does_not_wait(clock: FakeClock) -> None:
    assert clock.waited(new_pacer(clock)) == 0


def test_waits_the_interval_after_finishing_in_slices_of_one_second(clock: FakeClock) -> None:
    pacer = new_pacer(clock)
    pacer.finished(SITE)

    assert clock.waited(pacer) == 2.5
    assert clock.slept == [1.0, 1.0, 0.5]


def test_time_already_spent_is_not_waited_again(clock: FakeClock) -> None:
    pacer = new_pacer(clock)
    pacer.finished(SITE)
    clock.now += 2

    assert clock.waited(pacer) == 0.5


def test_hosts_are_paced_separately(clock: FakeClock) -> None:
    pacer = new_pacer(clock)
    pacer.finished(SITE)

    assert clock.waited(pacer, OTHER) == 0


@pytest.mark.parametrize(("crawl_delay_secs", "expected_secs"), [(1, 2), (10, 10), (90, 30)])
def test_the_longer_of_interval_and_crawl_delay_is_used(
    clock: FakeClock, crawl_delay_secs: float, expected_secs: float
) -> None:
    pacer = new_pacer(clock, interval_secs=2)
    pacer.set_crawl_delay(SITE, crawl_delay_secs)
    pacer.finished(SITE)

    assert clock.waited(pacer) == expected_secs


def test_a_crawl_delay_applies_only_to_its_host(clock: FakeClock) -> None:
    pacer = new_pacer(clock, interval_secs=2)
    pacer.set_crawl_delay(SITE, 30)
    pacer.finished(OTHER)

    assert clock.waited(pacer, OTHER) == 2


@pytest.mark.parametrize(("retry_after_secs", "expected_secs"), [(1, 2.5), (60, 60), (9999, 120)])
def test_retry_after_postpones_up_to_the_limit(
    clock: FakeClock, retry_after_secs: float, expected_secs: float
) -> None:
    pacer = new_pacer(clock)
    pacer.defer(SITE, retry_after_secs)
    pacer.finished(SITE)

    assert clock.waited(pacer) == expected_secs


def test_capping_is_logged(clock: FakeClock, caplog: pytest.LogCaptureFixture) -> None:
    pacer = new_pacer(clock)
    with caplog.at_level(logging.WARNING):
        pacer.defer(SITE, math.inf)
        pacer.set_crawl_delay(SITE, 90)

    assert [r.levelname for r in caplog.records] == ["WARNING", "WARNING"]


@pytest.mark.parametrize("num_checks_before_interrupt", [0, 1, 2])
def test_interrupt_is_noticed_between_slices(
    clock: FakeClock, num_checks_before_interrupt: int
) -> None:
    checks: list[bool] = []

    def interrupt() -> bool:
        checks.append(len(checks) >= num_checks_before_interrupt)
        return checks[-1]

    pacer = new_pacer(clock, interrupt=interrupt)
    pacer.finished(SITE)

    with pytest.raises(ConnectorInterrupted):
        pacer.wait(SITE)

    assert clock.slept == [1.0] * num_checks_before_interrupt


def test_interrupt_is_checked_even_without_waiting(clock: FakeClock) -> None:
    pacer = new_pacer(clock, interrupt=lambda: True)

    with pytest.raises(ConnectorInterrupted):
        pacer.wait(SITE)


NOW = datetime(2026, 12, 18, 12, 0, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0", 0),
        ("120", 120),
        (" 5 ", 5),
        ("9" * 5000, math.inf),
        ("Fri, 18 Dec 2026 12:00:30 GMT", 30),
        ("Fri, 18 Dec 2026 12:00:00 GMT", 0),
        ("Fri, 18 Dec 2026 12:00:30", 30),
        ("Fri, 18 Dec 2026 11:59:59 GMT", None),
        ("-1", None),
        ("+5", None),
        ("1.5", None),
        ("soon", None),
        ("Fri, 99 Dec 99999 12:00:30 GMT", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_retry_after(value: str | None, expected: float | None) -> None:
    assert parse_retry_after(value, NOW) == expected
