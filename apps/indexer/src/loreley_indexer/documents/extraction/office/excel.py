"""Excel(xlsx)の抽出(arch 4.5.5・4.5.9)。

シート・共有文字列・スタイルは XML の木を作らずに逐次に読む。libxml2 の文字量の制限が効かないので、
文字をためる箇所は `_CappedText` で切る。
"""

from collections.abc import Mapping
from dataclasses import dataclass

from lxml import etree

from loreley_indexer.documents.extraction.office import package as limits
from loreley_indexer.documents.extraction.office.errors import (
    CorruptPackageError,
    ExpandedSizeExceededError,
)
from loreley_indexer.documents.extraction.office.excel_values import (
    MAX_FORMAT_CODE_CHARS,
    NumberKind,
    format_number,
    number_format_kind,
    unescape_string,
)
from loreley_indexer.documents.extraction.office.package import OfficePackage
from loreley_indexer.documents.extraction.office.xml_parts import (
    Relationship,
    ScanBudget,
    StopReading,
    names_by_tag,
    office_document_part,
    read_relationships,
    read_tree,
    relationship_id,
    stream_part,
)
from loreley_indexer.documents.extraction.results import RawText
from loreley_indexer.documents.extraction.text_lines import (
    ContentLimitReached,
    LineBuilder,
    cell_text,
)

_SPREADSHEET_NAMESPACES = (
    "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "http://purl.oclc.org/ooxml/spreadsheetml/main",
)
_S = names_by_tag(
    _SPREADSHEET_NAMESPACES,
    (
        *("workbook", "workbookPr", "sheets", "sheet"),
        *("styleSheet", "numFmt", "cellXfs", "xf"),
        *("sst", "si", "t", "rPh"),
        *("worksheet", "sheetData", "row", "c", "v", "is"),
    ),
)
_MAX_COLUMN = 16_384  # XFD
_TRUE_VALUES = frozenset({"1", "true"})


def excel_to_text(raw_content: bytes, max_content_bytes: int) -> RawText:
    package = OfficePackage(raw_content, max_total_bytes=limits.MAX_SPREADSHEET_TOTAL_BYTES)
    workbook_part = office_document_part(package)
    # 関係を先に読む。2 つの部品の木を同時に持たないようにする(戻り値は辞書だけ)
    relationships = read_relationships(package, workbook_part)
    sheets, is_date1904 = _read_workbook(package, workbook_part, relationships)
    budget = ScanBudget()
    styles = _read_styles(package, _part_of_type(package, relationships, "styles"), budget)
    shared_strings = _read_shared_strings(
        package,
        _part_of_type(package, relationships, "sharedStrings"),
        budget,
        max_content_bytes,
    )
    context = _WorkbookContext(
        styles=styles,
        shared_strings=shared_strings,
        is_date1904=is_date1904,
        builder=LineBuilder(max_content_bytes),
        max_chars=max_content_bytes,
    )
    stopped = False
    for sheet_name, sheet_part in sheets:
        context.builder.start_section()
        receiver = _SheetReceiver(context, cell_text(sheet_name))
        stopped = stream_part(
            package,
            sheet_part,
            receiver,
            root_tags=_root_tags("worksheet"),
            budget=budget,
            max_bytes=limits.MAX_STREAMED_PART_BYTES,
        )
        if stopped:
            break
        # セルの入れ物(必須の要素)がないシートを、空のシートとして成功にしない。
        if not receiver.has_sheet_data:
            raise CorruptPackageError
    return context.builder.build(stopped_early=stopped or context.has_cut_cell)


def _read_workbook(
    package: OfficePackage, part: str, relationships: Mapping[str, Relationship]
) -> tuple[list[tuple[str, str]], bool]:
    """(シートの一覧, 1904 年起点か)。木は大きくなりうるので、ここで手放す。"""
    workbook = read_tree(package, part)
    if _S.get(workbook.tag) != "workbook":
        raise CorruptPackageError
    return _worksheets(package, workbook, relationships), _is_date1904(workbook)


