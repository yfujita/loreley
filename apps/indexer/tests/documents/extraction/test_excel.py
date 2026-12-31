"""Excel(xlsx)の抽出(arch 4.5.5、16.2 S-7e)。"""

import datetime
import io

import pytest
from openpyxl import Workbook, load_workbook

from loreley_indexer.documents.extraction.office import excel
from tests.documents.extraction.office_helpers import extract
from tests.documents.extraction.office_samples import (
    STRICT,
    XLSX_MIME,
    inline_cell,
    relationships,
    sheet_xml,
    styles_xml,
    x_cell,
    x_row,
    xlsx,
    xlsx_parts,
    zip_bytes,
)


def text_of(*sheets: tuple[str, str], **options: object) -> str:
    return extract(xlsx(list(sheets), **options), XLSX_MIME).text


def one_row(*cells: str, **options: object) -> str:
    """シート名の行を除いた本文。"""
    text = text_of(("S", x_row(*cells)), **options)
    return text.removeprefix("S\n")


def save(workbook: Workbook) -> bytes:
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def test_sheets_in_order_with_names_and_a_blank_line_between_them() -> None:
    workbook = Workbook()
    first = workbook.active
    first.title = "売上"
    first.append(["品名", "数量"])
    first.append(["りんご", 3])
    workbook.create_sheet("空のシート")
    hidden = workbook.create_sheet("非表示")
    hidden.sheet_state = "hidden"
    hidden.append(["隠れた値"])

    text = extract(save(workbook), XLSX_MIME).text

    assert text == "売上\n品名\t数量\nりんご\t3\n\n非表示\n隠れた値"


def test_empty_cells_and_rows() -> None:
    rows = (
        x_row(x_cell("1", "B1"), x_cell("2", "E1"), x_cell("", "F1"), "<c r='G1'/>")
        + "<row r='2'/>"
        + x_row(x_cell("", "A3", "str"))
        + x_row(x_cell("3", "C4"))
    )

    assert text_of(("S", rows)) == "S\n\t1\t\t\t2\n\t\t3"


def test_cells_without_or_with_backward_references_are_placed_in_the_next_column() -> None:
    cells = [
        x_cell("1", "C1"),
        x_cell("2"),
        x_cell("3", "A1"),
        x_cell("4", "E1"),
        x_cell("5", "G1"),
    ]

    assert one_row(*cells) == "\t\t1\t2\t3\t4\t5"


def test_the_last_column_is_accepted() -> None:
    assert one_row(x_cell("1", "XFD1")) == "\t" * 16383 + "1"


def test_the_dimension_and_row_numbers_are_not_used() -> None:
    sheet = sheet_xml(
        "<row r='999999999'><c r='A1'><v>1</v></c><c r='D1'><v>2</v></c></row>"
        "<row r='1'><c r='A1'><v>3</v></c></row>",
        head='<dimension ref="A1:A1"/>',
    )

    assert text_of(("S", sheet)) == "S\n1\t\t\t2\n3"


def test_value_types() -> None:
    cells = [
        x_cell("0", cell_type="s"),
        inline_cell("行内の文字列"),
        x_cell("数式の結果", cell_type="str"),
        x_cell("#N/A", cell_type="e"),
        x_cell("1", cell_type="b"),
        x_cell("0", cell_type="b"),
        x_cell("2026-12-31T10:00:00", cell_type="d"),
        x_cell("42"),
        x_cell("-7"),
        x_cell("0.30000000000000004"),
        x_cell("1.5E3", cell_type="n"),
        x_cell("読めない数値"),
    ]

    assert one_row(*cells, shared_strings=["共有文字列"]).split("\t") == [
        "共有文字列",
        "行内の文字列",
        "数式の結果",
        "#N/A",
        "TRUE",
        "FALSE",
        "2026-12-31 10:00:00",
        "42",
        "-7",
        "0.3",
        "1500",
        "読めない数値",
    ]


@pytest.mark.parametrize(
    ("value", "expected"),
    [("1", "TRUE"), ("true", "TRUE"), ("0", "FALSE"), ("false", "FALSE")],
)
def test_boolean_values(value: str, expected: str) -> None:
    assert one_row(x_cell(value, cell_type="b")) == expected


@pytest.mark.parametrize("index", [" 0 ", "\n0\t", "0\r\n"])
def test_shared_string_index_surrounded_by_whitespace(index: str) -> None:
    assert one_row(x_cell(index, cell_type="s"), shared_strings=["値"]) == "値"


