"""ドメインの例外(HTTP に依存しない。HTTP の応答への写像は `routers` が行う)。

メッセージは固定の英語文で、入力値・ID・例外のメッセージを含めない(A 5.2)。
"""

from collections.abc import Sequence

from loreley_api.search.base.violations import FieldViolation


class InvalidCriteriaError(Exception):
    """入力が値の規則に違反している。違反は、S 2.4 の並びですべて持つ。"""

    def __init__(self, violations: Sequence[FieldViolation]) -> None:
        super().__init__("the request is invalid")
        self.violations = tuple(violations)


class DocumentNotFoundError(Exception):
    """指定した文書がない(存在しない・削除済みを区別しない。S 2.5)。"""

    def __init__(self) -> None:
        super().__init__("the document is not found")


class SearchUnavailableError(Exception):
    """OpenSearch の読み取りの失敗、または応答の形の異常(S 6。常に再試行してよい)。"""

    def __init__(self) -> None:
        super().__init__("the data store is unavailable")
