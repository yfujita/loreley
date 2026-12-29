"""公開構成の Origin(`PUBLIC_ORIGIN`)の正規化(純粋関数)。

ブラウザが送る `Origin` と文字列で比べられる形にする。`chat` は別のパッケージなので同じ実装を
複製し、同じ入力と期待値の表を両方の単体テストに置く。要求の `Origin` は正規化しない。
"""

import re
from urllib.parse import urlsplit

from loreley_api.common.urls import check_url

# ASCII 以外のホストは、ブラウザが Punycode で送るので受けない(`xn--…` で書く)。
_HOST_NAME = re.compile(r"[a-z0-9._-]+")
_IPV6_ADDRESS = re.compile(r"[0-9a-f:.]+")
_DEFAULT_HTTPS_PORT = 443


def normalize_public_origin(value: str) -> str:
    """`https://ホスト[:ポート]` に正規化する。受けられない値は `ValueError`(値を含まない)。

    空文字(ローカル構成)は、呼び出し側が先に除く。
    """
    # 小文字化すると ASCII になる文字(ケルビン記号など)があるので、変換の前に確かめる。
    if not value.isascii():
        raise ValueError("public origin must be ASCII")
    parts = check_url(value, allowed_schemes={"https"})
    # `?` だけ(空のクエリ)は `parts.query` が空になるので、元の文字列で調べる。
    if parts.path not in ("", "/") or "?" in value or parts.netloc.endswith(":"):
        raise ValueError("public origin must be https://host[:port]")
    # `check_url` が、ホストがあることを確かめている。
    host = (parts.hostname or "").lower()
    is_ipv6 = parts.netloc.startswith("[")
    if (_IPV6_ADDRESS if is_ipv6 else _HOST_NAME).fullmatch(host) is None:
        raise ValueError("public origin has an unsupported host")
    if parts.port == 0:
        raise ValueError("public origin has an invalid port")
    # `[::1]x` のような余りは `hostname`・`port` に現れないので、組み立て直した形と比べる。
    bracketed_host = f"[{host}]" if is_ipv6 else host
    written_netloc = urlsplit(value).netloc.lower()
    written_port = written_netloc.removeprefix(bracketed_host)
    if not written_netloc.startswith(bracketed_host) or not re.fullmatch(r"(:\d+)?", written_port):
        raise ValueError("public origin has an unsupported host")
    if parts.port is None or parts.port == _DEFAULT_HTTPS_PORT:
        return f"https://{bracketed_host}"
    return f"https://{bracketed_host}:{parts.port}"
