"""Host と Origin の検証(CAA 6.1)。

DNS rebinding と、ほかのサイトのページからの呼び出し(LLM の費用の発生、文書の読み出し)を防ぐ。
"""

import re

from starlette.datastructures import Headers

from loreley_chat.contract import RequestRefusal, RequestRefusedError

_LOOPBACK_HOST = re.compile(r"(127\.0\.0\.1|localhost|\[::1\])(:[0-9]{1,5})?", re.IGNORECASE)


def require_loopback_host(headers: Headers) -> None:
    if _LOOPBACK_HOST.fullmatch(headers.get("host", "")) is None:
        raise RequestRefusedError(RequestRefusal.HOST_NOT_ALLOWED)


def require_same_origin(headers: Headers) -> None:
    """`Origin` は必須。ブラウザは POST に必ず付ける。"""
    if headers.get("origin") != f"http://{headers.get('host', '')}":
        raise RequestRefusedError(RequestRefusal.ORIGIN_NOT_ALLOWED)