def _worksheets(
    package: OfficePackage,
    workbook: etree._Element,
    relationships: Mapping[str, Relationship],
) -> list[tuple[str, str]]:
    """ブックの並びの (シート名, 部品名)。グラフシートなど、セルのないシートは含めない。"""
    sheets = [
        sheet
        for sheet_list in workbook
        if _S.get(sheet_list.tag) == "sheets"
        for sheet in sheet_list
        if _S.get(sheet.tag) == "sheet"
    ]
    if not sheets:
        raise CorruptPackageError
    worksheets: list[tuple[str, str]] = []
    for sheet in sheets:
        relationship = relationships.get(relationship_id(sheet) or "")
        if relationship is None:
            raise CorruptPackageError
        if not relationship.has_type("worksheet"):
            continue
        if relationship.is_external or not package.has_part(relationship.part_name):
            raise CorruptPackageError
        worksheets.append((sheet.get("name", ""), relationship.part_name))
    return worksheets


def _is_date1904(workbook: etree._Element) -> bool:
    return any(
        child.get("date1904") in _TRUE_VALUES
        for child in workbook
        if _S.get(child.tag) == "workbookPr"
    )


def _part_of_type(
    package: OfficePackage, relationships: Mapping[str, Relationship], type_suffix: str
) -> str | None:
    """関係の種類で部品を選ぶ(ファイル名では決めない)。なければ None。"""
    for relationship in relationships.values():
        if relationship.has_type(type_suffix) and not relationship.is_external:
            part_name = relationship.part_name
            return part_name if package.has_part(part_name) else None
    return None


def _root_tags(name: str) -> frozenset[str]:
    return frozenset(f"{{{namespace}}}{name}" for namespace in _SPREADSHEET_NAMESPACES)


class _CappedText:
    """`max_chars` を超える文字数になったら、続きを捨てる。"""

    def __init__(self, max_chars: int) -> None:
        self._max_chars = max_chars
        self._pieces: list[str] = []
        self._num_chars = 0

    def append(self, text: str) -> None:
        if self.is_cut:
            return
        # 上限より 1 文字多く残すと、本文の累計が必ず上限を超える。
        kept = text[: self._max_chars + 1 - self._num_chars]
        self._pieces.append(kept)
        self._num_chars += len(kept)

    @property
    def is_cut(self) -> bool:
        return self._num_chars > self._max_chars

    def value(self) -> str:
        return "".join(self._pieces)


class _Styles:
    """セルの書式の番号(`s`)から、数値の種類を引く。"""

    def __init__(self) -> None:
        self.format_codes: dict[int, str] = {}
        self.cell_format_ids: list[int] = []
        self._kinds: dict[int, NumberKind] = {}

    def kind_of(self, style_index: str) -> NumberKind:
        index = _non_negative_int(style_index)
        if index is None or index >= len(self.cell_format_ids):
            return NumberKind.OTHER
        format_id = self.cell_format_ids[index]
        kind = self._kinds.get(format_id)
        if kind is None:
            # 書式の解析は番号ごとに 1 回だけにする(セルごとに解析すると時間がかかる)。
            kind = number_format_kind(format_id, self.format_codes.get(format_id))
            self._kinds[format_id] = kind
        return kind


def _non_negative_int(value: str) -> int | None:
    # 桁数を限るのは、巨大な数字列の変換を避けるため。
    if len(value) > 10 or not (value.isascii() and value.isdigit()):
        return None
    return int(value)


class _StylesReceiver:
    def __init__(self) -> None:
        self.styles = _Styles()
        self._is_in_cell_formats = False

    def start(self, tag: str, attrib: Mapping[str, str]) -> None:
        name = _S.get(tag)
        if name == "cellXfs":
            self._is_in_cell_formats = True
        elif name == "xf" and self._is_in_cell_formats:
            format_id = _non_negative_int(attrib.get("numFmtId", "0"))
            self.styles.cell_format_ids.append(format_id or 0)
        elif name == "numFmt":
            format_id = _non_negative_int(attrib.get("numFmtId", ""))
            if format_id is not None:
                # 長すぎる書式は「ほか」になると分かる長さだけ持つ。
                code = attrib.get("formatCode", "")[: MAX_FORMAT_CODE_CHARS + 1]
                self.styles.format_codes[format_id] = code

    def data(self, text: str) -> None:
        pass

    def end(self, tag: str) -> None:
        if _S.get(tag) == "cellXfs":
            self._is_in_cell_formats = False


