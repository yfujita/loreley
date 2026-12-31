"""Office 文書(docx・xlsx・pptx)の抽出(arch 4.5、module 4.3.1)。

外へ見せるのは、3 形式の入口の関数 `(raw_content, max_content_bytes) -> RawText` と例外だけ。
原本は信頼できない入力なので、ZIP を開くのは `package.py`、XML のパーサーを作るのは
`xml_parts.py` だけにする。
"""

from loreley_indexer.documents.extraction.office.errors import (
    CorruptPackageError,
    EncryptedPackageError,
    ExpandedSizeExceededError,
    OfficeError,
)
from loreley_indexer.documents.extraction.office.excel import excel_to_text
from loreley_indexer.documents.extraction.office.powerpoint import powerpoint_to_text
from loreley_indexer.documents.extraction.office.word import word_to_text

__all__ = [
    "CorruptPackageError",
    "EncryptedPackageError",
    "ExpandedSizeExceededError",
    "OfficeError",
    "excel_to_text",
    "powerpoint_to_text",
    "word_to_text",
]
