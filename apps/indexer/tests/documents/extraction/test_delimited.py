"""CSV・TSV の抽出(arch 4.5.6、16.2 S-7f)。"""

import csv

import pytest

from loreley_indexer.documents.extraction import ExtractionFailureReason
from tests.documents.extraction.office_helpers import extract, failure_reason

CSV_MIME = "text/csv"
TSV_MIME = "text/tab-separated-values"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp932"])
def test_japanese_csv_in_each_encoding(encoding: str) -> None:
    raw = "品名,数量\r\nりんご,3\r\n".encode(encoding)

    assert extract(raw, CSV_MIME).text == "品名\t数量\nりんご\t3"


def test_tsv_uses_tabs_as_the_delimiter() -> None:
    raw = "名前\t説明\n佐藤\ta,b;c\n".encode()

    assert extract(raw, TSV_MIME).text == "名前\t説明\n佐藤\ta,b;c"


def test_quoted_delimiters_and_newlines_ragged_rows_and_empty_rows() -> None:
    raw = b'a,"b,c","d\r\ne",\n\n,,\n1\n,2,,3,,\n"x""y"'

    assert extract(raw, CSV_MIME).text == 'a\tb,c\td e\n1\n\t2\t\t3\nx"y'


def test_first_row_is_not_special_and_control_characters_become_spaces() -> None:
    raw = b'"a\x0bb\x0cc\td",e\x00f\n'

    assert extract(raw, CSV_MIME).text == "a b c d\tef"


def test_unclosed_quote_over_the_field_limit_keeps_the_decoded_text() -> None:
    body = 'ok,row\n"' + "x,y\n" * (csv.field_size_limit() // 4 + 10)

    result = extract(body.encode(), CSV_MIME, max_content_bytes=1024 * 1024)

    assert result.text == body
    assert result.truncated is False


def test_the_field_size_limit_is_not_changed() -> None:
    limit = csv.field_size_limit()

    extract(b"a,b", CSV_MIME)

    assert csv.field_size_limit() == limit == 131072


@pytest.mark.parametrize("raw", [b"a,b\x81", "a,b".encode("utf-16")])
def test_undecodable_csv(raw: bytes) -> None:
    assert failure_reason(raw, CSV_MIME) is ExtractionFailureReason.UNDECODABLE_TEXT


def test_empty_csv() -> None:
    assert extract(b"", CSV_MIME).text == ""


@pytest.mark.parametrize(
    "mime_type", ["application/csv", "text/comma-separated-values", "text/x-csv"]
)
def test_aliases_are_not_accepted(mime_type: str) -> None:
    assert failure_reason(b"a,b", mime_type) is ExtractionFailureReason.UNSUPPORTED_MIME_TYPE


def test_mime_type_parameters_are_ignored() -> None:
    assert extract(b"a,b", "Text/CSV; charset=utf-8").text == "a\tb"
