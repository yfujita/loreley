"""本文の上限と走査量の上限による打ち切り(arch 4.5.9、16.2 S-7i)。"""

import pytest

from loreley_indexer.documents.extraction import text_lines
from loreley_indexer.documents.extraction.office import package as limits
from tests.documents.extraction.office_helpers import extract
from tests.documents.extraction.office_samples import (
    DOCX_MIME,
    PPTX_MIME,
    XLSX_MIME,
    a_cell,
    a_run,
    docx,
    inline_cell,
    p_shape,
    p_table,
    pptx,
    sheet_xml,
    w_paragraph,
    w_table,
    x_cell,
    x_row,
    xlsx,
    xlsx_parts,
    zip_bytes,
)

LIMIT = 64


def documents_with_text(first: str, second: str) -> dict[str, tuple[bytes, str]]:
    """5 形式それぞれで、本文が `first`・`second` の 2 行になる原本。"""
    return {
        "docx": (docx(w_paragraph(first) + w_paragraph(second)), DOCX_MIME),
        "pptx": (pptx([p_shape(first, second)]), PPTX_MIME),
        # シート名の行が `first`。
        "xlsx": (xlsx([(first, x_row(inline_cell(second)))]), XLSX_MIME),
        "csv": (f"{first}\n{second}\n".encode(), "text/csv"),
        "tsv": (f"{first}\n{second}\n".encode(), "text/tab-separated-values"),
    }


FORMATS = ["docx", "pptx", "xlsx", "csv", "tsv"]


@pytest.mark.parametrize("name", FORMATS)
def test_text_exactly_at_the_limit_is_not_truncated(name: str) -> None:
    raw, mime_type = documents_with_text("a" * 31, "b" * 32)[name]

    result = extract(raw, mime_type, LIMIT)

    assert (result.text, result.truncated) == ("a" * 31 + "\n" + "b" * 32, False)


@pytest.mark.parametrize("name", FORMATS)
def test_text_over_the_limit_is_truncated(name: str) -> None:
    raw, mime_type = documents_with_text("a" * 31, "b" * 33)[name]

    result = extract(raw, mime_type, LIMIT)

    assert (result.text, result.truncated) == ("a" * 31 + "\n" + "b" * 32, True)


@pytest.mark.parametrize("name", FORMATS)
def test_truncation_counts_utf8_bytes(name: str) -> None:
    raw, mime_type = documents_with_text("あ" * 10, "い" * 20)[name]

    result = extract(raw, mime_type, LIMIT)

    assert result.truncated is True
    assert result.text == "あ" * 10 + "\n" + "い" * 11
    assert len(result.text.encode()) <= LIMIT


def test_table_cells_count_their_tabs() -> None:
    rows = [["ab", "cd"]] * 3  # 1 行 5 バイト、3 行と改行で 17 バイト
    for limit, truncated in ((17, False), (16, True)):
        assert extract(docx(w_table(rows)), DOCX_MIME, limit).truncated is truncated
    slide = p_table([a_cell("ab") + a_cell("cd")] * 3)
    for limit, truncated in ((17, False), (16, True)):
        assert extract(pptx([slide]), PPTX_MIME, limit).truncated is truncated


def test_reading_stops_after_the_content_limit_in_every_sheet() -> None:
    """上限を超えた後の行・シートは読まない(後ろの壊れた XML を読まずに成功する)。"""
    broken_tail = x_row(inline_cell("x" * 100)) + " " * 200_000 + "<<<<"
    raw = xlsx([("S", sheet_xml(broken_tail)), ("T", "<<<<")])

    result = extract(raw, XLSX_MIME, LIMIT)

    assert result.truncated is True
    assert result.text == ("S\n" + "x" * 100)[:LIMIT]


# --- 走査量(S-7i(2)) ---

_BROKEN_TAIL = " " * 200_000 + "<<<<"


