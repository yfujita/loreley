"""SEP-01 の検索条件(S 3.1・3.6)。"""

from collections.abc import Sequence

from loreley_api.search.base.constants import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    MAX_OFFSET,
    MAX_RESULT_WINDOW,
    MAX_SOURCE_IDS,
    MIN_LIMIT,
    MIN_OFFSET,
    SOURCE_ID_PATTERN,
)
from loreley_api.search.base.errors import InvalidCriteriaError
from loreley_api.search.base.models import SearchCriteria
from loreley_api.search.base.violations import (
    FieldViolation,
    Reason,
    ViolationOrder,
    order_violations,
)
from loreley_api.search.criteria.integers import IntegerInput, read_bounded_integer
from loreley_api.search.criteria.keyword import normalize_keyword

# クエリパラメータの定義順(S 3.1)。違反の並びの元になる。
SEARCH_VIOLATION_ORDER = ViolationOrder(
    path_fields=(), parameters=("q", "source_ids", "limit", "offset")
)


def read_search_criteria(
    *,
    q: str | None,
    source_ids: Sequence[str],
    limit: IntegerInput,
    offset: IntegerInput,
    unknown_fields: Sequence[str] = (),
) -> SearchCriteria:
    """違反をすべて集めてから、S 2.4 の並びで `InvalidCriteriaError` にする。

    `unknown_fields` は、ルーターが見つけた未知のパラメータ名(出現順)。`limit`・`offset` の
    `None` は未指定(既定を使う)。
    """
    violations = [FieldViolation(name, Reason.UNKNOWN_FIELD) for name in unknown_fields]

    keyword = normalize_keyword(q)
    if keyword.too_long:
        violations.append(FieldViolation("q", Reason.RANGE))
    violations += _source_ids_violations(source_ids)

    limit_reading = read_bounded_integer(
        "limit", limit, default=DEFAULT_LIMIT, minimum=MIN_LIMIT, maximum=MAX_LIMIT
    )
    offset_reading = read_bounded_integer(
        "offset", offset, default=MIN_OFFSET, minimum=MIN_OFFSET, maximum=MAX_OFFSET
    )
    for reading in (limit_reading, offset_reading):
        if reading.violation is not None:
            violations.append(reading.violation)

    # `offset + limit` の検査は、ともに単独で有効なときだけ(S 2.4)。違反は `offset` に付ける。
    both_are_valid = limit_reading.violation is None and offset_reading.violation is None
    if both_are_valid and offset_reading.value + limit_reading.value > MAX_RESULT_WINDOW:
        violations.append(FieldViolation("offset", Reason.RANGE))

    if violations:
        raise InvalidCriteriaError(order_violations(violations, SEARCH_VIOLATION_ORDER))
    return SearchCriteria(
        keyword=keyword.text,
        source_ids=tuple(source_ids),
        limit=limit_reading.value,
        offset=offset_reading.value,
    )


def _source_ids_violations(source_ids: Sequence[str]) -> list[FieldViolation]:
    violations = [
        FieldViolation(f"source_ids[{index}]", Reason.FORMAT)
        for index, source_id in enumerate(source_ids)
        if SOURCE_ID_PATTERN.fullmatch(source_id) is None
    ]
    # 件数は、重複を除かずに数える(S 2.4)。
    if len(source_ids) > MAX_SOURCE_IDS:
        violations.append(FieldViolation("source_ids", Reason.RANGE))
    return violations
