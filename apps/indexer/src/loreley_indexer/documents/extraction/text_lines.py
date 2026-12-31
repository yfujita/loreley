"""Office 文書と CSV・TSV が共有する出力の部品(arch 4.5.2・4.5.9)。

本文は「行」を改行でつないだもの。段落・セルを足すたびに本文の大きさを累計し、上限を超えたら
`ContentLimitReached` を送出する。呼び出し側は読むのをやめて `build()` する。行の完成を
待たないので、長い文字列を 1 行の多数のセルが参照しても、本文は「上限 + 1 セル」までしか
大きくならない。
"""

import re
import unicodedata
from collections.abc import Iterable

from loreley_indexer.documents.extraction.normalization import normalize_text
from loreley_indexer.documents.extraction.results import RawText

# XML 1.0 は縦タブ・改ページを持てないが、CSV の欄には入りうる。`normalize_text` は
# これらを空白に替えずに除くので、前後の語がつながらないよう先に置き換える。
_CELL_BREAKS = re.compile(r"[\r\n\t\v\f]+")


def cell_text(value: str) -> str:
    """セルに入れる文字列にする(1 行にし、前後の空白を除いて正規化する)。"""
    text = _CELL_BREAKS.sub(" ", value)
    # 速くするための近道。表示できる文字だけで NFC なら、`normalize_text` が変えるのは
    # 行末の空白だけになる(全角空白などは `isprintable()` が偽なので、ここを通らない)。
    if text.isprintable() and unicodedata.is_normalized("NFC", text):
        return text.strip(" ")
    return normalize_text(text).strip(" ")


def join_cell_paragraphs(paragraphs: Iterable[str], max_content_bytes: int) -> str:
    """表のセルの中の段落を 1 つのセルの文字列にする。空の段落は除く。"""
    texts: list[str] = []
    num_chars = 0
    for paragraph in paragraphs:
        # 空の段落が大量にある細工した文書のために、空白だけのものは整える前に飛ばす。
        if not paragraph.strip():
            continue
        text = cell_text(paragraph)
        if not text:
            continue
        texts.append(text)
        num_chars += len(text)
        # 整えた後の文字数が上限を超えればバイト数も超え、`add_cell` が打ち切りを記録するので、
        # 残りは読まない。整える前の長さで打ち切ると、縮んで上限内に収まり、黙って欠ける。
        if num_chars > max_content_bytes:
            break
    return " ".join(texts)


class ContentLimitReached(Exception):
    """集めた本文が上限を超えた。残りを読まない。"""


class LineBuilder:
    def __init__(self, max_content_bytes: int) -> None:
        self._max_content_bytes = max_content_bytes
        self._num_bytes = 0  # 区切りのタブ・改行を含む、正規化後の UTF-8 のバイト数
        self._lines: list[str] = []
        self._row: list[str] = []  # 組み立て中の行。区切りのタブを含む断片
        self._num_pending_empty_cells = 0
        self._section_break_pending = False

    def start_section(self) -> None:
        """シート・スライドの始まり。中身が出たときだけ、前との間に空行を 1 つ入れる。"""
        self._section_break_pending = bool(self._lines)

    def add_paragraph(self, text: str) -> None:
        paragraph = normalize_text(text)
        if not paragraph.strip():
            return
        self._start_line()
        self._lines.append(paragraph)
        self._count(len(paragraph.encode("utf-8")))

    def add_cell(self, text: str) -> None:
        """`text` は `cell_text` を通したもの。"""
        if not text:
            self._num_pending_empty_cells += 1
            return
        # 空のセルのタブは、後ろに値があるときだけ足す(行末の空のセルは出さない)。
        num_tabs = self._num_pending_empty_cells + (1 if self._row else 0)
        self._num_pending_empty_cells = 0
        if not self._row:
            self._start_line()
        if num_tabs:
            self._row.append("\t" * num_tabs)
        self._row.append(text)
        self._count(num_tabs + len(text.encode("utf-8")))

    def add_empty_cells(self, num_cells: int) -> None:
        self._num_pending_empty_cells += num_cells

    def end_row(self) -> None:
        if self._row:
            self._lines.append("".join(self._row))
            self._row = []
        self._num_pending_empty_cells = 0

    def build(self, *, stopped_early: bool = False) -> RawText:
        """組み立て中の行はそこまでで確定する。"""
        self.end_row()
        return RawText("\n".join(self._lines), stopped_early)

    def _start_line(self) -> None:
        if not self._lines:
            return
        if self._section_break_pending:
            self._section_break_pending = False
            self._lines.append("")
            self._num_bytes += 1
        self._num_bytes += 1

    def _count(self, num_bytes: int) -> None:
        self._num_bytes += num_bytes
        if self._num_bytes > self._max_content_bytes:
            raise ContentLimitReached
