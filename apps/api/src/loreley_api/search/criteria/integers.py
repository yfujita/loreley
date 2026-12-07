"""整数のパラメータの表記と範囲(S 2.4)。"""

import re
from dataclasses import dataclass

from loreley_api.search.base.violations import FieldViolation, Reason

# 半角の 10 進数字だけ。符号は `-` だけ。先頭の `0` は許す。`+1`・空白・`1_0`・`1.0`・`1e3`・
# 全角数字・空文字・末尾の改行は整数ではない(全体一致)。
_INTEGER_NOTATION = re.compile(r"-?[0-9]+")
_INT64_MAX_DIGITS = 19
# どのパラメータの範囲(int64 まで)も超える大きさ。桁数が多い入力を、文字列から変換せずに
# 「範囲外の整数」にする(`int()` は桁数の多い文字列で `ValueError` になるため)。
_OUT_OF_RANGE_MAGNITUDE = 2**64


@dataclass(frozen=True)
class NotAnInteger:
    """整数の表記ではない入力(`reason=type` の違反になる)。"""


NOT_AN_INTEGER = NotAnInteger()

# 整数のパラメータの入力。`None` は未指定(既定を使う)。
type IntegerInput = int | NotAnInteger | None


def parse_integer_notation(text: str) -> int | NotAnInteger:
    """HTTP のクエリ文字列を整数にする。桁数が多くても整数として読む(範囲は呼び出し側が判定)。"""
    if _INTEGER_NOTATION.fullmatch(text) is None:
        return NOT_AN_INTEGER
    is_negative = text.startswith("-")
    significant_digits = text.removeprefix("-").lstrip("0")
    if len(significant_digits) > _INT64_MAX_DIGITS:
        return -_OUT_OF_RANGE_MAGNITUDE if is_negative else _OUT_OF_RANGE_MAGNITUDE
    magnitude = int(significant_digits or "0")
    return -magnitude if is_negative else magnitude


@dataclass(frozen=True)
class IntegerReading:
    # 違反があるときは既定値(使われない)。
    value: int
    violation: FieldViolation | None


def read_bounded_integer(
    field: str, raw: IntegerInput, *, default: int, minimum: int, maximum: int
) -> IntegerReading:
    """表記の違反(`type`)と範囲の違反(`range`)は、同じパラメータで両方は出ない。"""
    if raw is None:
        return IntegerReading(default, None)
    # `bool` は `int` の子だが、真偽値であって整数ではない。
    if isinstance(raw, NotAnInteger | bool):
        return IntegerReading(default, FieldViolation(field, Reason.TYPE))
    if not minimum <= raw <= maximum:
        return IntegerReading(default, FieldViolation(field, Reason.RANGE))
    return IntegerReading(raw, None)
