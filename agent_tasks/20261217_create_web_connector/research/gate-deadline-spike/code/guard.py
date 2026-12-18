"""DeadlineGuard 相当(スパイク用)。設計書 7.4 の形: 要求の開始で作り、ソケットを作った直後(TCP 接続の前)に登録する。

状態は armed -> (expired | disarmed) の一方向。Timer の発火は、ロックの中で expired にしてから shutdown を呼ぶ。
スパイクで確かめたいこと: TLS ハンドシェイクで SSLContext.wrap_socket が元の socket を detach()(fd が -1 になる)するため、
「作った直後のソケットのオブジェクト」をそのまま保持する形(dup=False)では、ハンドシェイク中の shutdown が効かないのでは、という点。
dup=True は、登録時に dup した別の fd(同じ接続を指す)を保持する形。
"""
import socket
import threading
import time


class DeadlineExpired(Exception):
    pass


class DeadlineGuard:
    def __init__(self, deadline_secs: float, dup: bool = True, safety_secs: float | None = None):
        # safety_secs: 負の対照(dup=False)で、期限で止まらなくても検証が終わるようにする安全弁。dup した別の fd で shutdown する
        self._dup = dup
        self._safety_handle = None
        self._safety_timer = None
        if safety_secs is not None:
            self._safety_timer = threading.Timer(safety_secs, self._safety_fire)
            self._safety_timer.daemon = True
        self._lock = threading.Lock()
        self._state = "armed"
        self._handle = None
        self.events: list[tuple[float, str]] = []
        self.shutdown_error: str | None = None
        self._timer = threading.Timer(deadline_secs, self._fire)
        self._timer.daemon = True
        self.t_start = time.monotonic()

    def log(self, name):
        self.events.append((time.monotonic() - self.t_start, name))

    def start(self):
        self._timer.start()
        if self._safety_timer is not None:
            self._safety_timer.start()

    def _safety_fire(self):
        with self._lock:
            if self._safety_handle is None:
                return
            try:
                self._safety_handle.shutdown(socket.SHUT_RDWR)
                self.log("safety-shutdown")
            except OSError:
                pass

    def register(self, sock: socket.socket):
        """ソケットを作った直後(connect の前)に呼ぶ。EXPIRED なら閉じて例外にする。"""
        with self._lock:
            if self._state == "expired":
                sock.close()
                raise DeadlineExpired("expired before register")
            self._handle = sock.dup() if self._dup else sock
            if self._safety_timer is not None:
                self._safety_handle = sock.dup()
            self.log("registered")

    def _fire(self):
        with self._lock:
            if self._state != "armed":
                return
            self._state = "expired"
            self.log("fire")
            if self._handle is None:
                return
            try:
                self._handle.shutdown(socket.SHUT_RDWR)
                self.log("shutdown-ok")
            except OSError as e:
                self.shutdown_error = f"{type(e).__name__}: {e}"
                self.log("shutdown-oserror")

    def disarm(self):
        with self._lock:
            if self._state == "armed":
                self._state = "disarmed"
            if self._dup and self._handle is not None:
                self._handle.close()
            if self._safety_handle is not None:
                self._safety_handle.close()
                self._safety_handle = None
        self._timer.cancel()
        if self._safety_timer is not None:
            self._safety_timer.cancel()

    @property
    def expired(self) -> bool:
        with self._lock:
            return self._state == "expired"
