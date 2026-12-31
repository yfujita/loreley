"""`crawl` が理由コードを決めて、ジョブを `failed` にすべきと判断した失敗。"""

from loreley_crawler.common.errors import CrawlerError
from loreley_crawler.jobs import FailureReason


class CrawlFailure(CrawlerError):
    """ジョブを `failed`(`reason`)にすべき失敗(architecture 4.8)。

    `detail` は `failure_detail` に書く説明(保存の前に `JobContext.finish` が表示用に整形する)。
    本文・認証情報は含めない。例外のメッセージには理由コードだけを入れ、`detail`(外部由来の
    文字列を含みうる)はログに出さない。

    `unresumable_reason` は、再開しても同じ失敗になる(か、状態が信用できない)ときに、実行の記録に
    残す理由(crawl-state の 2.2.1)。
    """

    def __init__(
        self,
        reason: FailureReason,
        detail: str | None = None,
        *,
        unresumable_reason: str | None = None,
    ) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.detail = detail
        self.unresumable_reason = unresumable_reason
