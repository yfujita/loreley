import anyio
from anyio.abc import TaskStatus
from anyio.lowlevel import checkpoint

from loreley_mcp.limits import CallLimits


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def count_accepted_calls(limits: CallLimits, attempts: int = 30) -> int:
    return sum(limits.try_count_call() for _ in range(attempts))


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
