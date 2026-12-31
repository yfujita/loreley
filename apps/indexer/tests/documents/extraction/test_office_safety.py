"""Office 文書の失敗の分類と、攻撃的な入力への対処(arch 4.5.7・4.5.8、16.2 S-7g・S-7h)。"""

import datetime
import io
import logging
import re
import socket
import struct
import zipfile
import zlib
from collections.abc import Callable

import pytest
from docx import Document
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE

from loreley_indexer.documents.extraction import (
    ExtractionConfig,
    ExtractionFailed,
    ExtractionFailureReason,
    TextExtractor,
)
from loreley_indexer.documents.extraction.office import package as limits
from tests.documents.extraction.office_helpers import extract, failure_reason
from tests.documents.extraction.office_samples import (
    DOCX_MIME,
    PPTX_MIME,
    TRANSITIONAL,
    XLSX_MIME,
    document_xml,
    docx,
    docx_parts,
    inline_cell,
    p_shape,
    pptx_parts,
    relationships,
    shared_strings_xml,
    sheet_xml,
    styles_xml,
    w_paragraph,
    x_cell,
    x_row,
    xlsx_parts,
    zip_bytes,
)

CORRUPT = ExtractionFailureReason.CORRUPT_DOCUMENT
ENCRYPTED = ExtractionFailureReason.ENCRYPTED_DOCUMENT
EXCEEDED = ExtractionFailureReason.EXPANDED_SIZE_EXCEEDED

OFFICE_MIMES = [DOCX_MIME, XLSX_MIME, PPTX_MIME]
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 504


def simple_parts(mime_type: str) -> dict[str, str | bytes]:
    """本文が `ok` を含む、正常な最小の文書。"""
    if mime_type == DOCX_MIME:
        return docx_parts(w_paragraph("ok"))
    if mime_type == PPTX_MIME:
        return pptx_parts([p_shape("ok")])
    return xlsx_parts([("S", x_row(inline_cell("ok")))])


# 本文を持つ部品(形式ごと)。
CONTENT_PARTS = [
    (DOCX_MIME, "word/document.xml"),
    (PPTX_MIME, "ppt/slides/slide1.xml"),
    (XLSX_MIME, "xl/worksheets/sheet1.xml"),
]


def xlsx_with_all_parts() -> dict[str, str | bytes]:
    return xlsx_parts(
        [("S", x_row(x_cell("0", cell_type="s", style=0)))],
        shared_strings=["ok"],
        styles=styles_xml([0]),
    )


# --- コンテナ(S-7g) ---


@pytest.mark.parametrize("mime_type", OFFICE_MIMES)
def test_minimal_documents_are_read(mime_type: str) -> None:
    assert "ok" in extract(zip_bytes(simple_parts(mime_type)), mime_type).text


@pytest.mark.parametrize("mime_type", OFFICE_MIMES)
@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"not a zip file",
        b"PK\x03\x04" + b"\x00" * 40,
        zip_bytes(docx_parts(w_paragraph("x")))[:-30],
        zip_bytes(docx_parts(w_paragraph("x")))[:100],
        zip_bytes({"readme.txt": "no relationships"}),
        _OLE + b"Workbook",
    ],
    ids=["empty", "text", "zip-header", "cut-end", "cut-start", "other-zip", "ole-legacy"],
)
def test_broken_containers_are_corrupt(mime_type: str, raw: bytes) -> None:
    assert failure_reason(raw, mime_type) is CORRUPT


@pytest.mark.parametrize("mime_type", OFFICE_MIMES)
def test_password_protected_office_file_is_encrypted(mime_type: str) -> None:
    raw = _OLE + "EncryptedPackage".encode("utf-16-le")

    assert failure_reason(raw, mime_type) is ENCRYPTED


def patch_entry_headers(raw: bytes, *, offset_local: int, offset_central: int, value: bytes):
    """全項目のローカルヘッダーと中央ディレクトリの同じ欄を書き換える。"""
    data = bytearray(raw)
    for signature, offset in ((b"PK\x03\x04", offset_local), (b"PK\x01\x02", offset_central)):
        position = data.find(signature)
        while position >= 0:
            data[position + offset : position + offset + len(value)] = value
            position = data.find(signature, position + 4)
    return bytes(data)


def test_zip_encryption_flag_is_reported_as_encrypted() -> None:
    raw = patch_entry_headers(
        docx(w_paragraph("x")), offset_local=6, offset_central=8, value=b"\x01\x00"
    )

    assert failure_reason(raw, DOCX_MIME) is ENCRYPTED


