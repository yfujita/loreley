"""列挙中のリトライ (a)(Web 設計書 7.5・13.1)。待ち・乱数・時刻は差し替える。"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import pairwise

import pytest

from loreley_crawler.connectors.interface import ConnectorInterrupted
from loreley_crawler.connectors.web.retry import EnumerationRetrier, FailureKind, TransportError
from tests.connectors.web.transport_support import short_settings


@dataclass(frozen=True)
class FakeResponse:
    status: int
    retry_after: str | None = None

    def header(self, name: str) -> str | None:
        assert name == "retry-after"
        return self.retry_after


class Operation:
    """`outcomes` を順に返す(例外は送出する)。最後の 1 つは繰り返す。"""

    def __init__(self, *outcomes: FakeResponse | Exception) -> None:
        self._outcomes = list(outcomes)
        self.num_calls = 0

    def __call__(self) -> FakeResponse:
        self.num_calls += 1
        outcome = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class Retrying:
    def __init__(self, *, random_value: float = 0.0, interrupt=None, **settings: object) -> None:
        self.slept: list[float] = []
        self.retrier = EnumerationRetrier(
            short_settings(**settings),
            interrupt=interrupt,
            sleep=self.slept.append,
            random_source=lambda: random_value,
            now=lambda: datetime(2026, 12, 18, 12, 0, 0, tzinfo=UTC),
        )

    def run(self, operation: Operation) -> FakeResponse:
        return self.retrier.run(operation, display_url="http://site.test/page?…")

    @property
    def waited_secs(self) -> float:
        return sum(self.slept)


def failure(kind: FailureKind) -> TransportError:
    return TransportError(kind, "detail", "http://site.test/page")


RETRYABLE_KINDS = {
    FailureKind.CONNECT,
    FailureKind.TIMEOUT,
    FailureKind.TRUNCATED,
    FailureKind.RESOURCE_EXHAUSTED,
}


@pytest.mark.parametrize("kind", list(FailureKind))
def test_only_transient_failures_are_retried(kind: FailureKind) -> None:
    operation = Operation(failure(kind))

    with pytest.raises(TransportError):
        Retrying().run(operation)

    assert operation.num_calls == (3 if kind in RETRYABLE_KINDS else 1)


@pytest.mark.parametrize("status", [408, 429, 502, 503, 504])
def test_transient_statuses_are_retried_and_returned_when_exhausted(status: int) -> None:
    operation = Operation(FakeResponse(status))

    assert Retrying().run(operation).status == status
    assert operation.num_calls == 3


@pytest.mark.parametrize("status", [200, 204, 302, 404, 423, 425, 500, 501, 505])
def test_other_statuses_are_returned_at_once(status: int) -> None:
    operation = Operation(FakeResponse(status))

    assert Retrying().run(operation).status == status
    assert operation.num_calls == 1


def test_recovers_after_a_transient_failure() -> None:
    operation = Operation(failure(FailureKind.TRUNCATED), FakeResponse(200))
    retrying = Retrying()

    assert retrying.run(operation).status == 200
    assert (retrying.retrier.retries_used, retrying.waited_secs) == (1, 1)


@pytest.mark.parametrize(
    ("random_value", "expected_waits"), [(0.0, [1, 2, 4, 5]), (1.0, [0.8, 1.6, 3.2, 4])]
)
def test_backoff_doubles_up_to_the_limit_with_jitter(
    random_value: float, expected_waits: list[float]
) -> None:
    retrying = Retrying(
        random_value=random_value, retry_max_attempts=5, retry_backoff_max_seconds=5
    )
    waited_before_each_try: list[float] = []

    def operation() -> FakeResponse:
        waited_before_each_try.append(retrying.waited_secs)
        return FakeResponse(503)

    retrying.retrier.run(operation, display_url="u")

    waits = [after - before for before, after in pairwise(waited_before_each_try)]
    assert waits == pytest.approx(expected_waits)


def test_an_initial_backoff_over_the_limit_is_capped() -> None:
    retrying = Retrying(retry_backoff_initial_seconds=10, retry_backoff_max_seconds=2)

    retrying.run(Operation(FakeResponse(503)))

    assert retrying.waited_secs == 4


@pytest.mark.parametrize(
    ("retry_after", "expected_wait_secs"),
    [
        ("30", 30),
        ("0", 1),
        ("Fri, 18 Dec 2026 12:00:20 GMT", 20),
        ("Fri, 18 Dec 2026 11:00:00 GMT", 1),
        ("-5", 1),
        ("later", 1),
    ],
)
def test_waits_the_longer_of_backoff_and_retry_after(
    retry_after: str, expected_wait_secs: float
) -> None:
    retrying = Retrying(retry_max_attempts=2)

    retrying.run(Operation(FakeResponse(429, retry_after), FakeResponse(200)))

    assert retrying.waited_secs == expected_wait_secs


@pytest.mark.parametrize("retry_after", ["121", "Fri, 18 Dec 2026 13:00:00 GMT"])
def test_a_retry_after_over_the_limit_exhausts_at_once(retry_after: str) -> None:
    retrying = Retrying()
    operation = Operation(FakeResponse(503, retry_after))

    assert retrying.run(operation).status == 503
    assert (operation.num_calls, retrying.waited_secs) == (1, 0)


def test_retry_after_is_only_read_for_429_and_503() -> None:
    retrying = Retrying(retry_max_attempts=2)

    retrying.run(Operation(FakeResponse(504, "3600"), FakeResponse(200)))

    assert retrying.waited_secs == 1


def test_the_budget_is_shared_by_the_whole_enumeration() -> None:
    retrying = Retrying(enumeration_retry_budget=3)
    first, second, third = (Operation(FakeResponse(503)) for _ in range(3))

    for operation in (first, second, third):
        retrying.run(operation)

    assert (first.num_calls, second.num_calls, third.num_calls) == (3, 2, 1)
    assert retrying.retrier.retries_used == 3


@pytest.mark.parametrize("settings", [{"enumeration_retry_budget": 0}, {"retry_max_attempts": 1}])
def test_retries_can_be_turned_off(settings: dict) -> None:
    operation = Operation(failure(FailureKind.CONNECT))

    with pytest.raises(TransportError):
        Retrying(**settings).run(operation)

    assert operation.num_calls == 1


def test_the_wait_can_be_interrupted() -> None:
    operation = Operation(FakeResponse(429, "60"))
    retrying = Retrying(interrupt=lambda: True)

    with pytest.raises(ConnectorInterrupted):
        retrying.run(operation)

    assert (operation.num_calls, retrying.slept) == (1, [])


def test_other_exceptions_are_not_retried() -> None:
    operation = Operation(ConnectorInterrupted())

    with pytest.raises(ConnectorInterrupted):
        Retrying().run(operation)

    assert operation.num_calls == 1


def test_each_retry_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        Retrying().run(
            Operation(FakeResponse(503), failure(FailureKind.TIMEOUT), FakeResponse(200))
        )

    messages = [r.getMessage() for r in caplog.records]
    assert len(messages) == 2
    assert "HTTP 503" in messages[0] and "timeout: detail" in messages[1]
    assert all(m.endswith("http://site.test/page?…") for m in messages)
