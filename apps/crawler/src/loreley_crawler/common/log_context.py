"""ログの行に付ける識別子の文脈(`job_id` など)と、それを先頭に付けるロガー(module 4.11)。

呼び出しの引数を増やさず、Connector にジョブや段階を知らせないまま、どのジョブの行かを分かるように
する。`contextvars` の値はスレッドごとに独立なので、別のスレッドのログには付かない。
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

# (項目名, 値) を設定した順に持つ。書き換えず、毎回新しい値を設定する。
_fields: ContextVar[tuple[tuple[str, str], ...]] = ContextVar("log_context_fields", default=())


@contextmanager
def log_context(**fields: str) -> Iterator[None]:
    """ブロックの間、いまの項目に `fields` を重ねる。値の整形(切り詰めなど)は呼び出し側が行う。"""
    merged = dict(_fields.get()) | fields
    token = _fields.set(tuple(merged.items()))
    try:
        yield
    finally:
        _fields.reset(token)


class ContextLogger(logging.LoggerAdapter):
    """項目があるときに、メッセージの先頭へ `[名前=値 …] ` を付ける。

    メッセージは `%` 書式と位置引数の組で渡すこと(辞書の引数と、書式でない `%` は使わない)。
    """

    def __init__(self, logger: logging.Logger) -> None:
        super().__init__(logger, extra=None)

    # `process` は位置引数を足せないので、`log` を上書きする(`info` などはここを通る)。
    def log(self, level: int, msg: object, *args: object, **kwargs: object) -> None:
        if not self.isEnabledFor(level):
            return
        fields = _fields.get()
        if fields:
            prefix = " ".join(f"{name}={value}" for name, value in fields)
            # 値の中の `%` を書式として解釈させないように、引数で渡す。
            msg = f"[%s] {msg}"
            args = (prefix, *args)
        # このメソッドの分を飛ばし、記録の呼び出し元を、ログを出した側にする。
        kwargs["stacklevel"] = kwargs.get("stacklevel", 1) + 1
        self.logger.log(level, msg, *args, **kwargs)
