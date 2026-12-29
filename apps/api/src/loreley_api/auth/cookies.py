"""セッションの Cookie(認証・認可設計書 5.2)。`chat` も同じ規則で名前を求める。"""

from starlette.requests import HTTPConnection
from starlette.responses import Response

from loreley_api.identity import SESSION_LIFETIME


class SessionCookie:
    def __init__(self, *, is_public: bool) -> None:
        # `__Host-` は `Secure` が要るので、HTTP のローカル構成では使えない。
        self.name = "__Host-loreley_session" if is_public else "loreley_session"
        self._is_secure = is_public

    def token_of(self, connection: HTTPConnection) -> str | None:
        return connection.cookies.get(self.name)

    def attach(self, response: Response, token: str) -> None:
        self._write(response, token, max_age=int(SESSION_LIFETIME.total_seconds()))

    def clear(self, response: Response) -> None:
        self._write(response, "", max_age=0)

    def _write(self, response: Response, value: str, *, max_age: int) -> None:
        # 削除も、名前と属性が同じでないとブラウザが受け付けないので、同じ場所で書く。
        response.set_cookie(
            self.name,
            value,
            max_age=max_age,
            path="/",
            secure=self._is_secure,
            httponly=True,
            samesite="lax",
        )
