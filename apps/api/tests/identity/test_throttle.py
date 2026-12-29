import pytest

from loreley_api.identity import TooManyAttemptsError
from loreley_api.identity.throttle import LoginThrottle
from tests.fakes.clock import FixedClock


def fail(throttle: LoginThrottle, username: str = "tanaka", times: int = 1) -> None:
    for _ in range(times):
        with throttle.attempt(username) as attempt:
            attempt.fail()


def assert_blocked(throttle: LoginThrottle, username: str = "tanaka") -> int:
    with pytest.raises(TooManyAttemptsError) as error_info, throttle.attempt(username):
        pass
    return error_info.value.retry_after_seconds


def test_the_name_is_blocked_for_60_seconds_from_the_fifth_attempt() -> None:
    clock = FixedClock()
    throttle = LoginThrottle(clock)
    fail(throttle, times=5)

    assert assert_blocked(throttle) == 60
    clock.advance(seconds=59.5)
    assert assert_blocked(throttle) == 1
    clock.advance(seconds=0.5)
    fail(throttle, times=5)  # 明けたら数え直す
    assert_blocked(throttle)


def test_other_names_are_not_affected() -> None:
    throttle = LoginThrottle(FixedClock())
    fail(throttle, times=5)

    fail(throttle, "suzuki")


def test_failures_older_than_15_minutes_are_forgotten() -> None:
    clock = FixedClock()
    throttle = LoginThrottle(clock)
    fail(throttle, times=4)
    clock.advance(seconds=15 * 60)

    fail(throttle, times=4)
    fail(throttle)
    assert_blocked(throttle)


def test_a_success_resets_the_count() -> None:
    throttle = LoginThrottle(FixedClock())
    fail(throttle, times=4)
    with throttle.attempt("tanaka") as attempt:
        attempt.succeed()

    fail(throttle, times=5)
    assert_blocked(throttle)


def test_attempts_waiting_for_their_result_are_counted() -> None:
    throttle = LoginThrottle(FixedClock())
    waiting = [throttle.attempt("tanaka") for _ in range(5)]
    for attempt in waiting:
        attempt.__enter__()

    assert_blocked(throttle)


def test_an_attempt_without_a_result_is_returned() -> None:
    throttle = LoginThrottle(FixedClock())
    fail(throttle, times=4)
    for _ in range(3):
        with pytest.raises(RuntimeError), throttle.attempt("tanaka"):
            raise RuntimeError

    fail(throttle)
    assert_blocked(throttle)


def test_the_oldest_name_is_dropped_when_there_are_too_many() -> None:
    throttle = LoginThrottle(FixedClock(), max_usernames=2)
    fail(throttle, "a", times=5)
    fail(throttle, "b")
    fail(throttle, "c")

    fail(throttle, "a")
