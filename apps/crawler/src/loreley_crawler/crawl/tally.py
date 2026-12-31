"""登録結果の集計(architecture 7.5・7.7。CA-P-31)。

`registration`(ジョブ記録)の項目の元になる。永続のスキップ記録・原本サイズ超過記録からは作らず、
このジョブが数えた件数から作る(7.5)。件数だけを持ち、文書の ID は持たない(終了通知の ID 一覧は、
保存した文書の状態から作る)。状態ストアの件数と突き合わせて、記録の欠落を見つける
(crawl-state の 6.4)。

- **再送の結果**: 同じ文書の結果は、呼び出し側が 1 回だけ渡す(登録の再送は、失敗した文書だけを
  1 バッチの中で行う)。
- **`partial`**: 集計の途中は True。すべての応答を確認し終えたら `finalize` で False にする。
  False にした後は戻さない(確定前に失敗・取り消しで終わったジョブは True のまま保持する)。
"""

from typing import Any

from loreley_crawler.crawl_state import RunTotals
from loreley_crawler.infrastructure.indexer_client import Change, DocumentRegistered


class RegistrationTally:
    def __init__(self) -> None:
        self._created_count = 0
        self._updated_count = 0
        self._unchanged_count = 0
        self._error_count = 0
        self._skipped_count = 0
        self._oversize_count = 0
        self._invalid_id_count = 0
        self._partial = True

    @property
    def partial(self) -> bool:
        return self._partial

    @property
    def invalid_id_count(self) -> int:
        return self._invalid_id_count

    @property
    def skipped_count(self) -> int:
        return self._skipped_count

    @property
    def oversize_count(self) -> int:
        return self._oversize_count

    @property
    def registered_count(self) -> int:
        """Indexer が `status: ok` を返した文書の数。"""
        return self._created_count + self._updated_count + self._unchanged_count

    def carry_over(self, totals: RunTotals) -> None:
        """保存した状態が持つ件数(再開の前のジョブが確定した分)を引き継ぐ。"""
        self._created_count += totals.created
        self._updated_count += totals.updated
        self._unchanged_count += totals.unchanged
        self._error_count += totals.extract_failed
        self._skipped_count += totals.skipped
        self._oversize_count += totals.oversize
        self._invalid_id_count += totals.invalid

    def record_registered(self, result: DocumentRegistered) -> None:
        if result.change is Change.CREATED:
            self._created_count += 1
        elif result.change is Change.UPDATED:
            self._updated_count += 1
        else:
            self._unchanged_count += 1
        if result.extract_failed:
            self._error_count += 1

    def record_skipped(self) -> None:
        self._skipped_count += 1

    def record_oversize(self) -> None:
        self._oversize_count += 1

    def record_invalid_id(self) -> None:
        self._invalid_id_count += 1

    def finalize(self) -> None:
        self._partial = False

    def to_record(self, *, enumerated_count: int) -> dict[str, Any]:
        """ジョブ記録の `registration`(JSON の型)。`enumerated_count` は探索が数えた値。"""
        return {
            "enumerated_count": enumerated_count,
            "created_count": self._created_count,
            "updated_count": self._updated_count,
            "unchanged_count": self._unchanged_count,
            "skipped_count": self._skipped_count,
            "oversize_count": self._oversize_count,
            "error_count": self._error_count,
            "invalid_id_count": self._invalid_id_count,
            "partial": self._partial,
        }
