"""`DeadlineGuard` の状態の遷移(Web 設計書 7.4・13.1)。Timer は差し替える。"""

import socket
from collections.abc import Callable, Iterator

import pytest

from loreley_crawler.connectors.web.deadline import DeadlineExpired, DeadlineGuard


class FakeTimer:
    def __init__(self, delay_secs: float, callback: Callable[[], None]) -> None:
        self.delay_secs = delay_secs
        self.fire = callback
        self.started = False
        self.cancelled = False

    def start(self) -> None:
        self.started = True

    def cancel(self) -> None:
        self.cancelled = True


class Guarded:
    def __init__(self) -> None:
        self.now = 100.0
        self.guard = DeadlineGuard(5, timer_factory=self._new_timer, monotonic=lambda: self.now)

    def _new_timer(self, delay_secs: float, callback: Callable[[], None]) -> FakeTimer:
        self.timer = FakeTimer(delay_secs, callback)
        return self.timer


@pytest.fixture
def guarded() -> Guarded:
    return Guarded()


@pytest.fixture
def pair() -> Iterator[tuple[socket.socket, socket.socket]]:
    ours, peer = socket.socketpair()
    peer.settimeout(1)
    with ours, peer:
        yield ours, peer


def test_starts_the_timer_at_the_start_of_the_request(guarded: Guarded) -> None:
    assert (guarded.timer.delay_secs, guarded.timer.started) == (5, True)
    assert not guarded.guard.expired


def test_remaining_time_counts_down_to_zero(guarded: Guarded) -> None:
    guarded.now += 2
    assert guarded.guard.remaining_secs() == 3
    guarded.now += 10
    assert guarded.guard.remaining_secs() == 0


def test_disarm_stops_the_timer_and_ignores_a_late_fire(guarded: Guarded) -> None:
    guarded.guard.disarm()
    guarded.timer.fire()

    assert guarded.timer.cancelled
    assert not guarded.guard.expired


def test_a_fire_just_before_disarm_counts_as_expired(guarded: Guarded) -> None:
    guarded.timer.fire()
    guarded.guard.disarm()

    assert guarded.guard.expired


def test_expiry_shuts_the_registered_socket_down(
    guarded: Guarded, pair: tuple[socket.socket, socket.socket]
) -> None:
    ours, peer = pair
    guarded.guard.register(ours)

    guarded.timer.fire()

    assert peer.recv(1) == b""
    assert ours.recv(1) == b""


def test_expiry_reaches_a_socket_detached_by_tls_wrapping(
    guarded: Guarded, pair: tuple[socket.socket, socket.socket]
) -> None:
    ours, peer = pair
    guarded.guard.register(ours)
    wrapped = socket.socket(fileno=ours.detach())

    with wrapped:
        guarded.timer.fire()

        assert peer.recv(1) == b""


def test_disarm_leaves_no_duplicate_of_the_socket(
    guarded: Guarded, pair: tuple[socket.socket, socket.socket]
) -> None:
    ours, peer = pair
    guarded.guard.register(ours)

    guarded.guard.disarm()
    ours.close()

    # 複製した fd が残っていれば、接続は閉じず、`recv` はタイムアウトする。
    assert peer.recv(1) == b""


def test_registering_the_next_socket_releases_the_previous_one(
    guarded: Guarded, pair: tuple[socket.socket, socket.socket]
) -> None:
    ours, peer = pair
    guarded.guard.register(ours)
    with socket.socket() as next_attempt:
        guarded.guard.register(next_attempt)
        ours.close()

        assert peer.recv(1) == b""


def test_a_socket_registered_after_expiry_is_closed(guarded: Guarded) -> None:
    guarded.timer.fire()
    sock = socket.socket()

    with pytest.raises(DeadlineExpired):
        guarded.guard.register(sock)

    assert sock.fileno() == -1


def test_expiry_before_connecting_ignores_the_shutdown_error(guarded: Guarded) -> None:
    with socket.socket() as not_connected:
        guarded.guard.register(not_connected)

        guarded.timer.fire()

    assert guarded.guard.expired


def test_the_real_timer_expires() -> None:
    ours, peer = socket.socketpair()
    with ours, peer:
        guard = DeadlineGuard(0.1)
        guard.register(ours)
        peer.settimeout(2)

        assert peer.recv(1) == b""
        assert guard.expired
        guard.disarm()
