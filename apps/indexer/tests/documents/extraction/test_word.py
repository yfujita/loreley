"""Word(docx)の抽出(arch 4.5.3、16.2 S-7c)。"""

import io

from docx import Document

from tests.documents.extraction.office_helpers import extract
from tests.documents.extraction.office_samples import (
    DOCX_MIME,
    STRICT,
    docx,
    w_cell,
    w_paragraph,
    w_run,
    w_table,
    zip_bytes,
)


def text_of(body: str) -> str:
    return extract(docx(body), DOCX_MIME).text


def test_japanese_paragraphs_and_tables_keep_the_document_order() -> None:
    body = (
        w_paragraph("第1章 概要")
        + w_table([["項目", "内容"], ["目的", "社内検索"]])
        + w_paragraph("第2章 詳細")
        + w_table([["担当", "総務部"]])
    )

    assert text_of(body) == "第1章 概要\n項目\t内容\n目的\t社内検索\n第2章 詳細\n担当\t総務部"


def test_document_written_by_python_docx_is_read() -> None:
    document = Document()
    document.add_heading("就業規則", level=1)
    document.add_paragraph("休暇は年 20 日です。")
    table = document.add_table(rows=2, cols=2)
    for row_index, values in enumerate([("区分", "日数"), ("有給", "20")]):
        for column_index, value in enumerate(values):
            table.cell(row_index, column_index).text = value
    document.sections[0].header.paragraphs[0].text = "社外秘ヘッダー"
    output = io.BytesIO()
    document.save(output)

    text = extract(output.getvalue(), DOCX_MIME).text

    assert text == "就業規則\n休暇は年 20 日です。\n区分\t日数\n有給\t20"


def test_tracked_changes_keep_insertions_and_drop_deletions() -> None:
    body = (
        "<w:p>"
        + w_run("前")
        + f"<w:ins w:id='1'>{w_run('挿入')}</w:ins>"
        + "<w:del w:id='2'><w:r><w:delText>削除</w:delText></w:r></w:del>"
        + f"<w:moveTo w:id='3'>{w_run('移動先')}</w:moveTo>"
        + f"<w:moveFrom w:id='4'>{w_run('移動元')}</w:moveFrom>"
        + w_run("後")
        + "</w:p>"
    )

    assert text_of(body) == "前挿入移動先後"


def test_deleted_table_rows_are_not_output() -> None:
    body = (
        "<w:tbl>"
        f"<w:tr>{w_cell('残る行')}</w:tr>"
        f"<w:tr><w:trPr><w:del w:id='1'/></w:trPr>{w_cell('削除された行')}</w:tr>"
        f"<w:ins w:id='2'><w:tr>{w_cell('追加された行')}</w:tr></w:ins>"
        "</w:tbl>"
    )

    assert text_of(body) == "残る行\n追加された行"


def test_content_controls_and_links_are_read_at_every_level() -> None:
    body = (
        f"<w:sdt><w:sdtPr/><w:sdtContent>{w_paragraph('本文の部品')}</w:sdtContent></w:sdt>"
        f"<w:p><w:sdt><w:sdtContent>{w_run('行内の部品')}</w:sdtContent></w:sdt>"
        f"<w:hyperlink>{w_run('リンク')}</w:hyperlink></w:p>"
        "<w:tbl>"
        f"<w:sdt><w:sdtContent><w:tr><w:sdt><w:sdtContent>{w_cell('包まれたセル')}"
        "</w:sdtContent></w:sdt></w:tr></w:sdtContent></w:sdt>"
        "</w:tbl>"
        f"<w:customXml><w:unknown>{w_paragraph('知らない要素の中')}</w:unknown></w:customXml>"
    )

    assert text_of(body) == "本文の部品\n行内の部品リンク\n包まれたセル\n知らない要素の中"


def test_textbox_is_output_once_after_its_paragraph() -> None:
    textbox = f"<w:txbxContent>{w_paragraph('箱の中')}</w:txbxContent>"
    body = (
        "<w:p>"
        + w_run("段落の前半")
        + "<w:r><mc:AlternateContent>"
        + f"<mc:Choice Requires='wps'><w:drawing>{textbox}</w:drawing></mc:Choice>"
        + f"<mc:Fallback><w:pict>{textbox}</w:pict></mc:Fallback>"
        + "</mc:AlternateContent></w:r>"
        + w_run("後半")
        + "</w:p>"
        + w_paragraph("次の段落")
    )

    assert text_of(body) == "段落の前半後半\n箱の中\n次の段落"


