"""Host と Origin の検証(CAA 6.1、認証・認可設計書 13.3)。

DNS rebinding と、ほかのサイトのページからの呼び出し(LLM の費用の発生、文書の読み出し)を防ぐ。
`public_origin` が空ならローカル構成、設定されていれば公開構成。
"""

import re

from starlette.datastructures import Headers

from loreley_chat.contract import RequestRefusal, RequestRefusedError

_LOOPBACK_HOST = re.compile(r"(127\.0\.0\.1|localhost|\[::1\])(:[0-9]{1,5})?", re.IGNORECASE)


def require_allowed_host(headers: Headers, public_origin: str) -> None:
    """公開構成では、前段のプロキシが渡す Host が決まらないので調べない。"""
    if not public_origin and _LOOPBACK_HOST.fullmatch(headers.get("host", "")) is None:
        raise RequestRefusedError(RequestRefusal.HOST_NOT_ALLOWED)


def require_same_origin(headers: Headers, public_origin: str) -> None:
    """`Origin` は必須。ブラウザは POST に必ず付ける。"""
    expected = public_origin or f"http://{headers.get('host', '')}"
    if headers.get("origin") != expected:
        raise RequestRefusedError(RequestRefusal.ORIGIN_NOT_ALLOWED)
