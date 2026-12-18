"""urllib3 の HTTPConnection / HTTPSConnection の _new_conn を差し替える(検査済みの IP への接続と、DeadlineGuard への登録を同じ場所で行う)。

依存する urllib3 の内部の API:
  - HTTPConnection._new_conn() -> socket.socket(HTTPConnection.connect() / HTTPSConnection.connect() が呼ぶ。戻り値のソケットを
    HTTPSConnection.connect() が TLS でラップする)
  - 属性: self.port, self.timeout, self.socket_options, self.source_address (_new_conn の元の実装が使う)
  - 例外の型: urllib3.exceptions.NewConnectionError / ConnectTimeoutError(元の _new_conn と同じ型にそろえる)
"""
import socket

from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

from guard import DeadlineGuard


class _PinnedMixin:
    guard: DeadlineGuard
    pinned_ip: str
    connect_timeout: float = 5.0
    events: list

    def _new_conn(self) -> socket.socket:  # type: ignore[override]
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # 作った直後、TCP 接続の前に登録する
            self.guard.register(sock)
            if self.socket_options:
                for opt in self.socket_options:
                    sock.setsockopt(*opt)
            sock.settimeout(self.connect_timeout)
            self.guard.log("connect-start")
            sock.connect((self.pinned_ip, self.port))
            self.guard.log("connected")
            sock.settimeout(self.timeout)
        except socket.timeout as e:
            sock.close()
            raise ConnectTimeoutError(self, f"Connection to {self.host} timed out.") from e
        except OSError as e:
            sock.close()
            raise NewConnectionError(self, f"Failed to establish a new connection: {e}") from e
        return sock


class PinnedHTTPConnection(_PinnedMixin, HTTPConnection):
    pass


class PinnedHTTPSConnection(_PinnedMixin, HTTPSConnection):
    pass
