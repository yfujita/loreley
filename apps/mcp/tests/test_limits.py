import anyio
from anyio.abc import TaskStatus
from anyio.lowlevel import checkpoint

from loreley_mcp.limits import CallLimits


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


TOKEN = "lrly_" + "A" * 43


def token_of(number: int) -> str:
    return f"{number:043d}"


def count_accepted_calls(limits: CallLimits, attempts: int = 30, token: str = TOKEN) -> int:
    return sum(limits.try_count_call(token) for _ in range(attempts))


def count_accepted_tokens(limits: CallLimits, numbers: range) -> int:
    """1 回ずつ、違うトークンで呼ぶ。"""
    return sum(limits.try_count_call(token_of(number)) for number in numbers)


def test_ten_calls_are_accepted_in_a_row() -> None:
    assert count_accepted_calls(CallLimits(clock=FakeClock())) == 10


def test_two_calls_are_refilled_per_second() -> None:
    clock = FakeClock()
    limits = CallLimits(clock=clock)
    count_accepted_calls(limits)

    clock.now += 0.4
    assert count_accepted_calls(limits) == 0
    clock.now += 0.1
    assert count_accepted_calls(limits) == 1
    clock.now += 1.0
    assert count_accepted_calls(limits) == 2


def test_the_burst_does_not_grow_after_a_long_pause() -> None:
    clock = FakeClock()
    limits = CallLimits(clock=clock)

    clock.now += 3600

    assert count_accepted_calls(limits) == 10


def test_a_token_over_its_limit_does_not_stop_another_token() -> None:
    limits = CallLimits(clock=FakeClock())
    count_accepted_calls(limits)

    assert count_accepted_calls(limits, token=token_of(1)) == 10


def test_all_tokens_together_are_limited_to_thirty_calls_in_a_row() -> None:
    limits = CallLimits(clock=FakeClock())

    assert count_accepted_tokens(limits, range(100)) == 30
    assert limits.num_token_buckets == 30


def test_the_total_is_refilled_by_ten_calls_per_second() -> None:
    clock = FakeClock()
    limits = CallLimits(clock=clock)
    count_accepted_tokens(limits, range(100))

    clock.now += 0.5

    assert count_accepted_tokens(limits, range(100, 200)) == 5


def test_a_call_rejected_by_its_token_does_not_use_the_total() -> None:
    limits = CallLimits(clock=FakeClock())

    assert count_accepted_calls(limits, attempts=1000) == 10
    assert count_accepted_tokens(limits, range(100)) == 20


def test_a_call_rejected_by_the_total_does_not_use_its_token() -> None:
    clock = FakeClock()
    limits = CallLimits(clock=clock)
    count_accepted_tokens(limits, range(30))

    assert count_accepted_calls(limits) == 0
    clock.now += 1.0

    assert count_accepted_calls(limits) == 10


def test_refilled_buckets_are_discarded() -> None:
    clock = FakeClock()
    limits = CallLimits(clock=clock)
    count_accepted_calls(limits)

    clock.now += 4.9
    limits.try_count_call(token_of(1))
    assert limits.num_token_buckets == 2
    # 使い切った枠も、5 秒で満タンに戻って捨てられる。
    clock.now += 0.6
    limits.try_count_call(token_of(2))
    assert limits.num_token_buckets == 1


async def hold_slot(
    limits: CallLimits,
    release: anyio.Event,
    *,
    task_status: TaskStatus[anyio.CancelScope] = anyio.TASK_STATUS_IGNORED,
) -> None:
    with anyio.CancelScope() as scope:
        task_status.started(scope)
        async with limits.concurrency_slot:
            await release.wait()


async def settle() -> None:
    for _ in range(5):
        await checkpoint()


def test_the_fifth_concurrent_call_waits() -> None:
    async def main() -> None:
        limits = CallLimits()
        release = anyio.Event()
        async with anyio.create_task_group() as tasks:
            for _ in range(5):
                await tasks.start(hold_slot, limits, release)
            await settle()

            statistics = limits.concurrency_slot.statistics()
            assert (limits.concurrency_slot.value, statistics.tasks_waiting) == (0, 1)
            release.set()

        assert limits.concurrency_slot.value == 4

    anyio.run(main)


def test_cancelling_a_running_call_frees_its_slot() -> None:
    async def main() -> None:
        limits = CallLimits()
        release = anyio.Event()
        async with anyio.create_task_group() as tasks:
            scopes = [await tasks.start(hold_slot, limits, release) for _ in range(4)]
            await settle()
            scopes[0].cancel()
            await settle()

            assert limits.concurrency_slot.value == 1
            with anyio.fail_after(1):
                async with limits.concurrency_slot:
                    pass
            release.set()

    anyio.run(main)


def test_cancelling_a_waiting_call_does_not_lose_a_slot() -> None:
    async def main() -> None:
        limits = CallLimits()
        release = anyio.Event()
        async with anyio.create_task_group() as tasks:
            for _ in range(4):
                await tasks.start(hold_slot, limits, release)
            waiting = await tasks.start(hold_slot, limits, release)
            await settle()
            waiting.cancel()
            await settle()
            release.set()

        assert limits.concurrency_slot.value == 4
        with anyio.fail_after(1):
            async with limits.concurrency_slot:
                pass

    anyio.run(main)
