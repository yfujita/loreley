"""抽出テストの共通の呼び出し。"""

from loreley_indexer.documents.extraction import (
    ExtractedText,
    ExtractionConfig,
    ExtractionFailed,
    ExtractionFailureReason,
    TextExtractor,
)

DEFAULT_MAX_CONTENT_BYTES = 64 * 1024


def extract(
    raw: bytes, mime_type: str, max_content_bytes: int = DEFAULT_MAX_CONTENT_BYTES
) -> ExtractedText:
    result = TextExtractor(ExtractionConfig(max_content_bytes)).extract(raw, mime_type)
    assert isinstance(result, ExtractedText), result
    return result


def failure_reason(
    raw: bytes, mime_type: str, max_content_bytes: int = DEFAULT_MAX_CONTENT_BYTES
) -> ExtractionFailureReason:
    result = TextExtractor(ExtractionConfig(max_content_bytes)).extract(raw, mime_type)
    assert isinstance(result, ExtractionFailed), result
    return result.reason
