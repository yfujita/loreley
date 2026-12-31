"""Office 文書のテストデータ。変更履歴・ルビなど、生成ライブラリで作れない XML を手で書く。"""

import io
import zipfile
from collections.abc import Mapping, Sequence
from xml.sax.saxutils import escape, quoteattr

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

TRANSITIONAL = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
STRICT = {
    "w": "http://purl.oclc.org/ooxml/wordprocessingml/main",
    "s": "http://purl.oclc.org/ooxml/spreadsheetml/main",
    "p": "http://purl.oclc.org/ooxml/presentationml/main",
    "a": "http://purl.oclc.org/ooxml/drawingml/main",
    "r": "http://purl.oclc.org/ooxml/officeDocument/relationships",
}
_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
_M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
_PACKAGE_RELATIONSHIPS = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_DECLARATION = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'

Parts = Mapping[str, str | bytes]


def zip_bytes(parts: Parts, compression: int = zipfile.ZIP_DEFLATED) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=compression) as archive:
        for name, content in parts.items():
            archive.writestr(name, content)
    return output.getvalue()


def relationships(entries: Sequence[tuple[str, str, str]], namespace: str | None = None) -> str:
    """(Id, 役割, Target) の一覧。役割 `external:` 始まりは `TargetMode="External"` にする。"""
    base = namespace or TRANSITIONAL["r"]
    items = []
    for relationship_id, role, target in entries:
        mode = ""
        if role.startswith("external:"):
            role = role.removeprefix("external:")
            mode = ' TargetMode="External"'
        items.append(
            f"<Relationship Id={quoteattr(relationship_id)} Type={quoteattr(f'{base}/{role}')}"
            f" Target={quoteattr(target)}{mode}/>"
        )
    return (
        f'{XML_DECLARATION}<Relationships xmlns="{_PACKAGE_RELATIONSHIPS}">'
        f"{''.join(items)}</Relationships>"
    )


def _root_relationships(target: str, namespace: str) -> str:
    return relationships([("rId1", "officeDocument", target)], namespace)


# --- Word ---


def document_xml(body: str, namespaces: Mapping[str, str] = TRANSITIONAL) -> str:
    return (
        f'{XML_DECLARATION}<w:document xmlns:w="{namespaces["w"]}" xmlns:mc="{_MC}"'
        f' xmlns:m="{_M}" xmlns:r="{namespaces["r"]}"><w:body>{body}</w:body></w:document>'
    )


def docx_parts(body: str, namespaces: Mapping[str, str] = TRANSITIONAL) -> dict[str, str | bytes]:
    return {
        "_rels/.rels": _root_relationships("word/document.xml", namespaces["r"]),
        "word/document.xml": document_xml(body, namespaces),
    }


def docx(body: str, namespaces: Mapping[str, str] = TRANSITIONAL) -> bytes:
    return zip_bytes(docx_parts(body, namespaces))


def w_run(text: str) -> str:
    return f'<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def w_paragraph(text: str) -> str:
    return f"<w:p>{w_run(text)}</w:p>"


def w_cell(text: str, properties: str = "") -> str:
    return f"<w:tc><w:tcPr>{properties}</w:tcPr>{w_paragraph(text)}</w:tc>"


def w_table(rows: Sequence[Sequence[str]]) -> str:
    body = "".join(f"<w:tr>{''.join(w_cell(text) for text in row)}</w:tr>" for row in rows)
    return f"<w:tbl><w:tblPr/><w:tblGrid/>{body}</w:tbl>"


# --- PowerPoint ---


def slide_xml(shapes: str, namespaces: Mapping[str, str] = TRANSITIONAL) -> str:
    return (
        f'{XML_DECLARATION}<p:sld xmlns:p="{namespaces["p"]}" xmlns:a="{namespaces["a"]}"'
        f' xmlns:mc="{_MC}"><p:cSld><p:spTree>{shapes}</p:spTree></p:cSld></p:sld>'
    )


def p_shape(*paragraphs: str, placeholder: str | None = None) -> str:
    """`paragraphs` は `a:p` の中身(文字列なら 1 つの run)。"""
    ph = f'<p:ph type="{placeholder}"/>' if placeholder else ""
    body = "".join(
        f"<a:p>{item if item.startswith('<') else a_run(item)}</a:p>" for item in paragraphs
    )
    return (
        f"<p:sp><p:nvSpPr><p:cNvPr id='1' name='s'/><p:cNvSpPr/><p:nvPr>{ph}</p:nvPr></p:nvSpPr>"
        f"<p:spPr/><p:txBody><a:bodyPr/>{body}</p:txBody></p:sp>"
    )


def a_run(text: str) -> str:
    return f"<a:r><a:rPr/><a:t>{escape(text)}</a:t></a:r>"


def a_cell(text: str, attributes: str = "") -> str:
    return f"<a:tc {attributes}><a:txBody><a:p>{a_run(text)}</a:p></a:txBody></a:tc>"


def p_table(rows: Sequence[str]) -> str:
    """`rows` は `a:tc` を並べた文字列。"""
    body = "".join(f"<a:tr h='1'>{cells}</a:tr>" for cells in rows)
    graphic = f"<a:graphic><a:graphicData><a:tbl>{body}</a:tbl></a:graphicData></a:graphic>"
    return f"<p:graphicFrame>{graphic}</p:graphicFrame>"