def _read_styles(package: OfficePackage, part: str | None, budget: ScanBudget) -> _Styles:
    receiver = _StylesReceiver()
    if part is not None and stream_part(
        package,
        part,
        receiver,
        root_tags=_root_tags("styleSheet"),
        budget=budget,
        max_bytes=limits.MAX_STREAMED_PART_BYTES,
    ):
        # 途中までの書式では日付を数値と取り違えるので、打ち切らずに失敗にする。
        raise ExpandedSizeExceededError
    return receiver.styles


@dataclass
class _SharedStrings:
    texts: list[str]  # セルに入れる形に整えたもの
    cut_indexes: set[int]  # 長すぎて途中で切ったもの


class _SharedStringsReceiver:
    def __init__(self, max_chars: int) -> None:
        self.strings = _SharedStrings(texts=[], cut_indexes=set())
        self._max_chars = max_chars
        self._item: _CappedText | None = None
        self._is_in_text = False
        self._phonetic_depth = 0

    def start(self, tag: str, attrib: Mapping[str, str]) -> None:
        name = _S.get(tag)
        if name == "si":
            self._item = _CappedText(self._max_chars)
        elif name == "rPh":
            self._phonetic_depth += 1
        elif name == "t":
            self._is_in_text = True

    def data(self, text: str) -> None:
        if self._is_in_text and not self._phonetic_depth and self._item is not None:
            self._item.append(text)

    def end(self, tag: str) -> None:
        name = _S.get(tag)
        if name == "t":
            self._is_in_text = False
        elif name == "rPh":
            self._phonetic_depth -= 1
        elif name == "si" and self._item is not None:
            if self._item.is_cut:
                self.strings.cut_indexes.add(len(self.strings.texts))
            # 参照のたびに整えると、長い文字列の多重参照で時間がかかる。
            self.strings.texts.append(cell_text(unescape_string(self._item.value())))
            self._item = None


def _read_shared_strings(
    package: OfficePackage, part: str | None, budget: ScanBudget, max_chars: int
) -> _SharedStrings:
    receiver = _SharedStringsReceiver(max_chars)
    if part is not None and stream_part(
        package,
        part,
        receiver,
        root_tags=_root_tags("sst"),
        budget=budget,
        max_bytes=limits.MAX_SHARED_STRINGS_BYTES,
    ):
        raise ExpandedSizeExceededError
    return receiver.strings


@dataclass
class _WorkbookContext:
    """全シートで共通のもの。"""

    styles: _Styles
    shared_strings: _SharedStrings
    is_date1904: bool
    builder: LineBuilder
    max_chars: int
    has_cut_cell: bool = False  # 途中で切った文字列を出力した


