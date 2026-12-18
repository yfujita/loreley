"""説明文・ログに出す URL の表示形(Web 設計書 8.5・10.2)。"""

import re
from urllib.parse import urlsplit

from loreley_crawler.common.display_text import format_display_text

MAX_DISPLAY_URL_CHARS = 200

_UNDISPLAYABLE_URL = "(表示できない URL)"
_PATH_PARAMETERS = re.compile(r";[^/]*")
_HOST_AND_PORT = re.compile(r"(\[[0-9A-Fa-f:.]*\]|[A-Za-z0-9._-]*)(:[0-9]*)?")


def to_display_url(url: str) -> str:
    """`http`・`https` の URL を `スキーム://ホスト[:ポート]パス[?…]` にする。

    ユーザー情報・クエリの中身・フラグメントは出さない。パスのパラメータも `;…` に伏せる
    (正規化していない URL には、セッション ID や認証値が残っているため)。
    """
    try:
        parts = urlsplit(url)
        # 符号化していない `/`・`?` を含むパスワードは、ホストの側に分かれる。ポートが数字でない
        # ことで見分けて、全体を出さない。
        _ = parts.port
    except ValueError:
        return _UNDISPLAYABLE_URL
    if parts.scheme not in {"http", "https"}:
        return _UNDISPLAYABLE_URL
    host_and_port = parts.netloc.rpartition("@")[2]
    # 正規化していない URL では、`\` や `;` の後のパスやパラメータがホストの側に入る。
    if _HOST_AND_PORT.fullmatch(host_and_port) is None:
        return _UNDISPLAYABLE_URL
    path = _PATH_PARAMETERS.sub(";…", parts.path)
    query_mark = "?…" if parts.query else ""
    return format_display_text(
        f"{parts.scheme}://{host_and_port}{path}{query_mark}", max_chars=MAX_DISPLAY_URL_CHARS
    )
