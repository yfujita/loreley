"""ログ出力の初期設定(MA 7.1)。`main.py` が起動時に 1 回呼ぶ。

例外のメッセージとトレースバックは加工せずに出す。ここで行うのは、正常系で URL や本文を
出すロガーの水準の固定だけである。
"""

import logging
from typing import TextIO

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"

# `LOG_LEVEL` によらず ERROR 以上にする。
# httpx2・httpcore2: 要求の URL や接続先を出す。uvicorn.access: 生のパスを出す。
# mcp: 要求の中身や Host・Origin の値を出す。sse_starlette: SSE の中身(応答の本文)を出す。
RESTRICTED_LOGGER_NAMES = ("httpx2", "httpcore2", "uvicorn.access", "mcp", "sse_starlette")
RESTRICTED_LOG_LEVEL = logging.ERROR


def configure_logging(*, level: int | str, stream: TextIO | None = None) -> None:
    """ログの出力先(`stream`。省略時は stderr)と水準を設定する。"""
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))

    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in RESTRICTED_LOGGER_NAMES:
        logging.getLogger(name).setLevel(RESTRICTED_LOG_LEVEL)