class _SheetReceiver:
    """`row/c` を順に受けて、行にする。行番号と `<dimension>` は使わない。"""

    def __init__(self, context: _WorkbookContext, sheet_name: str) -> None:
        self._context = context
        self._sheet_name = sheet_name
        self._is_name_written = False
        self._is_in_row = False
        self._column = 0  # 直前のセルの列(1 始まり)
        self._cell_type: str | None = None  # None は、セルの外
        self._style_index = "0"
        self._value: _CappedText | None = None
        self._inline_text: _CappedText | None = None
        self._collecting: _CappedText | None = None
        self._is_in_inline_string = False
        self._phonetic_depth = 0
        self.has_sheet_data = False

    def start(self, tag: str, attrib: Mapping[str, str]) -> None:
        name = _S.get(tag)
        if name == "sheetData":
            self.has_sheet_data = True
        elif name == "row":
            self._is_in_row = True
            self._column = 0
        elif name == "c" and self._is_in_row:
            self._start_cell(attrib)
        elif self._cell_type is None:
            return
        elif name == "v":
            self._value = _CappedText(self._context.max_chars)
            self._collecting = self._value
        elif name == "is":
            self._is_in_inline_string = True
            self._inline_text = _CappedText(self._context.max_chars)
        elif name == "rPh":
            self._phonetic_depth += 1
        elif name == "t" and self._is_in_inline_string and not self._phonetic_depth:
            self._collecting = self._inline_text

    def data(self, text: str) -> None:
        if self._collecting is not None:
            self._collecting.append(text)

    def end(self, tag: str) -> None:
        name = _S.get(tag)
        if name in ("v", "t"):
            self._collecting = None
        elif name == "is":
            self._is_in_inline_string = False
        elif name == "rPh" and self._phonetic_depth:
            self._phonetic_depth -= 1
        elif name == "c" and self._cell_type is not None:
            self._write_cell(self._cell_text())
            self._cell_type = None
        elif name == "row":
            self._context.builder.end_row()
            self._is_in_row = False

    def _start_cell(self, attrib: Mapping[str, str]) -> None:
        column = _column_of(attrib.get("r", ""))
        # `r` がない、または今の位置以前を指すセルは、次の列に置く(文字を欠かさないため)。
        if column is None or column <= self._column:
            column = self._column + 1
        self._context.builder.add_empty_cells(column - self._column - 1)
        self._column = column
        self._cell_type = attrib.get("t", "n")
        self._style_index = attrib.get("s", "0")
        self._value = None
        self._inline_text = None
        self._collecting = None
        self._is_in_inline_string = False
        self._phonetic_depth = 0

    def _write_cell(self, text: str) -> None:
        try:
            if text and not self._is_name_written:
                # 値のないシートは、シート名も出さない。
                self._is_name_written = True
                self._context.builder.add_paragraph(self._sheet_name)
            self._context.builder.add_cell(text)
        except ContentLimitReached:
            raise StopReading from None

    def _cell_text(self) -> str:
        cell_type = self._cell_type
        if cell_type in ("inlineStr", "str", "e") and self._inline_text is not None:
            return self._string_text(self._inline_text)
        if self._value is None:
            return ""
        if cell_type == "s":
            return self._shared_text(self._value.value())
        if cell_type == "b":
            value = self._value.value()
            return ("TRUE" if value in _TRUE_VALUES else "FALSE") if value else ""
        if cell_type == "d":
            return cell_text(self._value.value().replace("T", " "))
        if cell_type == "n":
            return self._number_text(self._value)
        return self._string_text(self._value)

    def _string_text(self, collected: _CappedText) -> str:
        self._context.has_cut_cell |= collected.is_cut
        return cell_text(unescape_string(collected.value()))

    def _number_text(self, collected: _CappedText) -> str:
        self._context.has_cut_cell |= collected.is_cut
        value = collected.value()
        if not value:
            return ""
        kind = self._context.styles.kind_of(self._style_index)
        return cell_text(format_number(value, kind, is_date1904=self._context.is_date1904))

    def _shared_text(self, value: str) -> str:
        value = value.strip()
        if not value:
            return ""
        index = _non_negative_int(value)
        shared_strings = self._context.shared_strings
        if index is None or index >= len(shared_strings.texts):
            raise CorruptPackageError
        self._context.has_cut_cell |= index in shared_strings.cut_indexes
        return shared_strings.texts[index]


def _column_of(reference: str) -> int | None:
    """`r`(例 `BC12`)の列番号。列名がなければ None。XFD を超える列は破損。"""
    column = 0
    num_letters = 0
    # XFD は 3 文字。4 文字目まで見れば、超えたことが分かる。
    for char in reference[:4]:
        if not "A" <= char <= "Z":
            break
        column = column * 26 + ord(char) - ord("A") + 1
        num_letters += 1
    if num_letters == 0:
        return None
    if num_letters == 4 or column > _MAX_COLUMN:
        raise CorruptPackageError
    return column
