"""1 要求の全体の期限(Web 設計書 7.4。CW-P-39)。

受信の待ち(`settimeout`)は 1 回の受信ごとで、少しずつ届く応答は止まらない。期限の時刻に別スレッドの
Timer がソケットを `shutdown` して、受信待ち(TLS ハンドシェイクを含む)を戻す。
"""

import contextlib
import socket
import threading
import time
from collections.abc import Callable
from enum import Enum, auto
from typing import Protocol


class DeadlineExpired(Exception):
    """期限が切れた後に、ソケットを登録しようとした。"""


class CancellableTimer(Protocol):
    def start(self) -> None: ...

    def cancel(self) -> None: ...


type TimerFactory = Callable[[float, Callable[[], None]], CancellableTimer]


class _State(Enum):
    ARMED = auto()
    EXPIRED = auto()
    DISARMED = auto()


def _daemon_timer(delay_secs: float, callback: Callable[[], None]) -> threading.Timer:
    timer = threading.Timer(delay_secs, callback)
    timer.daemon = True
    return timer


class DeadlineGuard:
    """要求の開始で作り、要求の終わり(成功・失敗とも)に `disarm` する。

    状態は ARMED から EXPIRED か DISARMED への一方向。期限切れは、呼び出しの戻り値や例外ではなく
    `expired` で判定する(`shutdown` された応答は、途中までのヘッダのまま「成功」で返りうる)。
    """

    def __init__(
        self,
        deadline_secs: float,
        *,
        timer_factory: TimerFactory = _daemon_timer,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._monotonic = monotonic
        self._expires_at = monotonic() + deadline_secs
        self._lock = threading.Lock()
        self._state = _State.ARMED
        self._socket_handle: socket.socket | None = None
        self._timer = timer_factory(deadline_secs, self._expire)
        self._timer.start()

    @property
    def expired(self) -> bool:
        with self._lock:
            return self._state is _State.EXPIRED

    def remaining_secs(self) -> float:
        return max(self._expires_at - self._monotonic(), 0.0)

    def register(self, sock: socket.socket) -> None:
        """ソケットを作った直後(TCP 接続の前)に呼ぶ。期限切れなら閉じて `DeadlineExpired`。

        ソケットのオブジェクトではなく `dup` した fd を持つ。TLS の `wrap_socket` は元のソケットを
        `detach` するので、元のオブジェクトへの `shutdown` は効かない(ゲート G0 で確認)。
        """
        with self._lock:
            if self._state is _State.EXPIRED:
                sock.close()
                raise DeadlineExpired
            # 次のアドレスを試すときは、前のソケットの fd を手放す。
            self._close_socket_handle()
            self._socket_handle = sock.dup()

    def disarm(self) -> None:
        with self._lock:
            if self._state is _State.ARMED:
                self._state = _State.DISARMED
            self._close_socket_handle()
        self._timer.cancel()

    def _expire(self) -> None:
        with self._lock:
            if self._state is not _State.ARMED:
                return
            self._state = _State.EXPIRED
            if self._socket_handle is None:
                return
            # 失敗するのは接続の前や相手が閉じた後。状態が EXPIRED なので、結果は期限切れになる。
            with contextlib.suppress(OSError):
                self._socket_handle.shutdown(socket.SHUT_RDWR)

    def _close_socket_handle(self) -> None:
        if self._socket_handle is not None:
            self._socket_handle.close()
            self._socket_handle = None
