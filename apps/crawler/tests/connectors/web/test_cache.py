"""内容の保持領域(Web 設計書 6.6・13.1 の `cache`)。"""

from loreley_crawler.connectors.interface import DocumentMetadata, FetchedDocument
from loreley_crawler.connectors.web.cache import ContentCache


def document(num_bytes: int) -> FetchedDocument:
    metadata = DocumentMetadata(title="t", mime_type="text/html", source_updated_at=None)
    return FetchedDocument(b"a" * num_bytes, metadata)


def cache_of(max_bytes: int, *, max_document_bytes: int = 100) -> ContentCache:
    return ContentCache(max_bytes=max_bytes, max_document_bytes=max_document_bytes)


def test_a_stored_document_is_taken_out_only_once() -> None:
    cache = cache_of(10)
    stored = document(10)

    assert cache.put("u", stored)
    assert cache.take("u") is stored
    assert cache.take("u") is None


def test_a_full_cache_refuses_new_documents_and_keeps_the_old_ones() -> None:
    cache = cache_of(10)
    cache.put("first", document(6))

    assert not cache.put("too-big", document(5))
    assert cache.put("fits", document(4))

    assert cache.take("too-big") is None
    assert cache.take("first") is not None
    assert cache.take("fits") is not None


def test_taking_a_document_makes_room() -> None:
    cache = cache_of(10)
    cache.put("first", document(10))
    cache.take("first")

    assert cache.put("second", document(10))


def test_storing_the_same_url_again_does_not_count_twice() -> None:
    cache = cache_of(10)
    cache.put("u", document(6))

    assert cache.put("u", document(7))
    assert cache.put("other", document(3))


def test_a_limit_of_zero_stores_nothing_not_even_empty_content() -> None:
    cache = cache_of(0)

    assert not cache.put("empty", document(0))
    assert cache.take("empty") is None


def test_a_document_over_the_per_document_limit_is_not_stored() -> None:
    cache = cache_of(100, max_document_bytes=10)

    assert cache.put("at-limit", document(10))
    assert not cache.put("over", document(11))


def test_clear_releases_everything() -> None:
    cache = cache_of(10)
    cache.put("u", document(10))

    cache.clear()

    assert cache.take("u") is None
    assert cache.put("v", document(10))
