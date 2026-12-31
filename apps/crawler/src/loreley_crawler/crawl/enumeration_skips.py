"""列挙中のスキップの集計と、警告 `enumeration_errors_skipped` の項目(architecture 3.3.1)。

件数はスキップした対象の数で、文書の数ではない。
"""

from collections import Counter
from typing import Any

from loreley_crawler.common.display_text import format_display_text
from loreley_crawler.connectors.interface import EnumerationSkip, EnumerationSkipReason
from loreley_crawler.jobs import FAILURE_DETAIL_MAX_CHARS

# 例だけを保持し、ほかは件数にするので、メモリはスキップの数に比例しない。
EXAMPLE_LIMIT = 20


class EnumerationSkipLog:
    def __init__(self) -> None:
        self._counts_by_reason: Counter[EnumerationSkipReason] = Counter()
        self._examples: list[dict[str, str]] = []

    def record(self, skip: EnumerationSkip) -> None:
        self._counts_by_reason[skip.reason] += 1
        if len(self._examples) >= EXAMPLE_LIMIT:
            return
        # Connector の整形漏れ(孤立サロゲートなど)で、ジョブ記録の保存に失敗しないようにする。
        target = format_display_text(skip.display_name, max_chars=FAILURE_DETAIL_MAX_CHARS)
        self._examples.append({"reason": skip.reason.value, "target": target})

    @property
    def count(self) -> int:
        return self._counts_by_reason.total()

    def to_warning_details(self) -> dict[str, Any] | None:
        """警告の項目(JSON の型)。スキップがなければ None。"""
        if not self._counts_by_reason:
            return None
        return {
            "count": self._counts_by_reason.total(),
            # `most_common` は、件数の多い順で、同数なら先に現れた順。
            "reasons": [
                {"reason": reason.value, "count": count}
                for reason, count in self._counts_by_reason.most_common()
            ],
            "examples": [dict(example) for example in self._examples],
        }