def pptx_parts(
    slides: Sequence[str],
    namespaces: Mapping[str, str] = TRANSITIONAL,
    slide_order: Sequence[int] | None = None,
) -> dict[str, str | bytes]:
    """`slides` は各スライドの `spTree` の中身。`slide_order` は表示順(1 始まりのファイル番号)。"""
    order = slide_order if slide_order is not None else range(1, len(slides) + 1)
    slide_ids = "".join(
        f'<p:sldId id="{256 + position}" r:id="rId{number}"/>'
        for position, number in enumerate(order)
    )
    presentation = (
        f'{XML_DECLARATION}<p:presentation xmlns:p="{namespaces["p"]}" xmlns:r="{namespaces["r"]}">'
        f"<p:sldIdLst>{slide_ids}</p:sldIdLst></p:presentation>"
    )
    parts: dict[str, str | bytes] = {
        "_rels/.rels": _root_relationships("ppt/presentation.xml", namespaces["r"]),
        "ppt/presentation.xml": presentation,
        "ppt/_rels/presentation.xml.rels": relationships(
            [(f"rId{n}", "slide", f"slides/slide{n}.xml") for n in range(1, len(slides) + 1)],
            namespaces["r"],
        ),
    }
    for number, shapes in enumerate(slides, start=1):
        parts[f"ppt/slides/slide{number}.xml"] = slide_xml(shapes, namespaces)
    return parts


def pptx(
    slides: Sequence[str],
    namespaces: Mapping[str, str] = TRANSITIONAL,
    slide_order: Sequence[int] | None = None,
) -> bytes:
    return zip_bytes(pptx_parts(slides, namespaces, slide_order))


# --- Excel ---


def sheet_xml(rows: str, namespaces: Mapping[str, str] = TRANSITIONAL, head: str = "") -> str:
    return (
        f'{XML_DECLARATION}<worksheet xmlns="{namespaces["s"]}">{head}'
        f"<sheetData>{rows}</sheetData></worksheet>"
    )


def x_row(*cells: str) -> str:
    return f"<row>{''.join(cells)}</row>"


def x_cell(
    value: str, ref: str = "", cell_type: str | None = None, style: int | None = None
) -> str:
    """`value` は `v` の中身(`cell_type="inlineStr"` なら文字列)。"""
    attributes = f' r="{ref}"' if ref else ""
    if cell_type is not None:
        attributes += f' t="{cell_type}"'
    if style is not None:
        attributes += f' s="{style}"'
    if cell_type == "inlineStr":
        return f"<c{attributes}><is><t>{escape(value)}</t></is></c>"
    return f"<c{attributes}><v>{escape(value)}</v></c>"


def inline_cell(text: str, ref: str = "") -> str:
    return x_cell(text, ref, "inlineStr")


def shared_strings_xml(items: Sequence[str], namespaces: Mapping[str, str] = TRANSITIONAL) -> str:
    """`items` は `si` の中身(`<` 始まりでなければ 1 つの `t`)。"""
    body = "".join(
        f"<si>{item}</si>" if item.startswith("<") else f"<si><t>{escape(item)}</t></si>"
        for item in items
    )
    return f'{XML_DECLARATION}<sst xmlns="{namespaces["s"]}">{body}</sst>'


def styles_xml(
    format_ids: Sequence[int],
    custom_formats: Mapping[int, str] | None = None,
    namespaces: Mapping[str, str] = TRANSITIONAL,
) -> str:
    """`format_ids[i]` が、セルの `s="i"` の `numFmtId`。"""
    formats = "".join(
        f'<numFmt numFmtId="{number}" formatCode={quoteattr(code)}/>'
        for number, code in (custom_formats or {}).items()
    )
    xfs = "".join(f'<xf numFmtId="{number}"/>' for number in format_ids)
    return (
        f'{XML_DECLARATION}<styleSheet xmlns="{namespaces["s"]}"><numFmts>{formats}</numFmts>'
        f"<cellStyleXfs><xf numFmtId='14'/></cellStyleXfs><cellXfs>{xfs}</cellXfs></styleSheet>"
    )


def xlsx_parts(
    sheets: Sequence[tuple[str, str]],
    *,
    shared_strings: Sequence[str] | None = None,
    styles: str | None = None,
    workbook_properties: str = "",
    namespaces: Mapping[str, str] = TRANSITIONAL,
) -> dict[str, str | bytes]:
    """`sheets` は (シート名, `sheetData` の中身か `<?xml` で始まるシートの XML 全体)。"""
    sheet_elements = "".join(
        f'<sheet name={quoteattr(name)} sheetId="{number}" r:id="rId{number}"/>'
        for number, (name, _) in enumerate(sheets, start=1)
    )
    workbook = (
        f'{XML_DECLARATION}<workbook xmlns="{namespaces["s"]}" xmlns:r="{namespaces["r"]}">'
        f"{workbook_properties}<sheets>{sheet_elements}</sheets></workbook>"
    )
    entries = [
        (f"rId{number}", "worksheet", f"worksheets/sheet{number}.xml")
        for number in range(1, len(sheets) + 1)
    ]
    parts: dict[str, str | bytes] = {
        "_rels/.rels": _root_relationships("xl/workbook.xml", namespaces["r"]),
        "xl/workbook.xml": workbook,
    }
    if styles is not None:
        entries.append(("rIdStyles", "styles", "styles.xml"))
        parts["xl/styles.xml"] = styles
    if shared_strings is not None:
        entries.append(("rIdStrings", "sharedStrings", "/xl/sharedStrings.xml"))
        parts["xl/sharedStrings.xml"] = shared_strings_xml(shared_strings, namespaces)
    parts["xl/_rels/workbook.xml.rels"] = relationships(entries, namespaces["r"])
    for number, (_, rows) in enumerate(sheets, start=1):
        content = rows if rows.startswith("<?xml") else sheet_xml(rows, namespaces)
        parts[f"xl/worksheets/sheet{number}.xml"] = content
    return parts


def xlsx(sheets: Sequence[tuple[str, str]], **options: object) -> bytes:
    return zip_bytes(xlsx_parts(sheets, **options))
