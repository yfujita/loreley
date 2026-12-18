"""列挙で読んだ内容を、取得まで保持する(Web 設計書 6.6)。"""

from loreley_crawler.connectors.interface import FetchedDocument


class ContentCache:
    """URL → 取得の結果。大きさは `content` のバイト数で数える。

    入る余地があるときだけ入れ、古いものを追い出さない。Crawler は列挙の順に取得するので、
    先に列挙したものを残すほうが当たる。
    """

    def __init__(self, *, max_bytes: int, max_document_bytes: int) -> None:
        """`max_bytes` は合計の上限(0 は保持しない)。

        `max_document_bytes` を超える原本は、取得で `oversize` になるので保持しない。
        """
        self._max_bytes = max_bytes
        self._max_document_bytes = max_document_bytes
        self._documents: dict[str, FetchedDocument] = {}
        self._num_bytes = 0

    def put(self, url: str, document: FetchedDocument) -> bool:
        """保持できたら True。"""
        self.take(url)  # 同じ URL の入れ直しで、大きさを二重に数えない
        num_bytes = len(document.content)
        has_room = (
            self._max_bytes > 0
            and num_bytes <= self._max_document_bytes
            and self._num_bytes + num_bytes <= self._max_bytes
        )
        if not has_room:
            return False
        self._documents[url] = document
        self._num_bytes += num_bytes
        return True

    def take(self, url: str) -> FetchedDocument | None:
        """取り出して消す。なければ None。"""
        document = self._documents.pop(url, None)
        if document is not None:
            self._num_bytes -= len(document.content)
        return document

    def clear(self) -> None:
        self._documents.clear()
        self._num_bytes = 0