@pytest.mark.parametrize("compression", [zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
def test_unsupported_compression_is_corrupt(compression: int) -> None:
    raw = zip_bytes(docx_parts(w_paragraph("x")), compression)

    assert failure_reason(raw, DOCX_MIME) is CORRUPT


def test_stored_entries_are_accepted() -> None:
    raw = zip_bytes(docx_parts(w_paragraph("ok")), zipfile.ZIP_STORED)

    assert extract(raw, DOCX_MIME).text == "ok"


def test_duplicate_entry_names_are_corrupt() -> None:
    output = io.BytesIO(docx(w_paragraph("x")))
    with pytest.warns(UserWarning), zipfile.ZipFile(output, "a") as archive:
        archive.writestr("word/document.xml", document_xml(w_paragraph("y")))

    assert failure_reason(output.getvalue(), DOCX_MIME) is CORRUPT


def test_wrong_content_for_the_mime_type_is_corrupt() -> None:
    for actual in OFFICE_MIMES:
        for declared in OFFICE_MIMES:
            if actual != declared:
                raw = zip_bytes(simple_parts(actual))
                assert failure_reason(raw, declared) is CORRUPT, (actual, declared)


@pytest.mark.parametrize(
    ("mime_type", "part"),
    [
        (DOCX_MIME, "word/document.xml"),
        (PPTX_MIME, "ppt/slides/slide1.xml"),
        (PPTX_MIME, "ppt/_rels/presentation.xml.rels"),
        (XLSX_MIME, "xl/worksheets/sheet1.xml"),
        (XLSX_MIME, "xl/_rels/workbook.xml.rels"),
        (XLSX_MIME, "xl/workbook.xml"),
    ],
)
def test_missing_required_part_is_corrupt(mime_type: str, part: str) -> None:
    parts = simple_parts(mime_type)
    del parts[part]

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


@pytest.mark.parametrize(
    "broken", ["<a><b></a>", "", "plain text", "<?xml version='1.0'?>", "<r>&undefined;</r>"]
)
@pytest.mark.parametrize(
    ("mime_type", "part"),
    [
        (DOCX_MIME, "word/document.xml"),
        (PPTX_MIME, "ppt/slides/slide1.xml"),
        (XLSX_MIME, "xl/worksheets/sheet1.xml"),
        (XLSX_MIME, "xl/sharedStrings.xml"),
        (XLSX_MIME, "xl/styles.xml"),
    ],
)
def test_broken_xml_is_corrupt(mime_type: str, part: str, broken: str) -> None:
    parts = xlsx_with_all_parts() if mime_type == XLSX_MIME else simple_parts(mime_type)
    parts[part] = broken

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


@pytest.mark.parametrize("mime_type, part", CONTENT_PARTS)
def test_truncated_xml_is_corrupt_instead_of_losing_text(mime_type: str, part: str) -> None:
    parts = simple_parts(mime_type)
    content = str(parts[part])
    parts[part] = content[: content.index("ok") + 2]

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


def shared_string_cell(index: str) -> bytes:
    cell = x_row(f"<c t='s'><v>{index}</v></c>")
    return zip_bytes(xlsx_parts([("S", cell)], shared_strings=["only"]))


@pytest.mark.parametrize("index", ["1", "-1", "a", "99999999999999999999", "1.5"])
def test_shared_string_index_out_of_range_or_invalid(index: str) -> None:
    assert failure_reason(shared_string_cell(index), XLSX_MIME) is CORRUPT


@pytest.mark.parametrize("index", ["", " \n "], ids=["empty", "blank"])
def test_shared_string_cell_without_an_index_is_an_empty_cell(index: str) -> None:
    assert extract(shared_string_cell(index), XLSX_MIME).text == ""


@pytest.mark.parametrize("reference", ["XFE1", "ZZZ1", "AAAA1", "A" * 10_000])
def test_column_beyond_xfd_is_corrupt(reference: str) -> None:
    parts = xlsx_parts([("S", x_row(x_cell("1", reference)))])

    assert failure_reason(zip_bytes(parts), XLSX_MIME) is CORRUPT


def test_workbook_without_sheets_is_corrupt() -> None:
    assert failure_reason(zip_bytes(xlsx_parts([])), XLSX_MIME) is CORRUPT


def test_sheet_with_an_unknown_relationship_id_is_corrupt() -> None:
    parts = xlsx_parts([("S", "")])
    parts["xl/_rels/workbook.xml.rels"] = relationships([])

    assert failure_reason(zip_bytes(parts), XLSX_MIME) is CORRUPT


@pytest.mark.parametrize(
    "error", [KeyError("k"), ValueError("v"), RecursionError(), zlib.error(), MemoryError()]
)
def test_unexpected_exceptions_become_corrupt_document(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def raise_error(*_args: object, **_kwargs: object) -> None:
        raise error

    monkeypatch.setattr(limits.OfficePackage, "read_part", raise_error)

    for mime_type in OFFICE_MIMES:
        assert failure_reason(zip_bytes(simple_parts(mime_type)), mime_type) is CORRUPT


def test_crc_mismatch_is_corrupt() -> None:
    raw = zip_bytes(docx_parts(w_paragraph("abcdef")), zipfile.ZIP_STORED)

    assert failure_reason(raw.replace(b"abcdef", b"abcdeX"), DOCX_MIME) is CORRUPT


# --- 展開の上限(S-7h(1)) ---


def test_limits_are_the_values_of_the_design() -> None:
    """arch 4.5.7 の上限の表。値を変えるときは、設計書と実測も見直す。"""
    mib = 1024 * 1024
    expected = {
        "MAX_ENTRIES": 10_000,
        "MAX_TREE_PART_BYTES": 32 * mib,
        "MAX_TREE_PART_MARKUP": 4_000_000,
        "MAX_STREAMED_PART_BYTES": 128 * mib,
        "MAX_SHARED_STRINGS_BYTES": 64 * mib,
        "MAX_DOCUMENT_TOTAL_BYTES": 64 * mib,
        "MAX_SPREADSHEET_TOTAL_BYTES": 128 * mib,
        "MAX_SCANNED_ELEMENTS": 5_000_000,
        "MAX_MARKUP_SEGMENT_BYTES": 1 * mib,
        "MAX_NAMESPACE_URI_BYTES": 128,
        "MAX_PART_NAME_CHARS": 256,
    }

    assert {name: getattr(limits, name) for name in expected} == expected


def assert_limit_boundary(
    monkeypatch: pytest.MonkeyPatch, name: str, value: int, raw: bytes, mime_type: str
) -> None:
    """上限ちょうどは成功し、1 小さい上限では超過になる。`value` は実際の量。"""
    monkeypatch.setattr(limits, name, value)
    assert "ok" in extract(raw, mime_type).text
    monkeypatch.setattr(limits, name, value - 1)
    assert failure_reason(raw, mime_type) is EXCEEDED


@pytest.mark.parametrize("mime_type", OFFICE_MIMES)
def test_entry_count_limit(monkeypatch: pytest.MonkeyPatch, mime_type: str) -> None:
    parts = simple_parts(mime_type)

    assert_limit_boundary(monkeypatch, "MAX_ENTRIES", len(parts), zip_bytes(parts), mime_type)


def part_bytes(parts: dict[str, str | bytes], name: str) -> bytes:
    content = parts[name]
    return content if isinstance(content, bytes) else content.encode()


@pytest.mark.parametrize("mime_type", [DOCX_MIME, PPTX_MIME])
def test_tree_part_size_and_total_limits(monkeypatch: pytest.MonkeyPatch, mime_type: str) -> None:
    parts = simple_parts(mime_type)
    raw = zip_bytes(parts)
    # 形式の違う部品を足しても、読まなければ数えない。
    largest = max(len(part_bytes(parts, name)) for name in parts)
    total = sum(len(part_bytes(parts, name)) for name in parts)

    assert_limit_boundary(monkeypatch, "MAX_TREE_PART_BYTES", largest, raw, mime_type)
    monkeypatch.undo()
    assert_limit_boundary(monkeypatch, "MAX_DOCUMENT_TOTAL_BYTES", total, raw, mime_type)


def test_spreadsheet_part_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    parts = xlsx_with_all_parts()
    parts["xl/sharedStrings.xml"] = shared_strings_xml(["ok", "x" * 2000])
    parts["xl/worksheets/sheet1.xml"] = sheet_xml(
        x_row(x_cell("0", cell_type="s")) + "<row/>" * 500
    )
    raw = zip_bytes(parts)
    sizes = {name: len(part_bytes(parts, name)) for name in parts}

    for name, part in [
        ("MAX_SPREADSHEET_TOTAL_BYTES", sum(sizes.values())),
        ("MAX_STREAMED_PART_BYTES", sizes["xl/worksheets/sheet1.xml"]),
        ("MAX_SHARED_STRINGS_BYTES", sizes["xl/sharedStrings.xml"]),
    ]:
        assert_limit_boundary(monkeypatch, name, part, raw, XLSX_MIME)
        monkeypatch.undo()


@pytest.mark.parametrize("mime_type, part", CONTENT_PARTS[:2])
def test_markup_count_limit_of_tree_parts(
    monkeypatch: pytest.MonkeyPatch, mime_type: str, part: str
) -> None:
    parts = simple_parts(mime_type)
    most = max(num_markup_items(part_bytes(parts, name)) for name in parts)

    assert_limit_boundary(monkeypatch, "MAX_TREE_PART_MARKUP", most, zip_bytes(parts), mime_type)


def num_markup_items(content: bytes) -> int:
    """テストの部品の `<` と属性の数(部品の属性は `="` か `='` の形だけ)。"""
    return content.count(b"<") + content.count(b'="') + content.count(b"='")


@pytest.mark.parametrize("eq", ["=", " = ", "\n=\r\n\t"], ids=["plain", "spaces", "newlines"])
@pytest.mark.parametrize("quote", ['"', "'"], ids=["double-quote", "single-quote"])
def test_attributes_of_tree_parts_count_toward_the_markup_limit(
    monkeypatch: pytest.MonkeyPatch, eq: str, quote: str
) -> None:
    """属性は `<` を増やさないので、数えないと、要素の少ない部品で木が大きくなる。"""
    num_tags, num_attributes = 100, 50
    attributes = " ".join(f"a{index}{eq}{quote}{quote}" for index in range(num_attributes))
    parts = docx_parts(w_paragraph("ok"))
    plain = num_markup_items(part_bytes(parts, "word/document.xml"))
    original = str(parts["word/document.xml"])
    parts["word/document.xml"] = original.replace(
        "<w:p>", f"<x {attributes}/>" * num_tags + "<w:p>"
    )
    total = plain + num_tags * (num_attributes + 1)

    assert_limit_boundary(monkeypatch, "MAX_TREE_PART_MARKUP", total, zip_bytes(parts), DOCX_MIME)


def test_equal_signs_in_the_text_are_not_counted_as_attributes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parts = docx_parts(w_paragraph("=" * 1000 + " a = b ok"))
    markup_items = num_markup_items(part_bytes(parts, "word/document.xml"))
    assert markup_items < 100
    monkeypatch.setattr(limits, "MAX_TREE_PART_MARKUP", markup_items)

    assert "ok" in extract(zip_bytes(parts), DOCX_MIME).text


@pytest.mark.parametrize(
    ("mime_type", "part"),
    [
        (DOCX_MIME, "word/document.xml"),
        (DOCX_MIME, "_rels/.rels"),
        (PPTX_MIME, "ppt/slides/slide1.xml"),
        (PPTX_MIME, "ppt/presentation.xml"),
        (XLSX_MIME, "xl/workbook.xml"),
    ],
    ids=["document", "relationships", "slide", "presentation", "workbook"],
)
def test_huge_start_tag_of_a_tree_part_is_rejected(mime_type: str, part: str) -> None:
    parts = simple_parts(mime_type)
    attributes = " ".join(f'a{index}=""' for index in range(200_000))
    parts[part] = with_root_attribute(str(parts[part]), attributes)

    assert failure_reason(zip_bytes(parts), mime_type) is EXCEEDED


@pytest.mark.parametrize(
    ("options", "num_elements"),
    [
        # styleSheet、numFmts、cellStyleXfs、xf、cellXfs、xf x 2
        ({"styles": styles_xml([0, 14])}, 7),
        # sst、(si、t)x 2
        ({"shared_strings": ["a", "b"]}, 5),
    ],
    ids=["styles", "shared-strings"],
)
def test_scan_limit_in_styles_or_shared_strings_fails(
    monkeypatch: pytest.MonkeyPatch, options: dict[str, object], num_elements: int
) -> None:
    raw = zip_bytes(xlsx_parts([("S", "")], **options))

    # ちょうどなら読み切る(シートは走査量が残らないので、打ち切りになる)。
    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", num_elements)
    assert extract(raw, XLSX_MIME).truncated is True
    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", num_elements - 1)
    assert failure_reason(raw, XLSX_MIME) is EXCEEDED


def test_part_over_the_real_size_limit_is_rejected_without_expanding_it_all() -> None:
    raw = docx(w_paragraph("x") + " " * limits.MAX_TREE_PART_BYTES)

    assert len(raw) < 100_000
    assert failure_reason(raw, DOCX_MIME) is EXCEEDED


def test_too_many_entries_are_rejected_before_opening_the_zip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_to_open(*_args: object) -> None:
        raise AssertionError("must not open the archive")

    raw = zip_bytes({f"f{number}": "" for number in range(limits.MAX_ENTRIES + 1)})
    monkeypatch.setattr(zipfile, "ZipFile", fail_to_open)

    assert failure_reason(raw, DOCX_MIME) is EXCEEDED


@pytest.mark.parametrize(
    "part", ["xl/worksheets/sheet1.xml", "xl/sharedStrings.xml", "xl/styles.xml"]
)
def test_huge_start_tag_of_a_streamed_part_is_rejected(part: str) -> None:
    """パーサーは読めるが、属性の数だけメモリを使う大きさのタグ。"""
    parts = xlsx_with_all_parts()
    attributes = " ".join(f'a{index}=""' for index in range(200_000))
    assert limits.MAX_MARKUP_SEGMENT_BYTES < len(attributes) < 5_000_000
    parts[part] = with_root_attribute(str(parts[part]), attributes)

    assert failure_reason(zip_bytes(parts), XLSX_MIME) is EXCEEDED


@pytest.mark.parametrize("excess, is_accepted", [(0, True), (1, False)])
@pytest.mark.parametrize("mime_type", [DOCX_MIME, XLSX_MIME], ids=["tree", "streamed"])
def test_markup_segment_length_boundary(mime_type: str, excess: int, is_accepted: bool) -> None:
    """`<` の後ろ(次の `<` の手前まで)の長さが、上限ちょうどと 1 バイト超。"""
    filler = "a" * (limits.MAX_MARKUP_SEGMENT_BYTES - len("x>") + excess)
    element = f"<x>{filler}</x>"
    if mime_type == DOCX_MIME:
        raw = docx(element + w_paragraph("ok"))
    else:
        raw = zip_bytes(xlsx_parts([("S", element + x_row(inline_cell("ok")))]))

    if is_accepted:
        assert "ok" in extract(raw, mime_type).text
    else:
        assert failure_reason(raw, mime_type) is EXCEEDED


@pytest.mark.parametrize("character", ["\U0001f600", "&"], ids=["emoji", "escaped"])
def test_the_longest_cell_text_of_excel_is_within_the_markup_limit(character: str) -> None:
    raw = zip_bytes(xlsx_parts([("S", x_row(inline_cell(character * 32_767)))]))

    result = extract(raw, XLSX_MIME, 1024 * 1024)

    assert not result.truncated
    assert result.text.count(character) == 32_767


# --- 宣言した大きさの偽装(S-7h(2)) ---


def declare_size(raw: bytes, part: str, content: bytes, declared_size: int) -> bytes:
    """`part` の宣言する大きさを `declared_size` に、CRC を先頭のその長さの分にする。"""
    actual = struct.pack("<I", zlib.crc32(content))
    fake = struct.pack("<I", zlib.crc32(content[:declared_size]))
    name = part.encode()
    data = bytearray(raw)
    for signature, crc_at, size_at, name_at in (
        (b"PK\x03\x04", 14, 22, 30),
        (b"PK\x01\x02", 16, 24, 46),
    ):
        position = data.find(signature)
        while position >= 0:
            if data[position + name_at : position + name_at + len(name)] == name:
                assert data[position + crc_at : position + crc_at + 4] == actual
                data[position + crc_at : position + crc_at + 4] = fake
                data[position + size_at : position + size_at + 4] = struct.pack("<I", declared_size)
            position = data.find(signature, position + 4)
    return bytes(data)


@pytest.mark.parametrize("compression", [zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED])
def test_declared_size_smaller_than_the_real_one_does_not_lose_text_silently(
    compression: int,
) -> None:
    content = document_xml(w_paragraph("見える部分") + w_paragraph("隠れる部分")).encode()
    # 1 つ目の段落だけで XML として閉じるようにはできないので、末尾の空白を切る形にする。
    padded = content + b" " * 4096
    parts = docx_parts("")
    parts["word/document.xml"] = padded
    raw = zip_bytes(parts, compression)

    forged = declare_size(raw, "word/document.xml", padded, len(content))

    assert failure_reason(forged, DOCX_MIME) is CORRUPT


@pytest.mark.parametrize("compression", [zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED])
def test_declared_size_larger_than_the_real_one_is_corrupt(compression: int) -> None:
    content = document_xml(w_paragraph("x")).encode()
    parts = docx_parts("")
    parts["word/document.xml"] = content
    raw = zip_bytes(parts, compression)
    name = b"word/document.xml"
    data = bytearray(raw)
    for signature, size_at, name_at in ((b"PK\x03\x04", 22, 30), (b"PK\x01\x02", 24, 46)):
        position = data.find(signature)
        while position >= 0:
            if data[position + name_at : position + name_at + len(name)] == name:
                data[position + size_at : position + size_at + 4] = struct.pack(
                    "<I", len(content) + 100
                )
            position = data.find(signature, position + 4)

    assert failure_reason(bytes(data), DOCX_MIME) is CORRUPT


# --- DTD・文字コード(S-7h(3)) ---

_BOMB_DTD = (
    '<!DOCTYPE r [<!ENTITY a "aaaaaaaaaa">'
    '<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">'
    '<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]>'
)
_EXTERNAL_DTD = '<!DOCTYPE r [<!ENTITY c SYSTEM "file:///etc/passwd">]>'


def with_dtd(content: str, dtd: str) -> str:
    declaration_end = content.index("?>") + 2 if content.startswith("<?xml") else 0
    body = content[declaration_end:].replace(">ok<", ">&c;<", 1)
    return content[:declaration_end] + dtd + body


@pytest.mark.parametrize("dtd", [_BOMB_DTD, _EXTERNAL_DTD], ids=["expansion", "external"])
@pytest.mark.parametrize(
    ("mime_type", "part"),
    [
        *CONTENT_PARTS,
        (XLSX_MIME, "xl/sharedStrings.xml"),
        (XLSX_MIME, "xl/styles.xml"),
        (XLSX_MIME, "_rels/.rels"),
    ],
)
def test_dtd_is_rejected_and_entities_are_not_expanded(mime_type: str, part: str, dtd: str) -> None:
    parts = xlsx_with_all_parts() if mime_type == XLSX_MIME else simple_parts(mime_type)
    parts[part] = with_dtd(str(parts[part]), dtd)

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


def test_the_word_doctype_in_the_text_is_not_rejected() -> None:
    assert extract(docx(w_paragraph("<!DOCTYPE html>")), DOCX_MIME).text == "<!DOCTYPE html>"


@pytest.mark.parametrize("mime_type, part", CONTENT_PARTS)
@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "utf-32"])
def test_utf16_and_utf32_parts_are_corrupt(mime_type: str, part: str, encoding: str) -> None:
    parts = simple_parts(mime_type)
    parts[part] = str(parts[part]).replace('encoding="UTF-8"', "").encode(encoding)

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


@pytest.mark.parametrize("mime_type, part", CONTENT_PARTS)
@pytest.mark.parametrize("prefix", [b"", b"\xef\xbb\xbf"], ids=["no-bom", "bom"])
@pytest.mark.parametrize(
    "declaration",
    [
        '<?xml version="1.0" encoding="UTF-7"?>',
        "<?xml version='1.0' encoding='Shift_JIS'?>",
        '<?xml version="1.0"\nencoding\n=\n"ISO-8859-1" ?>',
        '<?xml version="1.0"' + " " * 2000 + 'encoding="UTF-7"?>',
    ],
    ids=["utf-7", "shift_jis", "newlines", "very-long"],
)
def test_non_utf8_encoding_declaration_is_corrupt(
    mime_type: str, part: str, declaration: str, prefix: bytes
) -> None:
    parts = simple_parts(mime_type)
    content = str(parts[part])
    body = content[content.index("?>") + 2 :] if content.startswith("<?xml") else content
    parts[part] = prefix + (declaration + body).encode()

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


@pytest.mark.parametrize("mime_type, part", CONTENT_PARTS)
@pytest.mark.parametrize(
    "declaration",
    ["", '<?xml version="1.0"?>', "<?xml version='1.0' encoding='utf-8'?>"],
)
def test_utf8_with_a_bom_or_without_a_declaration_is_read(
    mime_type: str, part: str, declaration: str
) -> None:
    parts = simple_parts(mime_type)
    content = str(parts[part])
    body = content[content.index("?>") + 2 :] if content.startswith("<?xml") else content
    parts[part] = b"\xef\xbb\xbf" + (declaration + body).encode()

    assert "ok" in extract(zip_bytes(parts), mime_type).text


@pytest.mark.parametrize("mime_type, part", CONTENT_PARTS)
def test_bytes_that_are_not_utf8_are_corrupt(mime_type: str, part: str) -> None:
    parts = simple_parts(mime_type)
    parts[part] = str(parts[part]).replace("ok", "\x00").encode().replace(b"\x00", b"\x82\xa0")

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


def test_nesting_deeper_than_the_parser_allows_is_corrupt_for_tree_parts() -> None:
    body = "<w:sdt>" * 300 + w_paragraph("x") + "</w:sdt>" * 300

    assert failure_reason(docx(body), DOCX_MIME) is CORRUPT


def test_deeply_nested_streamed_part_is_bounded_by_the_scan_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """逐次の読み方には深さの制限がないので、入れ子の要素も走査量に数えて抑える。"""
    nested = "<x>" * 100_000 + "</x>" * 100_000
    rows = x_row(inline_cell("before")) + nested + x_row(inline_cell("after"))
    raw = zip_bytes(xlsx_parts([("S", rows)]))

    whole = extract(raw, XLSX_MIME)
    assert (whole.text, whole.truncated) == ("S\nbefore\nafter", False)

    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", 1000)

    bounded = extract(raw, XLSX_MIME)
    assert (bounded.text, bounded.truncated) == ("S\nbefore", True)


# --- 同じ部品の重複参照と、2 つの役割(S-7h(4)) ---


def test_many_sheets_pointing_to_the_same_part_are_corrupt() -> None:
    sheets = [(f"S{number}", x_row(inline_cell("ok"))) for number in range(200)]
    parts = xlsx_parts(sheets)
    parts["xl/_rels/workbook.xml.rels"] = relationships(
        [(f"rId{number}", "worksheet", "worksheets/sheet1.xml") for number in range(1, 201)]
    )

    assert failure_reason(zip_bytes(parts), XLSX_MIME) is CORRUPT


def test_slide_referenced_twice_is_corrupt() -> None:
    parts = pptx_parts([p_shape("ok")], slide_order=[1, 1])

    assert failure_reason(zip_bytes(parts), PPTX_MIME) is CORRUPT


@pytest.mark.parametrize("role", ["styles", "sharedStrings"])
def test_one_part_with_two_roles_is_corrupt(role: str) -> None:
    parts = xlsx_parts([("S", x_row(inline_cell("ok")))])
    parts["xl/_rels/workbook.xml.rels"] = relationships(
        [("rId1", "worksheet", "worksheets/sheet1.xml"), ("rId2", role, "worksheets/sheet1.xml")]
    )

    assert failure_reason(zip_bytes(parts), XLSX_MIME) is CORRUPT


# --- 参照先(S-7h(5)) ---


def test_external_relationships_are_never_followed(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_connection(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("must not connect")

    monkeypatch.setattr(socket.socket, "connect", refuse_connection)
    monkeypatch.setattr(socket, "getaddrinfo", refuse_connection)
    parts = xlsx_parts([("S", x_row(inline_cell("ok")))])
    parts["xl/_rels/workbook.xml.rels"] = relationships(
        [
            ("rId1", "worksheet", "worksheets/sheet1.xml"),
            ("rId2", "external:sharedStrings", "http://192.0.2.1/strings.xml"),
            ("rId3", "external:externalLink", "file:///etc/passwd"),
        ]
    )

    assert extract(zip_bytes(parts), XLSX_MIME).text == "S\nok"


@pytest.mark.parametrize(
    ("mime_type", "rels", "role", "external_target"),
    [
        (DOCX_MIME, "_rels/.rels", "external:officeDocument", "http://192.0.2.1/a.xml"),
        (PPTX_MIME, "ppt/_rels/presentation.xml.rels", "external:slide", "http://192.0.2.1/s"),
        (XLSX_MIME, "xl/_rels/workbook.xml.rels", "external:worksheet", "http://192.0.2.1/s"),
    ],
)
def test_external_required_part_is_corrupt(
    mime_type: str, rels: str, role: str, external_target: str
) -> None:
    parts = simple_parts(mime_type)
    parts[rels] = relationships([("rId1", role, external_target)])

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


@pytest.mark.parametrize("target", ["../../etc/passwd", "/../word/document.xml", ".."])
def test_target_outside_the_package_root_is_corrupt(target: str) -> None:
    parts = docx_parts(w_paragraph("ok"))
    parts["_rels/.rels"] = relationships([("rId1", "officeDocument", target)])

    assert failure_reason(zip_bytes(parts), DOCX_MIME) is CORRUPT


@pytest.mark.parametrize(
    "target", ["/word/document.xml", "./word/document.xml", "word/x/../document.xml"]
)
def test_absolute_and_dotted_targets_are_resolved(target: str) -> None:
    parts = docx_parts(w_paragraph("ok"))
    parts["_rels/.rels"] = relationships([("rId1", "officeDocument", target)], TRANSITIONAL["r"])

    assert extract(zip_bytes(parts), DOCX_MIME).text == "ok"


def renamed_root(content: str | bytes, root: str) -> str:
    """整形式のまま、ルート要素の名前だけを `other` にする。"""
    return str(content).replace(f"<{root}", "<other").replace(f"</{root}>", "</other>")


# --- External の参照は、実在する部品名でも読まない ---


def external_relationship(role: str, target: str) -> str:
    return relationships([("rId1", f"external:{role}", target)])


@pytest.mark.parametrize(
    ("mime_type", "rels", "role", "target"),
    [
        (DOCX_MIME, "_rels/.rels", "officeDocument", "word/document.xml"),
        (XLSX_MIME, "_rels/.rels", "officeDocument", "xl/workbook.xml"),
        (PPTX_MIME, "_rels/.rels", "officeDocument", "ppt/presentation.xml"),
        (XLSX_MIME, "xl/_rels/workbook.xml.rels", "worksheet", "worksheets/sheet1.xml"),
        (PPTX_MIME, "ppt/_rels/presentation.xml.rels", "slide", "slides/slide1.xml"),
    ],
    ids=["word", "workbook", "presentation", "worksheet", "slide"],
)
def test_external_target_that_names_an_existing_part_is_not_read(
    mime_type: str, rels: str, role: str, target: str
) -> None:
    parts = simple_parts(mime_type)
    parts[rels] = external_relationship(role, target)

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


def dated_cell_parts(shared_strings: list[str] | None = None) -> dict[str, str | bytes]:
    cell = x_cell("45000", style=0) if shared_strings is None else x_cell("0", cell_type="s")
    return xlsx_parts([("S", x_row(cell))], shared_strings=shared_strings, styles=styles_xml([14]))


def workbook_relationships(role: str, target: str) -> str:
    return relationships([("rId1", "worksheet", "worksheets/sheet1.xml"), ("rId2", role, target)])


def test_external_styles_are_not_read() -> None:
    parts = dated_cell_parts()
    parts["xl/_rels/workbook.xml.rels"] = workbook_relationships("external:styles", "styles.xml")

    assert extract(zip_bytes(parts), XLSX_MIME).text == "S\n45000"


def test_external_shared_strings_are_not_read() -> None:
    parts = dated_cell_parts(shared_strings=["only"])
    parts["xl/_rels/workbook.xml.rels"] = workbook_relationships(
        "external:sharedStrings", "sharedStrings.xml"
    )

    assert failure_reason(zip_bytes(parts), XLSX_MIME) is CORRUPT


# --- ルート要素と必須の要素 ---


@pytest.mark.parametrize(
    ("mime_type", "part", "root"),
    [
        (DOCX_MIME, "word/document.xml", "w:document"),
        (PPTX_MIME, "ppt/presentation.xml", "p:presentation"),
        (PPTX_MIME, "ppt/slides/slide1.xml", "p:sld"),
        (XLSX_MIME, "xl/workbook.xml", "workbook"),
        (XLSX_MIME, "xl/worksheets/sheet1.xml", "worksheet"),
        (XLSX_MIME, "xl/styles.xml", "styleSheet"),
        (XLSX_MIME, "xl/sharedStrings.xml", "sst"),
    ],
    ids=["document", "presentation", "slide", "workbook", "sheet", "styles", "shared-strings"],
)
def test_part_with_another_root_element_is_corrupt(
    mime_type: str, part: str, root: str, caplog: pytest.LogCaptureFixture
) -> None:
    parts = xlsx_with_all_parts() if mime_type == XLSX_MIME else simple_parts(mime_type)
    renamed = renamed_root(parts[part], root)
    assert renamed != parts[part]
    parts[part] = renamed

    assert_corrupt_without_a_log(zip_bytes(parts), mime_type, caplog)


def test_document_without_a_body_is_corrupt(caplog: pytest.LogCaptureFixture) -> None:
    """必須の要素の欠落を、空の本文として成功にしない。"""
    parts = docx_parts(w_paragraph("ok"))
    parts["word/document.xml"] = str(parts["word/document.xml"]).replace("w:body", "w:other")

    assert_corrupt_without_a_log(zip_bytes(parts), DOCX_MIME, caplog)


def test_document_with_an_empty_body_has_an_empty_text() -> None:
    assert extract(docx(""), DOCX_MIME).text == ""


@pytest.mark.parametrize("num_sheets", [1, 2], ids=["only-sheet", "second-sheet"])
def test_sheet_without_sheet_data_is_corrupt(
    num_sheets: int, caplog: pytest.LogCaptureFixture
) -> None:
    parts = xlsx_parts([(f"S{number}", x_row(inline_cell("ok"))) for number in range(num_sheets)])
    last = f"xl/worksheets/sheet{num_sheets}.xml"
    parts[last] = str(parts[last]).replace("sheetData", "other")

    assert_corrupt_without_a_log(zip_bytes(parts), XLSX_MIME, caplog)


def test_sheet_with_empty_sheet_data_has_no_text() -> None:
    sheet = sheet_xml("").replace("<sheetData></sheetData>", "<sheetData/>")

    assert extract(zip_bytes(xlsx_parts([("S", sheet)])), XLSX_MIME).text == ""


@pytest.mark.parametrize("element", ["p:spTree", "p:cSld"])
def test_slide_without_a_shape_tree_is_corrupt(
    element: str, caplog: pytest.LogCaptureFixture
) -> None:
    parts = simple_parts(PPTX_MIME)
    slide = str(parts["ppt/slides/slide1.xml"])
    parts["ppt/slides/slide1.xml"] = slide.replace(element, "p:other")

    assert_corrupt_without_a_log(zip_bytes(parts), PPTX_MIME, caplog)


# --- 読まない部品(S-7h(6)) ---


def test_large_unused_parts_do_not_count(monkeypatch: pytest.MonkeyPatch) -> None:
    parts = xlsx_parts([("S", x_row(inline_cell("ok")))])
    parts["xl/media/image1.png"] = b"\x00" * (8 * 1024 * 1024)
    parts["customXml/item1.xml"] = "<!DOCTYPE x>" + " " * (8 * 1024 * 1024)
    parts["xl/vbaProject.bin"] = b"\xff" * 1024
    monkeypatch.setattr(limits, "MAX_SPREADSHEET_TOTAL_BYTES", 16 * 1024)
    monkeypatch.setattr(limits, "MAX_STREAMED_PART_BYTES", 16 * 1024)

    assert extract(zip_bytes(parts), XLSX_MIME).text == "S\nok"


# --- ログ ---


@pytest.mark.parametrize("mime_type", OFFICE_MIMES)
def test_unexpected_error_is_logged_with_its_type_and_traceback(
    mime_type: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def raise_error(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(limits.OfficePackage, "read_part", raise_error)
    raw = zip_bytes(simple_parts(mime_type))

    result = TextExtractor(ExtractionConfig(1024)).extract(raw, mime_type)

    assert result == ExtractionFailed(CORRUPT)
    [record] = caplog.records
    assert record.levelno == logging.WARNING
    message = record.getMessage()
    assert f"mime_type={mime_type} num_bytes={len(raw)}" in message
    assert "Traceback (most recent call last)" in message
    assert "RuntimeError: boom" in message


def assert_corrupt_without_a_log(
    raw: bytes, mime_type: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert failure_reason(raw, mime_type) is CORRUPT
    assert caplog.records == []


@pytest.mark.parametrize("broken", ["mismatched-tag", "unclosed", "empty"])
@pytest.mark.parametrize(("mime_type", "part"), CONTENT_PARTS)
def test_broken_xml_is_an_expected_failure(
    mime_type: str, part: str, broken: str, caplog: pytest.LogCaptureFixture
) -> None:
    parts = simple_parts(mime_type)
    content = str(parts[part])
    parts[part] = {
        # ルート要素は正しいまま、途中の終了タグを壊す。
        "mismatched-tag": content.replace("</", "</broken", 1),
        "unclosed": content[: content.rindex("</")],
        "empty": "",
    }[broken]

    assert_corrupt_without_a_log(zip_bytes(parts), mime_type, caplog)


def with_broken_deflate_stream(raw: bytes, name: str) -> bytes:
    """`name` の圧縮データの先頭を、存在しないブロック種別にする。"""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        header_offset = archive.getinfo(name).header_offset
    name_length, extra_length = struct.unpack_from("<HH", raw, header_offset + 26)
    data_offset = header_offset + 30 + name_length + extra_length
    return raw[:data_offset] + b"\x07" + raw[data_offset + 1 :]


def with_unsupported_zip_version(raw: bytes) -> bytes:
    """最初の項目の、展開に必要な版を大きくする。"""
    version_offset = raw.index(b"PK\x01\x02") + 6
    return raw[:version_offset] + b"\xff" + raw[version_offset + 1 :]


def with_negative_entry_offsets(raw: bytes) -> bytes:
    """中央ディレクトリの位置を後ろにずらし、各項目の位置を負にする。"""
    field_offset = raw.rindex(b"PK\x05\x06") + 16
    [directory_offset] = struct.unpack_from("<L", raw, field_offset)
    shifted = struct.pack("<L", directory_offset + 65_536)
    return raw[:field_offset] + shifted + raw[field_offset + 4 :]


@pytest.mark.parametrize(
    "broken",
    [
        "not-a-zip",
        "cut-end",
        "local-header",
        "crc",
        "deflate-stream",
        "zip-version",
        "entry-offset",
    ],
)
def test_broken_zip_is_an_expected_failure(broken: str, caplog: pytest.LogCaptureFixture) -> None:
    deflated = zip_bytes(docx_parts(w_paragraph("abcdef")))
    stored = zip_bytes(docx_parts(w_paragraph("abcdef")), zipfile.ZIP_STORED)
    raw = {
        "not-a-zip": b"PK\x03\x04 broken",
        "cut-end": deflated[:-30],
        "local-header": deflated.replace(b"PK\x03\x04", b"PK\x00\x00"),
        "crc": stored.replace(b"abcdef", b"abcdeX"),
        "deflate-stream": with_broken_deflate_stream(deflated, "word/document.xml"),
        "zip-version": with_unsupported_zip_version(deflated),
        "entry-offset": with_negative_entry_offsets(deflated),
    }[broken]

    assert_corrupt_without_a_log(raw, DOCX_MIME, caplog)


@pytest.mark.parametrize(
    "raw",
    [zip_bytes({"a.txt": ""}), _OLE, _OLE + "EncryptedPackage".encode("utf-16-le")],
    ids=["no-document-part", "legacy", "encrypted"],
)
def test_expected_failures_are_not_logged_with_a_traceback(
    raw: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    TextExtractor(ExtractionConfig(1024)).extract(raw, DOCX_MIME)

    assert caplog.records == []


# --- 長い名前による増幅 ---

_LONG_URI = "u:" + "a" * (limits.MAX_NAMESPACE_URI_BYTES - 2)


def with_root_attribute(content: str, attribute: str) -> str:
    """ルート要素の開始タグに `attribute` を足す。"""
    root_start = content.index("<", content.index("?>") + 2 if content.startswith("<?") else 0)
    end_of_name = min(
        position
        for position in (content.find(" ", root_start), content.find(">", root_start))
        if position >= 0
    )
    return f"{content[:end_of_name]} {attribute}{content[end_of_name:]}"


NAMESPACE_CHECKED_PARTS = [
    *CONTENT_PARTS,
    (XLSX_MIME, "xl/sharedStrings.xml"),
    (XLSX_MIME, "xl/styles.xml"),
    (XLSX_MIME, "xl/workbook.xml"),
    (PPTX_MIME, "ppt/presentation.xml"),
    (DOCX_MIME, "_rels/.rels"),
    (PPTX_MIME, "ppt/_rels/presentation.xml.rels"),
    (XLSX_MIME, "xl/_rels/workbook.xml.rels"),
]


@pytest.mark.parametrize(
    "declaration",
    [
        'xmlns:z="{}"',
        "xmlns:z='{}'",
        'xmlns:z\n=\r\n\t"{}"',
    ],
    ids=["double-quote", "single-quote", "spaces"],
)
@pytest.mark.parametrize(("mime_type", "part"), NAMESPACE_CHECKED_PARTS)
def test_namespace_uri_length_limit(mime_type: str, part: str, declaration: str) -> None:
    parts = xlsx_with_all_parts() if mime_type == XLSX_MIME else simple_parts(mime_type)
    original = str(parts[part])

    parts[part] = with_root_attribute(original, declaration.format(_LONG_URI))
    assert "ok" in extract(zip_bytes(parts), mime_type).text

    parts[part] = with_root_attribute(original, declaration.format(_LONG_URI + "a"))
    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


@pytest.mark.parametrize("mime_type, part", CONTENT_PARTS)
@pytest.mark.parametrize(
    "value",
    ["&#97;" * 300, "&amp;" * 300],
    ids=["character-references", "entity-references"],
)
def test_references_in_a_namespace_uri_do_not_hide_its_length(
    mime_type: str, part: str, value: str
) -> None:
    """解決後は短くても、元の表記が長ければ拒否する(元の表記より長くは解決されない)。"""
    parts = simple_parts(mime_type)
    parts[part] = with_root_attribute(str(parts[part]), f'xmlns:z="u:{value}"')

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


@pytest.mark.parametrize(("mime_type", "part"), CONTENT_PARTS)
def test_one_tag_with_many_namespaced_attributes(mime_type: str, part: str) -> None:
    """属性ごとに `{URI}名前` の文字列ができるので、URI の上限が効くことが重要な形。"""
    attributes = " ".join(f'z:a{index}=""' for index in range(1000))
    parts = simple_parts(mime_type)
    original = str(parts[part])

    parts[part] = with_root_attribute(original, f'xmlns:z="{_LONG_URI}" {attributes}')
    assert "ok" in extract(zip_bytes(parts), mime_type).text

    parts[part] = with_root_attribute(original, f'xmlns:z="{_LONG_URI}a" {attributes}')
    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


def openpyxl_file() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["ok", datetime.datetime(2026, 12, 31)])
    sheet["A1"].comment = Comment("note", "author")
    chart = BarChart()
    chart.add_data(Reference(sheet, min_col=2, min_row=1))
    sheet.add_chart(chart, "D1")
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def python_docx_file() -> bytes:
    document = Document()
    document.add_heading("ok", level=1)
    document.add_table(rows=1, cols=1).cell(0, 0).text = "cell"
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def python_pptx_file() -> bytes:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "ok"
    slide.notes_slide.notes_text_frame.text = "note"
    chart_data = CategoryChartData()
    chart_data.categories = ["a"]
    chart_data.add_series("s", [1])
    slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, 0, 0, 100, 100, chart_data)
    output = io.BytesIO()
    presentation.save(output)
    return output.getvalue()


_DECLARED_NAMESPACE = re.compile(rb"""\sxmlns(?::[^\s=]+)?=(["'])(.*?)\1""")


@pytest.mark.parametrize(
    ("mime_type", "create_file"),
    [
        (XLSX_MIME, openpyxl_file),
        (DOCX_MIME, python_docx_file),
        (PPTX_MIME, python_pptx_file),
    ],
    ids=["openpyxl", "python-docx", "python-pptx"],
)
def test_namespaces_written_by_office_libraries_are_within_the_limit(
    mime_type: str, create_file: Callable[[], bytes]
) -> None:
    raw = create_file()

    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        lengths = [
            len(match.group(2))
            for name in archive.namelist()
            if name.endswith((".xml", ".rels"))
            for match in _DECLARED_NAMESPACE.finditer(archive.read(name))
        ]
    assert lengths
    assert max(lengths) <= limits.MAX_NAMESPACE_URI_BYTES
    assert "ok" in extract(raw, mime_type).text


def test_long_default_namespace_is_rejected() -> None:
    parts = simple_parts(DOCX_MIME)
    parts["word/document.xml"] = str(parts["word/document.xml"]).replace(
        "<w:body>", f'<w:body><w:unknown xmlns="{_LONG_URI}a"/>'
    )

    assert failure_reason(zip_bytes(parts), DOCX_MIME) is CORRUPT


@pytest.mark.parametrize("mime_type, part", CONTENT_PARTS)
def test_attribute_without_a_preceding_space_is_rejected_by_the_parser(
    mime_type: str, part: str
) -> None:
    """検査は宣言の前の空白を前提にする。空白のない形は XML として壊れている。"""
    parts = simple_parts(mime_type)
    parts[part] = with_root_attribute(str(parts[part]), f'x="1"xmlns:z="{_LONG_URI}{_LONG_URI}"')

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT


@pytest.mark.parametrize("name_length, is_accepted", [(256, True), (257, False)])
def test_name_length_limit_of_a_part_that_has_relationships(
    name_length: int, is_accepted: bool
) -> None:
    """関係の参照先の解決は、参照元の名前の長さ x 関係の数の時間がかかる。"""
    directory = "d" * (name_length - len("/document.xml"))
    parts = {
        "_rels/.rels": relationships([("rId1", "officeDocument", f"{directory}/document.xml")]),
        f"{directory}/document.xml": xlsx_parts([("S", "")])["xl/workbook.xml"],
        f"{directory}/_rels/document.xml.rels": relationships([("rId1", "worksheet", "sheet.xml")]),
        f"{directory}/sheet.xml": sheet_xml(x_row(inline_cell("ok"))),
    }

    if is_accepted:
        assert extract(zip_bytes(parts), XLSX_MIME).text == "S\nok"
    else:
        assert failure_reason(zip_bytes(parts), XLSX_MIME) is CORRUPT


# --- 使わない関係 ---


@pytest.mark.parametrize(
    ("mime_type", "rels"),
    [
        (DOCX_MIME, "_rels/.rels"),
        (PPTX_MIME, "ppt/_rels/presentation.xml.rels"),
        (XLSX_MIME, "xl/_rels/workbook.xml.rels"),
    ],
)
def test_unused_relationship_outside_the_root_is_ignored(mime_type: str, rels: str) -> None:
    parts = simple_parts(mime_type)
    unused = (
        '<Relationship Id="unused" Type="http://example.invalid/customXml"'
        ' Target="../../customXml/item1.xml"/>'
    )
    parts[rels] = str(parts[rels]).replace("</Relationships>", f"{unused}</Relationships>")

    assert "ok" in extract(zip_bytes(parts), mime_type).text


@pytest.mark.parametrize(
    ("mime_type", "rels", "role"),
    [
        (PPTX_MIME, "ppt/_rels/presentation.xml.rels", "slide"),
        (XLSX_MIME, "xl/_rels/workbook.xml.rels", "worksheet"),
        (XLSX_MIME, "xl/_rels/workbook.xml.rels", "styles"),
        (XLSX_MIME, "xl/_rels/workbook.xml.rels", "sharedStrings"),
    ],
)
def test_used_relationship_outside_the_root_is_corrupt(
    mime_type: str, rels: str, role: str
) -> None:
    parts = simple_parts(mime_type)
    entries = [("rId1", role, "../../outside.xml")]
    if role not in ("slide", "worksheet"):
        entries = [("rId1", "worksheet", "worksheets/sheet1.xml"), ("rId2", role, "../../o.xml")]
    parts[rels] = relationships(entries)

    assert failure_reason(zip_bytes(parts), mime_type) is CORRUPT
