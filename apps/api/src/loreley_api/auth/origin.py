"""書き込みの要求の `Origin` の検査(CSRF の対策。認証・認可設計書 5.5)。"""

import re

from starlette.datastructures import Headers

WRITE_METHODS: frozenset[str] = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# `chat` の Host の検査と同じ。
_LOOPBACK_HOST = re.compile(r"(127\.0\.0\.1|localhost|\[::1\])(:[0-9]{1,5})?", re.IGNORECASE)


def is_allowed_origin(headers: Headers, public_origin: str | None) -> bool:
    """`Origin` は必須。公開構成は `PUBLIC_ORIGIN`、ローカル構成は`Host` と比べる。"""
    origin = headers.get("origin")
    if public_origin is not None:
        return origin == public_origin
    host = headers.get("host", "")
    return _LOOPBACK_HOST.fullmatch(host) is not None and origin == f"http://{host}"
