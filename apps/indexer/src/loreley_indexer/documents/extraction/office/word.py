"""Word(docx)の抽出(arch 4.5.3)。段落と表を文書順に行にする。"""

from collections.abc import Iterator

from lxml import etree

from loreley_indexer.documents.extraction.office import package as limits
from loreley_indexer.documents.extraction.office.errors import CorruptPackageError
from loreley_indexer.documents.extraction.office.package import OfficePackage
from loreley_indexer.documents.extraction.office.xml_parts import (
    alternate_content_branch,
    names_by_tag,
    office_document_part,
    read_tree,
)
from loreley_indexer.documents.extraction.results import RawText
from loreley_indexer.documents.extraction.text_lines import (
    ContentLimitReached,
    LineBuilder,
    join_cell_paragraphs,
)

_WORD_NAMESPACES = (
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "http://purl.oclc.org/ooxml/wordprocessingml/main",
)
_MATH_NAMESPACES = (
    "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "http://purl.oclc.org/ooxml/officeDocument/math",
)
_WORD_TAG_PREFIXES = tuple(f"{{{namespace}}}" for namespace in _WORD_NAMESPACES)
_W = names_by_tag(
    _WORD_NAMESPACES,
    (
        "document",
        "body",
        "p",
        "tbl",
        "tr",
        "tc",
        "trPr",
        "tcPr",
        "vMerge",
        "tblGrid",
        "del",
        "moveFrom",
        "instrText",
        "delText",
        "rt",
        "t",
        "tab",
        "br",
        "cr",
        "noBreakHyphen",
        "txbxContent",
    ),
)
_MATH_TEXT = names_by_tag(_MATH_NAMESPACES, ("t",))
# 削除分、フィールドコード、ルビの読み。表の列の定義も本文ではない。
_SKIPPED_NAMES = frozenset({"tblGrid", "del", "moveFrom", "instrText", "delText", "rt"})
_BLOCK_NAMES = frozenset({"p", "tbl"})
_ROW_NAMES = frozenset({"tr"})
_CELL_NAMES = frozenset({"tc"})
_SEPARATORS = {"tab": "\t", "br": "\n", "cr": "\n", "noBreakHyphen": "-"}


def word_to_text(raw_content: bytes, max_content_bytes: int) -> RawText:
    package = OfficePackage(raw_content, max_total_bytes=limits.MAX_DOCUMENT_TOTAL_BYTES)
    document = read_tree(package, office_document_part(package))
    if _W.get(document.tag) != "document":
        raise CorruptPackageError
    bodies = [child for child in document if _W.get(child.tag) == "body"]
    # 本文の入れ物(必須の要素)がない文書を、空の本文として成功にしない。
    if not bodies:
        raise CorruptPackageError
    builder = LineBuilder(max_content_bytes)
    try:
        for body in bodies:
            _add_blocks(body, builder, max_content_bytes)
    except ContentLimitReached:
        return builder.build(stopped_early=True)
    return builder.build()


def _add_blocks(container: etree._Element, builder: LineBuilder, max_content_bytes: int) -> None:
    for block in _walk(container, _BLOCK_NAMES):
        if _W.get(block.tag) == "p":
            text, textboxes = _read_paragraph(block)
            builder.add_paragraph(text)
            for textbox in textboxes:
                _add_blocks(textbox, builder, max_content_bytes)
            continue
        for row in _rows(block):
            for cell in _cells(row):
                text = (
                    ""
                    if _is_vertical_merge_continuation(cell)
                    else join_cell_paragraphs(_paragraph_texts(cell), max_content_bytes)
                )
                builder.add_cell(text)
            builder.end_row()


def _paragraph_texts(container: etree._Element) -> Iterator[str]:
    """セルの中の段落・テキストボックス・入れ子の表の段落を、文書順に返す。"""
    for block in _walk(container, _BLOCK_NAMES):
        if _W.get(block.tag) == "p":
            text, textboxes = _read_paragraph(block)
            yield text
            for textbox in textboxes:
                yield from _paragraph_texts(textbox)
            continue
        for row in _rows(block):
            for cell in _cells(row):
                if not _is_vertical_merge_continuation(cell):
                    yield from _paragraph_texts(cell)


def _read_paragraph(paragraph: etree._Element) -> tuple[str, list[etree._Element]]:
    """(段落の文字, 段落が含むテキストボックス)。テキストボックスは段落の後に別の段落として出す。"""
    pieces: list[str] = []
    textboxes: list[etree._Element] = []
    _collect_run_text(paragraph, pieces, textboxes)
    return "".join(pieces), textboxes


def _collect_run_text(
    element: etree._Element, pieces: list[str], textboxes: list[etree._Element]
) -> None:
    for child in _content_children(element):
        name = _W.get(child.tag)
        if name == "t" or child.tag in _MATH_TEXT:
            pieces.append(child.text or "")
        elif name in _SEPARATORS:
            pieces.append(_SEPARATORS[name])
        elif name == "txbxContent":
            textboxes.append(child)
        else:
            _collect_run_text(child, pieces, textboxes)


def _rows(table: etree._Element) -> Iterator[etree._Element]:
    """削除された行(変更履歴)は出さない。"""
    return (row for row in _walk(table, _ROW_NAMES) if not _is_deleted_row(row))


def _cells(row: etree._Element) -> Iterator[etree._Element]:
    return _walk(row, _CELL_NAMES)


def _walk(container: etree._Element, wanted_names: frozenset[str]) -> Iterator[etree._Element]:
    """`wanted_names` の要素を文書順に返す(その中には入らない)。

    ほかの要素は、`w:sdt` のような包みや知らない要素で文字が黙って欠けないよう、中に入る。
    深い入れ子で generator の受け渡しが積み重ならないよう、再帰にしない。
    """
    stack = [_content_children(container)]
    while stack:
        child = next(stack[-1], None)
        if child is None:
            stack.pop()
        elif _W.get(child.tag) in wanted_names:
            yield child
        else:
            stack.append(_content_children(child))


def _content_children(element: etree._Element) -> Iterator[etree._Element]:
    """本文をたどる対象の子。プロパティ(`...Pr`)と削除分などは除く。"""
    for child in element:
        tag = child.tag
        if _W.get(tag) in _SKIPPED_NAMES:
            continue
        if tag.endswith("Pr") and tag.startswith(_WORD_TAG_PREFIXES):
            continue
        branch = alternate_content_branch(child)
        if branch is not None:
            yield branch


def _is_deleted_row(row: etree._Element) -> bool:
    return any(_W.get(mark.tag) == "del" for mark in _property_children(row, "trPr"))


def _is_vertical_merge_continuation(cell: etree._Element) -> bool:
    for mark in _property_children(cell, "tcPr"):
        if _W.get(mark.tag) == "vMerge":
            return all(mark.get(f"{prefix}val") != "restart" for prefix in _WORD_TAG_PREFIXES)
    return False


def _property_children(element: etree._Element, properties: str) -> Iterator[etree._Element]:
    for child in element:
        if _W.get(child.tag) == properties:
            yield from child
