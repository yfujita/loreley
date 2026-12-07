"""読めない値のある文書の ERROR ログ(SEP-01 の行の除外・SEP-02 の形の異常。S 2.6。SC 11.2)。"""

import logging
from typing import Literal

from loreley_api.search.base.models import UnreadableRecord

logger = logging.getLogger(__name__)


def log_unreadable_document(
    outcome: Literal["excluded", "rejected"], record: UnreadableRecord
) -> None:
    """出すのは、`document_id`(索引の `_id`)・`source_id`(読めたとき)・読めなかった項目名だけ。

    読めなかった値・`q`・本文は出さない(項目名は固定の語で、値を含まない)。
    `outcome` は固定の語(`excluded`・`rejected`)。
    """
    logger.error(
        "search document has unreadable fields: outcome=%s document_id=%s source_id=%s fields=%s",
        outcome,
        record.record_id,
        record.source_id if record.source_id is not None else "-",
        ",".join(record.field_names),
    )
