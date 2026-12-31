"""CSV・TSV の抽出(arch 4.5.6)。復号済みの文字列を受け取る。"""

import csv
import io

from loreley_indexer.documents.extraction.results import RawText
from loreley_indexer.documents.extraction.text_lines import (
    ContentLimitReached,
    LineBuilder,
    cell_text,
)


def delimited_to_text(text: str, delimiter: str, max_content_bytes: int) -> RawText:
    builder = LineBuilder(max_content_bytes)
    try:
        for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter):
            for field in row:
                builder.add_cell(cell_text(field))
            builder.end_row()
    except ContentLimitReached:
        return builder.build(stopped_early=True)
    except csv.Error:
        # 引用符の閉じ忘れなどで、欄が標準の上限を超えた。文字は読めているので、原文を本文にする
        # (上限はプロセス全体の設定なので変えない)。
        return RawText(text)
    return builder.build()