def test_infinite_and_nan_values_are_kept_as_written_without_failing() -> None:
    styles = styles_xml([0, 14, 46])
    cells = [
        x_cell(value, style=style) for value in ("1E999", "-1E999", "NaN") for style in (0, 1, 2)
    ]

    assert (
        one_row(*cells, styles=styles).split("\t") == ["1E999"] * 3 + ["-1E999"] * 3 + ["NaN"] * 3
    )


def test_formulas_show_only_the_saved_result() -> None:
    cells = [
        "<c r='A1'><f>SUM(B1:C1)</f><v>10</v></c>",
        "<c r='B1'><f>RAND()</f></c>",
        "<c r='C1' t='str'><f>\"a\"&amp;\"b\"</f><v>ab</v></c>",
    ]

    assert one_row(*cells) == "10\t\tab"


def test_cell_text_is_put_on_one_line() -> None:
    cells = [
        inline_cell(" 改行\nと\tタブ\r\nの　全角空白 "),
        x_cell("0", cell_type="s"),
        x_cell("a_x000D__x000A_b_x005F_x0041_c_x0041_d", cell_type="str"),
    ]

    assert one_row(*cells, shared_strings=["一_x000D_二\n三"]) == (
        "改行 と タブ の　全角空白\t一 二 三\ta  b_x0041_c_x0041_d"
    )


def test_phonetic_readings_are_not_output() -> None:
    shared = "<r><t>漢</t></r><r><t>字</t></r><rPh sb='0' eb='2'><t>かんじ</t></rPh>"
    inline = "<c t='inlineStr'><is><t>東京</t><rPh><t>とうきょう</t></rPh></is></c>"

    assert one_row(x_cell("0", cell_type="s"), inline, shared_strings=[shared]) == "漢字\t東京"


def test_chart_sheet_is_skipped() -> None:
    workbook = Workbook()
    workbook.active.title = "data"
    workbook.active.append(["value"])
    workbook.create_chartsheet("グラフ")

    assert extract(save(workbook), XLSX_MIME).text == "data\nvalue"


def test_roles_are_decided_by_relationship_types_not_file_names() -> None:
    parts = xlsx_parts([("S", x_row(x_cell("0", cell_type="s")))], shared_strings=["値"])
    parts["xl/other.bin"] = parts.pop("xl/sharedStrings.xml")
    parts["xl/_rels/workbook.xml.rels"] = relationships(
        [
            ("rId1", "worksheet", "worksheets/sheet1.xml"),
            ("rId2", "sharedStrings", "other.bin"),
        ]
    )

    assert extract(zip_bytes(parts), XLSX_MIME).text == "S\n値"


def test_missing_styles_and_shared_strings_parts_are_treated_as_empty() -> None:
    parts = xlsx_parts([("S", x_row(x_cell("45000", style=3)))], styles=styles_xml([0]))
    del parts["xl/styles.xml"]

    assert extract(zip_bytes(parts), XLSX_MIME).text == "S\n45000"


def test_strict_namespaces_are_read() -> None:
    text = text_of(
        ("S", x_row(x_cell("0", cell_type="s"), x_cell("45000", style=0))),
        shared_strings=["厳密"],
        styles=styles_xml([14], namespaces=STRICT),
        namespaces=STRICT,
    )

    assert text == "S\n厳密\t2023-03-15"


@pytest.mark.parametrize(
    ("format_id", "value", "expected"),
    [
        (14, "45000", "2023-03-15"),
        (22, "45000.5", "2023-03-15 12:00:00"),
        (20, "0.25", "06:00:00"),
        (46, "1.25", "30:00:00"),
        (58, "45000", "2023-03-15"),
        (164, "45000", "2023-03-15"),
        (165, "1.25", "30:00:00"),
        (166, "45000", "45000"),
        (167, "45000", "45000"),
        (0, "45000", "45000"),
    ],
)
def test_number_formats_from_the_styles_part(format_id: int, value: str, expected: str) -> None:
    styles = styles_xml(
        [format_id],
        {164: 'ggge"年"m"月"d"日"', 165: "[h]:mm", 166: '0"時間"', 167: "[Red]0"},
    )

    assert one_row(x_cell(value, style=0), styles=styles) == expected


def test_custom_format_overrides_a_builtin_id() -> None:
    assert one_row(x_cell("45000", style=0), styles=styles_xml([14], {14: "0.00"})) == "45000"


