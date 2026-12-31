"""PowerPoint(pptx)の抽出(arch 4.5.4)。スライドの表示順に、図形の段落と表を行にする。"""

from collections.abc import Iterator

from lxml import etree

from loreley_indexer.documents.extraction.office import package as limits
from loreley_indexer.documents.extraction.office.errors import CorruptPackageError
from loreley_indexer.documents.extraction.office.package import OfficePackage
from loreley_indexer.documents.extraction.office.xml_parts import (
    alternate_content_branch,
    names_by_tag,
    office_document_part,
    read_relationships,
    read_tree,
    relationship_id,
)
from loreley_indexer.documents.extraction.results import RawText
from loreley_indexer.documents.extraction.text_lines import (
    ContentLimitReached,
    LineBuilder,
    join_cell_paragraphs,
)

_PRESENTATION_NAMESPACES = (
    "http://schemas.openxmlformats.org/presentationml/2006/main",
    "http://purl.oclc.org/ooxml/presentationml/main",
)
_DRAWING_NAMESPACES = (
    "http://schemas.openxmlformats.org/drawingml/2006/main",
    "http://purl.oclc.org/ooxml/drawingml/main",
)
_P = names_by_tag(
    _PRESENTATION_NAMESPACES,
    (
        *("presentation", "sldIdLst", "sldId"),
        *("sld", "cSld", "spTree", "sp", "pic", "graphicFrame", "nvPr", "ph"),
    ),
)
_A = names_by_tag(_DRAWING_NAMESPACES, ("p", "t", "br", "tbl", "tr", "tc", "txBody"))
_SHAPE_NAMES = frozenset({"sp", "pic", "graphicFrame"})
# スライド番号・日付・フッター・ヘッダーは、ヘッダー・フッターと同じ扱いで出さない。
_SKIPPED_PLACEHOLDER_TYPES = frozenset({"sldNum", "dt", "ftr", "hdr"})
_TRUE_VALUES = frozenset({"1", "true"})


def powerpoint_to_text(raw_content: bytes, max_content_bytes: int) -> RawText:
    package = OfficePackage(raw_content, max_total_bytes=limits.MAX_DOCUMENT_TOTAL_BYTES)
    builder = LineBuilder(max_content_bytes)
    try:
        for slide_part in _slide_parts(package):
            builder.start_section()
            # 木はスライドごとに作り、残さない。
            _add_shapes(_shape_tree(package, slide_part), builder, max_content_bytes)
    except ContentLimitReached:
        return builder.build(stopped_early=True)
    return builder.build()


def _slide_parts(package: OfficePackage) -> list[str]:
    """表示順のスライドの部品名。1 枚でも参照先がなければ、黙って欠かさず破損にする。"""
    presentation_part = office_document_part(package)
    # 関係を先に読む。2 つの部品の木を同時に持たないようにする(戻り値は辞書だけ)
    relationships = read_relationships(package, presentation_part)
    presentation = read_tree(package, presentation_part)
    if _P.get(presentation.tag) != "presentation":
        raise CorruptPackageError
    slide_parts: list[str] = []
    for slide_list in presentation:
        if _P.get(slide_list.tag) != "sldIdLst":
            continue
        for slide_id in slide_list:
            if _P.get(slide_id.tag) != "sldId":
                continue
            relationship = relationships.get(relationship_id(slide_id) or "")
            if (
                relationship is None
                or relationship.is_external
                or not package.has_part(relationship.part_name)
            ):
                raise CorruptPackageError
            slide_parts.append(relationship.part_name)
    return slide_parts


def _shape_tree(package: OfficePackage, slide_part: str) -> etree._Element:
    slide = read_tree(package, slide_part)
    if _P.get(slide.tag) != "sld":
        raise CorruptPackageError
    for common_slide_data in slide:
        if _P.get(common_slide_data.tag) != "cSld":
            continue
        for child in common_slide_data:
            if _P.get(child.tag) == "spTree":
                return child
    raise CorruptPackageError


def _add_shapes(element: etree._Element, builder: LineBuilder, max_content_bytes: int) -> None:
    for child in _content_children(element):
        name = _A.get(child.tag)
        if name == "p":
            builder.add_paragraph(_paragraph_text(child))
        elif name == "tbl":
            _add_table(child, builder, max_content_bytes)
        else:
            _add_shapes(child, builder, max_content_bytes)


def _add_table(table: etree._Element, builder: LineBuilder, max_content_bytes: int) -> None:
    for row in table:
        if _A.get(row.tag) != "tr":
            continue
        for cell in row:
            # 横の結合で隠れたセルは出さず、縦の結合の続きは列の位置を保つ空のセルにする。
            if _A.get(cell.tag) != "tc" or cell.get("hMerge") in _TRUE_VALUES:
                continue
            if cell.get("vMerge") in _TRUE_VALUES:
                builder.add_cell("")
            else:
                builder.add_cell(
                    join_cell_paragraphs(_cell_paragraph_texts(cell), max_content_bytes)
                )
        builder.end_row()


def _cell_paragraph_texts(cell: etree._Element) -> Iterator[str]:
    for text_body in cell:
        if _A.get(text_body.tag) != "txBody":
            continue
        for paragraph in text_body:
            if _A.get(paragraph.tag) == "p":
                yield _paragraph_text(paragraph)


def _paragraph_text(paragraph: etree._Element) -> str:
    pieces: list[str] = []
    _collect_run_text(paragraph, pieces)
    return "".join(pieces)


def _collect_run_text(element: etree._Element, pieces: list[str]) -> None:
    for child in _content_children(element):
        name = _A.get(child.tag)
        if name == "t":
            pieces.append(child.text or "")
        elif name == "br":
            pieces.append("\n")
        else:
            _collect_run_text(child, pieces)


def _content_children(element: etree._Element) -> Iterator[etree._Element]:
    for child in element:
        branch = alternate_content_branch(child)
        if branch is not None and not _is_header_or_footer_shape(branch):
            yield branch


def _is_header_or_footer_shape(element: etree._Element) -> bool:
    if _P.get(element.tag) not in _SHAPE_NAMES:
        return False
    # `p:sp/p:nvSpPr/p:nvPr/p:ph`(図形の種類ごとに 2 段目の名前が違う)。
    return any(
        _P.get(placeholder.tag) == "ph" and placeholder.get("type") in _SKIPPED_PLACEHOLDER_TYPES
        for non_visual in element
        for properties in non_visual
        if _P.get(properties.tag) == "nvPr"
        for placeholder in properties
    )