@pytest.mark.parametrize(
    "rows",
    [
        "<row>" + "<c/>" * 100 + "</row>",
        "<row>" + '<c r="A1"/>' * 100 + "</row>",
        "<row>" + "<unknown/>" * 100 + "</row>",
        "<row/>" * 100,
        "<x>" * 100 + "</x>" * 100,
    ],
    ids=["empty-cells", "duplicate-columns", "unknown-elements", "empty-rows", "nested"],
)
def test_scan_limit_stops_in_the_middle(monkeypatch: pytest.MonkeyPatch, rows: str) -> None:
    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", 50)
    body = x_row(inline_cell("先頭")) + rows + _BROKEN_TAIL
    raw = xlsx([("S", sheet_xml(body))])

    result = extract(raw, XLSX_MIME)

    assert (result.text, result.truncated) == ("S\n先頭", True)


def test_scan_limit_keeps_the_row_being_built(monkeypatch: pytest.MonkeyPatch) -> None:
    # worksheet、sheetData、row、(c、v)x 3 で 9 要素。
    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", 9)
    cells = [x_cell(str(number)) for number in range(1, 6)]

    result = extract(xlsx([("S", x_row(*cells))]), XLSX_MIME)

    assert (result.text, result.truncated) == ("S\n1\t2\t3", True)


def test_scan_limit_boundary_across_sheets(monkeypatch: pytest.MonkeyPatch) -> None:
    raw = xlsx([("A", x_row(x_cell("1"))), ("B", x_row(x_cell("2")))])
    num_elements = 2 * 5  # worksheet、sheetData、row、c、v

    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", num_elements)
    exact = extract(raw, XLSX_MIME)
    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", num_elements - 1)
    over = extract(raw, XLSX_MIME)

    assert (exact.text, exact.truncated) == ("A\n1\n\nB\n2", False)
    assert (over.text, over.truncated) == ("A\n1", True)


def test_styles_and_shared_strings_share_the_scan_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parts = xlsx_parts(
        [("S", x_row(x_cell("0", cell_type="s")) + "<row/>" * 3)], shared_strings=["v"]
    )
    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", 3 + 6)  # sst、si、t とシートの一部

    result = extract(zip_bytes(parts), XLSX_MIME)

    assert (result.text, result.truncated) == ("S\nv", True)


def test_stopped_with_empty_text_is_still_a_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", 0)

    result = extract(xlsx([("S", x_row(x_cell("1")))]), XLSX_MIME)

    assert (result.text, result.truncated) == ("", True)


# --- 長い文字列(S-7i(3)・(4)) ---


def test_long_shared_string_referenced_by_many_cells(monkeypatch: pytest.MonkeyPatch) -> None:
    built_lengths: list[int] = []
    original_build = text_lines.LineBuilder.build

    def recording_build(self: text_lines.LineBuilder, **kwargs: bool):
        raw_text = original_build(self, **kwargs)
        built_lengths.append(len(raw_text.text))
        return raw_text

    monkeypatch.setattr(text_lines.LineBuilder, "build", recording_build)
    cells = x_row(*[x_cell("0", cell_type="s")] * 20_000)
    raw = xlsx([("S", cells)], shared_strings=["x" * 100_000])
    limit = 250_000

    result = extract(raw, XLSX_MIME, limit)

    assert result.truncated is True
    value = "x" * 100_000
    assert result.text == f"S\n{value}\t{value}\t" + "x" * (limit - 200_004)
    assert built_lengths[0] <= limit + 100_002


@pytest.mark.parametrize("cell_type", ["s", "inlineStr", "str"])
def test_cut_string_is_truncated_even_when_normalization_shrinks_it(cell_type: str) -> None:
    """切った後の正規化で本文が上限以下に縮んでも、`truncated` にする。"""
    value = "a" + "\n" * 200 + "b"
    if cell_type == "s":
        raw = xlsx([("S", x_row(x_cell("0", cell_type="s")))], shared_strings=[value])
    else:
        raw = xlsx([("S", x_row(x_cell(value, cell_type=cell_type)))])

    result = extract(raw, XLSX_MIME, LIMIT)

    assert (result.text, result.truncated) == ("S\na", True)


def test_cut_number_is_truncated() -> None:
    raw = xlsx([("S", x_row(x_cell(" " * 200 + "1")))])

    assert extract(raw, XLSX_MIME, LIMIT).truncated is True