def test_alternate_content_without_a_choice_uses_the_fallback() -> None:
    fallback = f"<mc:Fallback>{w_paragraph('代替')}</mc:Fallback>"
    body = f"<mc:AlternateContent>{fallback}</mc:AlternateContent>"

    assert text_of(body) == "代替"


def test_ruby_keeps_the_base_text_and_drops_the_reading() -> None:
    body = (
        "<w:p><w:r><w:ruby><w:rubyPr/>"
        f"<w:rt>{w_run('とうきょう')}</w:rt><w:rubyBase>{w_run('東京')}</w:rubyBase>"
        "</w:ruby></w:r></w:p>"
    )

    assert text_of(body) == "東京"


def test_field_codes_and_tab_stop_definitions_are_not_text() -> None:
    body = (
        "<w:p><w:pPr><w:tabs><w:tab w:val='left' w:pos='100'/></w:tabs></w:pPr>"
        "<w:r><w:fldChar w:fldCharType='begin'/></w:r>"
        "<w:r><w:instrText>PAGEREF _Toc1</w:instrText></w:r>" + w_run("目次") + "</w:p>"
    )

    assert text_of(body) == "目次"


def test_breaks_tabs_hyphens_and_math() -> None:
    body = (
        "<w:p>"
        f"{w_run('a')}<w:r><w:tab/></w:r>{w_run('b')}<w:r><w:br/></w:r>{w_run('c')}"
        f"<w:r><w:cr/></w:r>{w_run('d')}<w:r><w:noBreakHyphen/></w:r>{w_run('e')}"
        "<m:oMath><m:r><m:t>x=1</m:t></m:r></m:oMath>"
        "</w:p>"
    )

    assert text_of(body) == "a\tb\nc\nd-ex=1"


def test_empty_paragraphs_and_empty_rows_are_not_output() -> None:
    body = (
        w_paragraph("一")
        + "<w:p/>"
        + w_paragraph("　 ")
        + "<w:p><w:r><w:br/></w:r></w:p>"
        + w_table([["", ""], ["", "二"], ["三", ""]])
    )

    assert text_of(body) == "一\n\t二\n三"


def test_merged_cells_are_not_duplicated_and_keep_the_column_position() -> None:
    body = (
        "<w:tbl>"
        f"<w:tr>{w_cell('横に結合', '<w:gridSpan w:val="2"/>')}{w_cell('右')}</w:tr>"
        f"<w:tr>{w_cell('縦の始まり', '<w:vMerge w:val="restart"/>')}{w_cell('b')}</w:tr>"
        f"<w:tr>{w_cell('隠れた文字', '<w:vMerge/>')}{w_cell('d')}</w:tr>"
        f"<w:tr>{w_cell('続き', '<w:vMerge w:val="continue"/>')}{w_cell('f')}</w:tr>"
        "</w:tbl>"
    )

    assert text_of(body) == "横に結合\t右\n縦の始まり\tb\n\td\n\tf"


def test_cell_paragraphs_and_nested_tables_are_joined_with_spaces() -> None:
    nested = w_table([["内1", "内2"]])
    textbox = (
        f"<w:r><w:drawing><w:txbxContent>{w_paragraph('箱')}</w:txbxContent></w:drawing></w:r>"
    )
    body = (
        "<w:tbl><w:tr><w:tc>"
        f"{w_paragraph('1 行目')}<w:p/>"
        f"<w:p>{w_run('改行')}<w:r><w:br/></w:r>{w_run('の後')}{textbox}</w:p>"
        f"{nested}"
        f"</w:tc>{w_cell('右')}</w:tr></w:tbl>"
    )

    assert text_of(body) == "1 行目 改行 の後 箱 内1 内2\t右"


def test_strict_namespaces_are_read() -> None:
    body = w_paragraph("厳密形式") + w_table([["a", "b"]])

    assert extract(docx(body, STRICT), DOCX_MIME).text == "厳密形式\na\tb"


def test_headers_footnotes_and_comments_parts_are_ignored() -> None:
    parts = {
        "_rels/.rels": (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="x/officeDocument" Target="/word/document.xml"/>'
            "</Relationships>"
        ),
        "word/document.xml": (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body>{w_paragraph('本文')}</w:body></w:document>"
        ),
        "word/header1.xml": "<broken",
        "word/comments.xml": "<broken",
        "word/footnotes.xml": "<broken",
    }

    assert extract(zip_bytes(parts), DOCX_MIME).text == "本文"


def test_document_without_text_is_extracted_as_empty() -> None:
    result = extract(docx("<w:p/>"), DOCX_MIME)

    assert (result.text, result.truncated) == ("", False)
