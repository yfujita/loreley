"""Office 文書・CSV の登録、再登録、要約の依頼(arch 4.3、16.2 S-7g、E-44・E-45)。"""

import logging
from dataclasses import replace

import pytest

from loreley_indexer.documents import Change, DocumentRegistered, DocumentRegistrar
from loreley_indexer.documents.extraction import ExtractionConfig, TextExtractor
from loreley_indexer.documents.summarization import SummaryRequestQueue
from tests.documents.extraction.office_samples import (
    DOCX_MIME,
    PPTX_MIME,
    XLSX_MIME,
    docx,
    inline_cell,
    p_shape,
    pptx,
    w_paragraph,
    x_row,
    xlsx,
)
from tests.documents.factories import (
    id_of,
    make_context,
    make_document,
    register_one,
    stored_document,
)
from tests.fakes.in_memory_search_index import InMemorySearchIndex

pytestmark = pytest.mark.usefixtures("running_crawl")

# 登録の fixture の上限(原本 1,024 バイト)に収まる大きさではないので、このモジュールでは広げる。
MAX_RAW_BYTES = 1024 * 1024

FORMATS = [
    ("a.docx", DOCX_MIME, docx(w_paragraph("日本語の本文")), "日本語の本文"),
    ("a.xlsx", XLSX_MIME, xlsx([("表", x_row(inline_cell("日本語の値")))]), "表\n日本語の値"),
    ("a.pptx", PPTX_MIME, pptx([p_shape("日本語のスライド")]), "日本語のスライド"),
    ("a.csv", "text/csv", "品名,数量".encode("cp932"), "品名\t数量"),
    ("a.tsv", "text/tab-separated-values", "品名\t数量".encode(), "品名\t数量"),
]


@pytest.fixture
def office_registrar(make_registrar, registration_config) -> DocumentRegistrar:
    return make_registrar(replace(registration_config, max_raw_bytes=MAX_RAW_BYTES))


@pytest.mark.parametrize(
    ("external_id", "mime_type", "raw", "content"), FORMATS, ids=[item[0] for item in FORMATS]
)
def test_each_format_is_indexed_and_a_summary_is_requested(
    make_registrar,
    registration_config,
    search_index: InMemorySearchIndex,
    summary_requests: SummaryRequestQueue,
    external_id: str,
    mime_type: str,
    raw: bytes,
    content: str,
) -> None:
    registrar = make_registrar(
        replace(registration_config, max_raw_bytes=MAX_RAW_BYTES, summary_enabled=True)
    )
    document = make_document(external_id, mime_type=mime_type, raw_content=raw)

    register_one(registrar, document)

    stored = stored_document(search_index, document)
    assert stored["index_status"] == "indexed"
    assert stored["content"] == content
    assert stored["truncated"] is False
    assert stored["summary_status"] == "pending"
    assert summary_requests.take() == id_of(document)


@pytest.mark.parametrize(
    ("external_id", "mime_type", "raw", "content"), FORMATS, ids=[item[0] for item in FORMATS]
)
def test_document_that_failed_as_unsupported_gets_its_content_on_the_next_crawl(
    office_registrar: DocumentRegistrar,
    search_index: InMemorySearchIndex,
    external_id: str,
    mime_type: str,
    raw: bytes,
    content: str,
) -> None:
    """E-44・E-45: 同じ原本(同じ `content_hash`)でも、正式な MIME で送り直すと更新される。"""
    before = make_document(external_id, mime_type="application/octet-stream", raw_content=raw)
    register_one(office_registrar, before)
    assert stored_document(search_index, before)["index_status"] == "extract_failed"
    after = make_document(external_id, mime_type=mime_type, raw_content=raw)
    assert after.content_hash == before.content_hash

    outcome = register_one(office_registrar, after)

    assert outcome == DocumentRegistered(external_id, id_of(after), Change.UPDATED, False)
    stored = stored_document(search_index, after)
    assert (stored["index_status"], stored["mime_type"]) == ("indexed", mime_type)
    assert stored["content"] == content


def test_broken_documents_do_not_stop_the_rest_of_the_batch(
    office_registrar: DocumentRegistrar, search_index: InMemorySearchIndex
) -> None:
    documents = [
        make_document("first.docx", mime_type=DOCX_MIME, raw_content=FORMATS[0][2]),
        make_document("broken.docx", mime_type=DOCX_MIME, raw_content=b"not a zip"),
        make_document("broken.xlsx", mime_type=XLSX_MIME, raw_content=FORMATS[0][2]),
        make_document("last.pptx", mime_type=PPTX_MIME, raw_content=FORMATS[2][2]),
    ]

    outcomes = office_registrar.register(make_context(), documents)

    assert [outcome.extract_failed for outcome in outcomes] == [False, True, True, False]
    statuses = [stored_document(search_index, document)["index_status"] for document in documents]
    assert statuses == ["indexed", "extract_failed", "extract_failed", "indexed"]


def test_truncated_office_document_is_marked(
    make_registrar, registration_config, search_index: InMemorySearchIndex
) -> None:
    registrar = make_registrar(replace(registration_config, max_raw_bytes=MAX_RAW_BYTES))
    document = make_document(
        "long.docx", mime_type=DOCX_MIME, raw_content=docx(w_paragraph("x" * 1000))
    )

    register_one(registrar, document)

    stored = stored_document(search_index, document)
    max_content_bytes = 100
    assert stored["content"] == "x" * max_content_bytes
    assert stored["truncated"] is True
    assert stored["text_hash"] == (
        TextExtractor(ExtractionConfig(max_content_bytes))
        .extract(document.raw_content, DOCX_MIME)
        .text_hash
    )


def test_extraction_failure_reason_is_logged_with_the_document_id(
    office_registrar: DocumentRegistrar, caplog: pytest.LogCaptureFixture
) -> None:
    document = make_document("broken.docx", mime_type=DOCX_MIME, raw_content=b"not a zip")

    register_one(office_registrar, document)

    messages = [
        record.getMessage() for record in caplog.records if record.levelno == logging.WARNING
    ]
    assert f"extraction failed: document_id={id_of(document)} reason=corrupt_document" in messages
