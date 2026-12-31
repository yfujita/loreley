"""Excel のセルの値を文字列にする純粋な関数(arch 4.5.5)。"""

import math
import re
from datetime import date, timedelta
from enum import Enum

_BUILTIN_DATE_FORMAT_IDS = frozenset((*range(14, 23), *range(27, 37), 45, 47, *range(50, 59)))
_BUILTIN_DURATION_FORMAT_ID = 46
# これを超える書式は判定しない。仕様上の書式は 255 文字までで、長い入力の解析を避ける。
MAX_FORMAT_CODE_CHARS = 255

# 引用符の中、`\` `_` `*` の次の 1 文字、`[…]`。どれも日付の文字として数えない。
# `[` を含まない中身に限り、閉じない `[` が並んでも後戻りが増えないようにする。
_LITERAL_OR_BRACKET = re.compile(r'"[^"]*"|\\.|[_*].|\[(?P<bracket>[^\[\]]*)\]')
_ELAPSED_TIME = re.compile(r"h+|m+|s+", re.IGNORECASE)
_DATE_LETTERS = re.compile(r"[ymdhs]", re.IGNORECASE)

_SECONDS_PER_DAY = 86400
_MAX_SERIAL = 2_958_466  # 9999-12-31 の翌日
_WINDOWS_EPOCH = date(1899, 12, 30)
# Excel は 1900 年をうるう年とするので、60 未満は起点が 1 日ずれる。
_WINDOWS_EPOCH_BEFORE_MARCH_1900 = date(1899, 12, 31)
_MAC_EPOCH = date(1904, 1, 1)

_STRING_ESCAPE = re.compile(r"_x([0-9A-Fa-f]{4})_")


class NumberKind(Enum):
    DATE = "date"
    DURATION = "duration"
    OTHER = "other"


def number_format_kind(num_format_id: int, format_code: str | None) -> NumberKind:
    """`format_code` はブックが定義した書式(なければ None で、組み込みの番号で決める)。"""
    if format_code is None:
        if num_format_id in _BUILTIN_DATE_FORMAT_IDS:
            return NumberKind.DATE
        if num_format_id == _BUILTIN_DURATION_FORMAT_ID:
            return NumberKind.DURATION
        return NumberKind.OTHER
    if len(format_code) > MAX_FORMAT_CODE_CHARS:
        return NumberKind.OTHER
    first_section = format_code.split(";", 1)[0]
    has_elapsed_time = any(
        _ELAPSED_TIME.fullmatch(match["bracket"] or "")
        for match in _LITERAL_OR_BRACKET.finditer(first_section)
    )
    if has_elapsed_time:
        return NumberKind.DURATION
    if _DATE_LETTERS.search(_LITERAL_OR_BRACKET.sub("", first_section)):
        return NumberKind.DATE
    return NumberKind.OTHER


def format_number(value: str, kind: NumberKind, *, is_date1904: bool) -> str:
    """数値のセルの `v` を文字列にする。数値として読めない・有限でないものは、そのまま返す。"""
    try:
        number = float(value)
    except ValueError:
        return value
    if not math.isfinite(number):
        return value
    if kind is NumberKind.DATE:
        formatted = _format_date(number, is_date1904=is_date1904)
    elif kind is NumberKind.DURATION:
        formatted = _format_duration(number)
    else:
        formatted = None
    if formatted is not None:
        return formatted
    if _is_integer_notation(value):
        return value
    return format(number, ".15g")


def unescape_string(text: str) -> str:
    """OOXML の `_xHHHH_` のうち、制御文字は空白に、`_x005F_` は `_` に戻す(左から 1 回だけ)。"""
    return _STRING_ESCAPE.sub(_unescaped, text)


def _unescaped(match: re.Match[str]) -> str:
    code_point = int(match[1], 16)
    if code_point < 0x20:
        return " "
    if code_point == ord("_"):
        return "_"
    return match[0]


def _is_integer_notation(value: str) -> bool:
    digits = value.removeprefix("-")
    return digits.isascii() and digits.isdigit()


def _rounded_seconds(number: float) -> int | None:
    seconds = number * _SECONDS_PER_DAY
    return round(seconds) if math.isfinite(seconds) else None


def _format_date(serial: float, *, is_date1904: bool) -> str | None:
    """日付・時刻にできない値は None。"""
    total_seconds = _rounded_seconds(serial)
    if total_seconds is None or not 0 <= total_seconds < _MAX_SERIAL * _SECONDS_PER_DAY:
        return None
    if serial < 1:
        return _format_clock(min(total_seconds, _SECONDS_PER_DAY - 1))
    num_days, seconds_of_day = divmod(total_seconds, _SECONDS_PER_DAY)
    if is_date1904:
        epoch = _MAC_EPOCH
    elif num_days < 60:
        epoch = _WINDOWS_EPOCH_BEFORE_MARCH_1900
    else:
        epoch = _WINDOWS_EPOCH
    # 1904 年起点では、範囲内の値でも 9999 年を超えうる。
    if num_days > (date.max - epoch).days:
        return None
    day = (epoch + timedelta(days=num_days)).isoformat()
    return f"{day} {_format_clock(seconds_of_day)}" if seconds_of_day else day


def _format_clock(total_seconds: int) -> str:
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _format_duration(serial: float) -> str | None:
    """負の値は None。24 時間を超えても時を繰り上げない。"""
    total_seconds = _rounded_seconds(serial)
    if serial < 0 or total_seconds is None:
        return None
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}"
