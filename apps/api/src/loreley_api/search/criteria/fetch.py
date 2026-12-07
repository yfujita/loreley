"""SEP-02 の取得条件(S 4.1・4.5)。"""

from collections.abc import Sequence

from loreley_api.search.base.constants import (
    DEFAULT_MAX_LENGTH,
    DOCUMENT_ID_PATTERN,
    MAX_MAX_LENGTH,
    MAX_OFFSET,
    MIN_MAX_LENGTH,
    MIN_OFFSET,
)
from loreley_api.search.base.errors import InvalidCriteriaError
from loreley_api.search.base.models import FetchCriteria
from loreley_api.search.base.violations import (
    FieldViolation,
    Reason,
    ViolationOrder,
    order_violations,
)
from loreley_api.search.criteria.integers import IntegerInput, read_bounded_integer

# パスの `document_id` が先頭で、クエリパラメータは定義順(S 4.1・4.5)。
FETCH_VIOLATION_ORDER = ViolationOrder(
    path_fields=("document_id",), parameters=("offset", "max_length")
)


def read_fetch_criteria(
    *,
    document_id: str,
    offset: IntegerInput,
    max_length: IntegerInput,
    unknown_fields: Sequence[str] = (),
) -> FetchCriteria:
    """違反をすべて集めてから、S 2.4 の並びで `InvalidCriteriaError` にする。

    `offset` は本文の長さと比べない(範囲外の `offset` は 200 で、空の `content` になる。S 4.3)。
    """
    violations = [FieldViolation(name, Reason.UNKNOWN_FIELD) for name in unknown_fields]
    if DOCUMENT_ID_PATTERN.fullmatch(document_id) is None:
        violations.append(FieldViolation("document_id", Reason.FORMAT))

    offset_reading = read_bounded_integer(
        "offset", offset, default=MIN_OFFSET, minimum=MIN_OFFSET, maximum=MAX_OFFSET
    )
    max_length_reading = read_bounded_integer(
        "max_length",
        max_length,
        default=DEFAULT_MAX_LENGTH,
        minimum=MIN_MAX_LENGTH,
        maximum=MAX_MAX_LENGTH,
    )
    for reading in (offset_reading, max_length_reading):
        if reading.violation is not None:
            violations.append(reading.violation)

    if violations:
        raise InvalidCriteriaError(order_violations(violations, FETCH_VIOLATION_ORDER))
    return FetchCriteria(
        document_id=document_id, offset=offset_reading.value, max_length=max_length_reading.value
    )
