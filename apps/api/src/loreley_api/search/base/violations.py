"""入力の違反と、その並び(S 2.4。A 5.2)。

違反は値を持たない(`field` と `reason` だけ。A 5.2)。`details.errors[]` の並びは応答の契約で、
`order_violations` が決める。
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class Reason(StrEnum):
    """`details.errors[].reason`。Search API が使うのは、この 4 つだけ(S 2.4)。"""

    TYPE = "type"
    FORMAT = "format"
    RANGE = "range"
    UNKNOWN_FIELD = "unknown_field"


@dataclass(frozen=True)
class FieldViolation:
    """入力の違反 1 件。`field` はリクエストの項目名(`source_ids[2]` など)で、値は載せない。"""

    field: str
    reason: Reason


@dataclass(frozen=True)
class ViolationOrder:
    """EP ごとの違反の並びの元。`parameters` は、クエリパラメータの定義順(S 3.1・4.1)。"""

    # パスのパラメータ(`document_id`)。違反の並びの先頭になる。
    path_fields: tuple[str, ...]
    parameters: tuple[str, ...]


# 違反の段階の順(S 2.4)。(1) パス → (2) `unknown_field` → (3) パラメータごと。
# (4) 複数のパラメータにまたがる検査(`offset + limit`)は `field=offset`・`reason=range` で、
# `offset`・`limit` がともに単独で有効なときだけ出る。そのとき `offset` に他の違反はなく、
# `offset` は最後のパラメータなので、(3) の並びのままで (4) が最後になる。
_STAGE_PATH = 0
_STAGE_UNKNOWN_FIELD = 1
_STAGE_PARAMETER = 2

_INDEXED_FIELD = re.compile(r"(?P<name>[A-Za-z_]+)\[(?P<index>[0-9]+)\]")
# 添字のない違反(`source_ids` の件数超過)は、同じパラメータの添字つきの違反の後ろ。
_NO_INDEX = -1


def order_violations(
    violations: Iterable[FieldViolation], order: ViolationOrder
) -> tuple[FieldViolation, ...]:
    """S 2.4 の並びにする。

    同じ段階・同じパラメータの中では、`type`・`format` → `range`、配列は添字の順。`unknown_field`
    は、渡された順(リクエストでの出現順)のまま。
    """
    return tuple(sorted(violations, key=lambda violation: _sort_key(violation, order)))


def _sort_key(violation: FieldViolation, order: ViolationOrder) -> tuple[int, int, int, int]:
    if violation.reason is Reason.UNKNOWN_FIELD:
        return (_STAGE_UNKNOWN_FIELD, 0, 0, 0)
    if violation.field in order.path_fields:
        return (_STAGE_PATH, order.path_fields.index(violation.field), 0, 0)
    name, index = _split_indexed_field(violation.field)
    if name not in order.parameters:
        raise ValueError("violation names a parameter that is not in the order")
    reason_rank = 1 if violation.reason is Reason.RANGE else 0
    return (_STAGE_PARAMETER, order.parameters.index(name), reason_rank, index)


def _split_indexed_field(field: str) -> tuple[str, int]:
    """`source_ids[2]` → (`source_ids`, 2)。添字がなければ (`field`, -1)。"""
    matched = _INDEXED_FIELD.fullmatch(field)
    if matched is None:
        return field, _NO_INDEX
    return matched["name"], int(matched["index"])
