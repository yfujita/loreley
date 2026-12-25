"""ログ出力の初期設定(CAA 7.3)。`main.py` が起動時に 1 回呼ぶ。

例外のメッセージとトレースバックは加工せずに出す。ただし API キーの文字列だけは、どこに
混ざっても伏せる。
"""

import logging
from typing import TextIO

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
REDACTED = "***"

# `LOG_LEVEL` によらず ERROR 以上にする。
# httpx2・httpcore2: 要求の URL や接続先を出す。uvicorn.access: 生のパスを出す。
# mcp: Tool の引数や結果を出す。
RESTRICTED_LOGGER_NAMES = ("httpx2", "httpcore2", "uvicorn.access", "mcp")
RESTRICTED_LOG_LEVEL = logging.ERROR


class _RedactingFormatter(logging.Formatter):
    def __init__(self, secret: str) -> None:
        super().__init__(LOG_FORMAT)
        self._secret = secret

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        return text.replace(self._secret, REDACTED) if self._secret else text


def configure_logging(*, level: int | str, secret: str = "", stream: TextIO | None = None) -> None:
    """ログの出力先(`stream`。省略時は stderr)と水準、伏せる秘密値を設定する。"""
    handler = logging.StreamHandler(stream)
    handler.setFormatter(_RedactingFormatter(secret))

    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in RESTRICTED_LOGGER_NAMES:
        logging.getLogger(name).setLevel(RESTRICTED_LOG_LEVEL)