def test_cell_without_a_style_uses_the_first_cell_format() -> None:
    assert one_row(x_cell("45000"), styles=styles_xml([14])) == "2023-03-15"


def test_too_long_format_code_is_not_a_date() -> None:
    styles = styles_xml([164, 165], {164: "y" * 255, 165: "y" * 256})

    text = one_row(x_cell("45000", style=0), x_cell("45000", style=1), styles=styles)

    assert text == "2023-03-15\t45000"


def test_date1904_workbook() -> None:
    text = one_row(
        x_cell("0.5", style=0),
        x_cell("1", style=0),
        x_cell("45000", style=0),
        styles=styles_xml([14]),
        workbook_properties='<workbookPr date1904="1"/>',
    )

    assert text == "12:00:00\t1904-01-02\t2027-03-16"


def test_date1904_dates_after_year_9999_stay_numbers_without_failing() -> None:
    text = one_row(
        x_cell("2957003", style=0),
        x_cell("2957004", style=0),
        x_cell("2958465", style=0),
        styles=styles_xml([14]),
        workbook_properties='<workbookPr date1904="true"/>',
    )

    assert text == "9999-12-31\t2957004\t2958465"


@pytest.mark.parametrize("epoch_1904", [False, True])
def test_dates_and_numbers_match_openpyxl(epoch_1904: bool) -> None:
    """日付・数値の種類の判定が、openpyxl で読んだ結果と一致する。"""
    workbook = Workbook()
    if epoch_1904:
        workbook.epoch = datetime.datetime(1904, 1, 1)
    sheet = workbook.active
    sheet.title = "S"
    values = [
        datetime.datetime(2026, 12, 31, 23, 59, 58),
        datetime.date(2000, 2, 29),
        datetime.time(9, 30),
        datetime.timedelta(hours=30, minutes=5),
        1234567,
        0.15,
    ]
    sheet.append(values)
    custom_formats = ['yyyy"年"m"月"d"日"', "[h]:mm:ss", "#,##0;[Red]-#,##0", '0"日"', "mm:ss"]
    for column, number_format in enumerate(custom_formats, start=1):
        cell = sheet.cell(row=2, column=column, value=45000.25)
        cell.number_format = number_format
    raw = save(workbook)

    expected_rows = []
    for row in load_workbook(io.BytesIO(raw), read_only=True, data_only=True).active.values:
        expected_rows.append("\t".join(_as_text(value) for value in row if value is not None))

    assert extract(raw, XLSX_MIME).text == "\n".join(["S", *expected_rows])


def _as_text(value: object) -> str:
    if isinstance(value, datetime.datetime):
        rounded = value + datetime.timedelta(microseconds=500_000)
        if rounded.time() < datetime.time(0, 0, 1):
            return rounded.date().isoformat()
        return rounded.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, datetime.time):
        return value.strftime("%H:%M:%S")
    if isinstance(value, datetime.timedelta):
        hours, remainder = divmod(round(value.total_seconds()), 3600)
        return f"{hours}:{remainder // 60:02d}:{remainder % 60:02d}"
    return str(value)


def test_workbook_without_values_is_extracted_as_empty() -> None:
    assert text_of(("Sheet1", ""), ("Sheet2", "<row><c r='A1'/></row>")) == ""


@pytest.mark.parametrize("character", ['"', "["], ids=["quotes", "brackets"])
def test_huge_format_code_is_analyzed_once_with_a_short_prefix(
    monkeypatch: pytest.MonkeyPatch, character: str
) -> None:
    """長い書式を、書式の参照(`xf`)やセルの数だけ解析し直さず、全体を解析にも回さない。"""
    code_lengths: list[int] = []
    analyze = excel.number_format_kind

    def recording_analyze(format_id: int, format_code: str | None) -> object:
        code_lengths.append(len(format_code or ""))
        return analyze(format_id, format_code)

    monkeypatch.setattr(excel, "number_format_kind", recording_analyze)
    num_cells = 500
    styles = styles_xml([164] * num_cells, {164: character * 1_000_000})
    rows = "".join(x_row(x_cell("1.5", style=index)) for index in range(num_cells))

    result = extract(xlsx([("S", rows)], styles=styles), XLSX_MIME)

    assert result.text == "\n".join(["S", *["1.5"] * num_cells])
    [code_length] = code_lengths
    assert code_length <= 256
