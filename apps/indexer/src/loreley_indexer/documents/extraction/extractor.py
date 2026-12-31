"""形式別の本文抽出と、正規化・切り詰め・`text_hash` の計算(module 4.3)。

OpenSearch に依存しない純粋な処理。原本サイズ(`max_raw_bytes`)の超過判定は登録側が行う。
"""

import logging
import traceback
from dataclasses import dataclass

from loreley_indexer.documents.extraction.decoding import decode_text
from loreley_indexer.documents.extraction.delimited import delimited_to_text
from loreley_indexer.documents.extraction.html import UnparsableHtmlError, html_to_text
from loreley_indexer.documents.extraction.normalization import (
    hash_text,
    normalize_text,
    truncate_to_utf8_bytes,
)
from loreley_indexer.documents.extraction.office import (
    CorruptPackageError,
    EncryptedPackageError,
    ExpandedSizeExceededError,
    excel_to_text,
    powerpoint_to_text,
    word_to_text,
)
from loreley_indexer.documents.extraction.pdf import (
    EncryptedPdfError,
    UnreadablePdfError,
    pdf_to_text,
)
from loreley_indexer.documents.extraction.results import (
    ExtractedText,
    ExtractionFailed,
    ExtractionFailureReason,
    ExtractionResult,
    RawText,
)

logger = logging.getLogger(__name__)

# Markdown は記法を解釈せず、原文のまま本文にする(検索で記法の文字列も当たりうる)。
# 受け付ける MIME の一覧の正本は arch 4.5.1。別名は Connector がこの値にそろえて送る。
_HTML_MIME_TYPE = "text/html"
_PDF_MIME_TYPE = "application/pdf"
_PLAIN_TEXT_MIME_TYPES = frozenset({"text/plain", "text/markdown", "text/x-markdown"})
_DELIMITERS = {"text/csv": ",", "text/tab-separated-values": "\t"}
_DECODABLE_TEXT_MIME_TYPES = _PLAIN_TEXT_MIME_TYPES | _DELIMITERS.keys() | {_HTML_MIME_TYPE}
_OOXML_PREFIX = "application/vnd.openxmlformats-officedocument."
_OFFICE_EXTRACTORS = {
    f"{_OOXML_PREFIX}wordprocessingml.document": word_to_text,
    f"{_OOXML_PREFIX}spreadsheetml.sheet": excel_to_text,
    f"{_OOXML_PREFIX}presentationml.presentation": powerpoint_to_text,
}


@dataclass(frozen=True)
class ExtractionConfig:
    max_content_bytes: int  # 抽出・正規化後の本文の上限(UTF-8 のバイト数)。arch 15.2

    def __post_init__(self) -> None:
        if self.max_content_bytes < 1:
            raise ValueError("max_content_bytes must be at least 1")


class TextExtractor:
    def __init__(self, config: ExtractionConfig) -> None:
        self._max_content_bytes = config.max_content_bytes

    def extract(self, raw_content: bytes, mime_type: str) -> ExtractionResult:
        """原本から本文を取り出し、正規化して上限で切り詰める。失敗は例外でなく結果で返す。"""
        raw = self._extract_raw_text(raw_content, _base_mime_type(mime_type))
        if isinstance(raw, ExtractionFailed):
            return raw
        text, was_cut = truncate_to_utf8_bytes(normalize_text(raw.text), self._max_content_bytes)
        truncated = was_cut or raw.stopped_early
        return ExtractedText(text=text, truncated=truncated, text_hash=hash_text(text))

    def _extract_raw_text(
        self, raw_content: bytes, base_mime_type: str
    ) -> RawText | ExtractionFailed:
        if base_mime_type == _PDF_MIME_TYPE:
            return self._extract_pdf(raw_content)
        if base_mime_type in _OFFICE_EXTRACTORS:
            return self._extract_office(raw_content, base_mime_type)
        if base_mime_type not in _DECODABLE_TEXT_MIME_TYPES:
            return ExtractionFailed(ExtractionFailureReason.UNSUPPORTED_MIME_TYPE)
        decoded = decode_text(raw_content)
        if decoded is None:
            return ExtractionFailed(ExtractionFailureReason.UNDECODABLE_TEXT)
        if base_mime_type == _HTML_MIME_TYPE:
            return _extract_html(decoded)
        if base_mime_type in _DELIMITERS:
            delimiter = _DELIMITERS[base_mime_type]
            return delimited_to_text(decoded, delimiter, self._max_content_bytes)
        return RawText(decoded)

    def _extract_pdf(self, raw_content: bytes) -> RawText | ExtractionFailed:
        try:
            return RawText(pdf_to_text(raw_content, self._max_content_bytes))
        except EncryptedPdfError:
            return ExtractionFailed(ExtractionFailureReason.ENCRYPTED_DOCUMENT)
        except UnreadablePdfError:
            return ExtractionFailed(ExtractionFailureReason.CORRUPT_DOCUMENT)

    def _extract_office(
        self, raw_content: bytes, base_mime_type: str
    ) -> RawText | ExtractionFailed:
        try:
            return _OFFICE_EXTRACTORS[base_mime_type](raw_content, self._max_content_bytes)
        except EncryptedPackageError:
            return ExtractionFailed(ExtractionFailureReason.ENCRYPTED_DOCUMENT)
        except ExpandedSizeExceededError:
            return ExtractionFailed(ExtractionFailureReason.EXPANDED_SIZE_EXCEEDED)
        except CorruptPackageError:
            return ExtractionFailed(ExtractionFailureReason.CORRUPT_DOCUMENT)
        except Exception as error:
            # 想定できる破損は `CorruptPackageError` に変換している。残りも、登録の処理は抽出の
            # 例外を捕まえないので、漏らすとバッチ全体が失敗する。不具合を追えるようにログに残す。
            # トレースバックは、秘密値のマスキングが効くメッセージに含める。
            # 文書の ID はここでは分からないので、直後の登録側のログと突き合わせる手がかりを出す。
            logger.warning(
                "unexpected error while extracting an office document:"
                " mime_type=%s num_bytes=%d\n%s",
                base_mime_type,
                len(raw_content),
                "".join(traceback.format_exception(error)),
            )
            return ExtractionFailed(ExtractionFailureReason.CORRUPT_DOCUMENT)


def _base_mime_type(mime_type: str) -> str:
    """`text/html; charset=utf-8` のパラメータを除き、小文字にする。"""
    return mime_type.split(";", 1)[0].strip().lower()


def _extract_html(html: str) -> RawText | ExtractionFailed:
    try:
        return RawText(html_to_text(html))
    except UnparsableHtmlError:
        return ExtractionFailed(ExtractionFailureReason.CORRUPT_DOCUMENT)
