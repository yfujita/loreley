"""出典の番号付け、印の抽出、確定(CAA 3.5)。"""

from typing import Any

from loreley_chat.contract import CITATION_MARKER, Citation


class CitationRegistry:
    """この質問の中で本文を LLM に渡した文書と、その番号。"""

    def __init__(self) -> None:
        self._citations: dict[str, Citation] = {}

    def register(self, document: dict[str, Any]) -> str | None:
        """`get_document` の結果に付ける印。本文がなければ出典にせず、`None`。"""
        if not document.get("content"):
            return None
        document_id = document["document_id"]
        citation = self._citations.get(document_id)
        if citation is None:
            citation = Citation(
                number=len(self._citations) + 1,
                document_id=document_id,
                source_id=document["source_id"],
                title=document["title"],
                url=document["url"],
                path=document["path"],
            )
            self._citations[document_id] = citation
        return f"[出典{citation.number}]"

    def cited_in(self, answer: str) -> list[Citation]:
        """回答が印で参照した出典を、番号の昇順で返す。存在しない番号の印は無視する。"""
        # 桁の多い数字は `int` にできないので、文字列のまま比べる。
        referenced = set(CITATION_MARKER.findall(answer))
        return [c for c in self._citations.values() if str(c.number) in referenced]
