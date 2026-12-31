"""連続スキップの計数(architecture 6.3。CA-P-20)。

取得段階と登録段階を別々に数える。取得段階は取得の成功、登録段階は Indexer が `status: ok` を
返したことでリセットする。`oversize` と識別子エラーは、ここを呼ばない(計数もリセットもしない)。

再開で処理し直す、前にスキップした文書・対象(再試行)の失敗は、連続に数えない(増やしも 0 に
戻しもしない。成功した分は再開で処理しないので、失敗だけが続くため)。その代わり、成功を挟まず
`limit` 件続くたびに、呼び出し側がデータソースに届くことを確かめる(crawl-state の 5.6)。
"""

from loreley_crawler.jobs import SkipStage


class ConsecutiveSkipCounter:
    def __init__(self, limit: int) -> None:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        self._limit = limit
        self._consecutive_skips = {stage: 0 for stage in SkipStage}
        self._num_unchecked_retry_skips = 0

    @property
    def limit(self) -> int:
        return self._limit

    def record_skip(self, stage: SkipStage) -> bool:
        """`stage` のスキップを数え、連続が規定の件数に達したら True を返す。"""
        self._consecutive_skips[stage] += 1
        return self._consecutive_skips[stage] >= self._limit

    def record_success(self, stage: SkipStage) -> None:
        self._consecutive_skips[stage] = 0
        self._num_unchecked_retry_skips = 0

    def record_retry_skip(self) -> None:
        """再試行の失敗(列挙・取得・登録のどれでも)。"""
        self._num_unchecked_retry_skips += 1

    @property
    def is_source_check_due(self) -> bool:
        return self._num_unchecked_retry_skips >= self._limit

    def record_source_available(self) -> None:
        self._num_unchecked_retry_skips = 0