@pytest.mark.parametrize("length, truncated", [(LIMIT - 2, False), (LIMIT, True)])
def test_shared_string_length_boundary(length: int, truncated: bool) -> None:
    raw = xlsx([("S", x_row(x_cell("0", cell_type="s")))], shared_strings=["x" * length])

    assert extract(raw, XLSX_MIME, LIMIT).truncated is truncated


def test_cut_shared_string_that_no_cell_refers_to_is_not_truncation() -> None:
    raw = xlsx([("S", x_row(x_cell("0", cell_type="s")))], shared_strings=["ok", "x" * (LIMIT * 4)])

    result = extract(raw, XLSX_MIME, LIMIT)

    assert (result.text, result.truncated) == ("S\nok", False)


# --- セルの中の段落を整えると縮むもの ---


@pytest.mark.parametrize("filler", ["\n", " "], ids=["newlines", "spaces"])
@pytest.mark.parametrize("name", ["docx", "pptx"])
def test_cell_paragraph_that_shrinks_after_cleanup_does_not_hide_the_next_one(
    name: str, filler: str
) -> None:
    """整える前の長さで打ち切ると、後ろの段落が `truncated=false` のまま欠ける。"""
    first, second = "a" + filler * (LIMIT * 4), "KEPT"
    if name == "docx":
        paragraphs = w_paragraph(first) + w_paragraph(second)
        raw, mime_type = (
            docx(f"<w:tbl><w:tr><w:tc>{paragraphs}</w:tc></w:tr></w:tbl>"),
            DOCX_MIME,
        )
    else:
        cell = (
            f"<a:tc><a:txBody><a:p>{a_run(first)}</a:p><a:p>{a_run(second)}</a:p></a:txBody></a:tc>"
        )
        raw, mime_type = pptx([p_table([cell])]), PPTX_MIME

    result = extract(raw, mime_type, LIMIT)

    assert (result.text, result.truncated) == ("a KEPT", False)


def test_cell_paragraphs_over_the_limit_are_truncated() -> None:
    paragraphs = w_paragraph("x" * LIMIT) + w_paragraph("y")
    raw = docx(f"<w:tbl><w:tr><w:tc>{paragraphs}</w:tc></w:tr></w:tbl>")

    result = extract(raw, DOCX_MIME, LIMIT)

    assert (result.text, result.truncated) == ("x" * LIMIT, True)


# --- 途中で読むのをやめたことの記録(docx・pptx) ---


@pytest.mark.parametrize("name", ["docx", "pptx"])
def test_stopped_reading_is_truncated_even_when_normalization_shrinks_the_text(name: str) -> None:
    """集めた本文は上限を超えても、正規化で空行が縮むと上限に収まる。後ろの段落は読んでいない。"""
    if name == "docx":
        breaks = "<w:br/>" * 3
        raw = docx(
            w_paragraph("a") + f"<w:p><w:r>{breaks}<w:t>b</w:t></w:r></w:p>" + w_paragraph("LOST")
        )
        mime_type = DOCX_MIME
    else:
        second = "<a:br/>" * 3 + a_run("b")
        raw, mime_type = pptx([p_shape("a", second, "LOST")]), PPTX_MIME

    result = extract(raw, mime_type, 5)

    assert (result.text, result.truncated) == ("a\n\n\nb", True)


# --- 決定性(S-7i(5)) ---


@pytest.mark.parametrize("name", FORMATS)
def test_extraction_is_deterministic(name: str) -> None:
    raw, mime_type = documents_with_text("a" * 31, "b" * 40)[name]

    assert extract(raw, mime_type, LIMIT) == extract(raw, mime_type, LIMIT)


def test_scan_limited_extraction_is_deterministic(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits, "MAX_SCANNED_ELEMENTS", 500)
    rows = "".join(x_row(x_cell(str(number))) for number in range(1000))
    raw = xlsx([("S", rows)])

    first = extract(raw, XLSX_MIME)

    assert first.truncated is True
    assert extract(raw, XLSX_MIME) == first
