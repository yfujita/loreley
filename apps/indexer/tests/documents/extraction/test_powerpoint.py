"""PowerPoint(pptx)の抽出(arch 4.5.4、16.2 S-7d)。"""

import io

from pptx import Presentation
from pptx.util import Inches

from tests.documents.extraction.office_helpers import extract
from tests.documents.extraction.office_samples import (
    PPTX_MIME,
    STRICT,
    a_cell,
    a_run,
    p_shape,
    p_table,
    pptx,
)


def text_of(*slides: str, **options: object) -> str:
    return extract(pptx(list(slides), **options), PPTX_MIME).text


def test_slides_follow_the_presentation_order_with_a_blank_line_between_them() -> None:
    text = text_of(p_shape("二番目"), p_shape("一番目"), p_shape("三番目"), slide_order=[2, 1, 3])

    assert text == "一番目\n\n二番目\n\n三番目"


def test_slide_without_text_adds_no_extra_blank_line() -> None:
    assert text_of(p_shape("a"), "", p_shape("b"), "") == "a\n\nb"


def test_presentation_written_by_python_pptx_is_read() -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "事業計画"
    slide.placeholders[1].text = "売上を伸ばす"
    slide.notes_slide.notes_text_frame.text = "発表者だけのメモ"
    table = slide.shapes.add_table(2, 2, Inches(1), Inches(3), Inches(4), Inches(1)).table
    for row_index, values in enumerate([("年度", "目標"), ("2027", "10 億")]):
        for column_index, value in enumerate(values):
            table.cell(row_index, column_index).text = value
    second = presentation.slides.add_slide(presentation.slide_layouts[6])
    group = second.shapes.add_group_shape()
    inner = group.shapes.add_group_shape()
    box = inner.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1))
    box.text_frame.text = "入れ子のグループ\v改行の後"
    output = io.BytesIO()
    presentation.save(output)

    text = extract(output.getvalue(), PPTX_MIME).text

    assert text == "事業計画\n売上を伸ばす\n年度\t目標\n2027\t10 億\n\n入れ子のグループ\n改行の後"


def test_line_breaks_inside_a_paragraph_do_not_join_words() -> None:
    paragraph = f"{a_run('前')}<a:br/>{a_run('後')}<a:fld id='x' type='y'><a:t>欄</a:t></a:fld>"

    assert text_of(p_shape(paragraph)) == "前\n後欄"


def test_header_and_footer_placeholders_are_not_output() -> None:
    shapes = (
        p_shape("題名", placeholder="title")
        + p_shape("12", placeholder="sldNum")
        + p_shape("2026/12/31", placeholder="dt")
        + p_shape("社外秘フッター", placeholder="ftr")
        + p_shape("ヘッダー", placeholder="hdr")
        + p_shape("本文", placeholder="body")
    )

    assert text_of(shapes) == "題名\n本文"


def test_merged_table_cells() -> None:
    rows = [
        a_cell("横の始まり", 'gridSpan="2"') + a_cell("隠れた", 'hMerge="1"') + a_cell("右"),
        a_cell("縦の始まり", 'rowSpan="2"') + a_cell("b") + a_cell("c"),
        a_cell("隠れた", 'vMerge="true"') + a_cell("e") + a_cell("f"),
        a_cell("隠れた", 'vMerge="1" hMerge="1"') + a_cell("g"),
        a_cell("") + a_cell(""),
    ]

    assert text_of(p_table(rows)) == "横の始まり\t右\n縦の始まり\tb\tc\n\te\tf\ng"


def test_alternate_content_is_read_once() -> None:
    shapes = (
        f"<mc:AlternateContent><mc:Choice Requires='a14'>{p_shape('選択')}</mc:Choice>"
        f"<mc:Fallback>{p_shape('代替')}</mc:Fallback></mc:AlternateContent>"
    )

    assert text_of(shapes) == "選択"


def test_hidden_slide_is_included() -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[0])
    slide.shapes.title.text = "非表示の内容"
    slide._element.set("show", "0")
    output = io.BytesIO()
    presentation.save(output)

    assert extract(output.getvalue(), PPTX_MIME).text == "非表示の内容"


def test_strict_namespaces_are_read() -> None:
    assert text_of(p_shape("厳密形式"), namespaces=STRICT) == "厳密形式"


def test_presentation_without_slides_is_extracted_as_empty() -> None:
    assert text_of() == ""
