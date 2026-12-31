"""部品の XML の読み方(arch 4.5.5・4.5.7)。Office の範囲で lxml のパーサーを作るのはここだけ。

- 木にする読み方(`read_tree`): docx・pptx の部品、関係の部品、Excel のブック。
- 逐次の読み方(`stream_part`): Excel のスタイル・共有文字列・シート。XML の木を作らないので
  メモリは増えないが、libxml2 の深さと文字量の制限は効かない。文字をためる受け取り側は、
  自分で長さを切ること。
"""

import posixpath
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import Protocol

from lxml import etree

from loreley_indexer.documents.extraction.office import package as limits
from loreley_indexer.documents.extraction.office.errors import (
    CorruptPackageError,
    ExpandedSizeExceededError,
)
from loreley_indexer.documents.extraction.office.package import OfficePackage

RELATIONSHIP_ID_NAMESPACES = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "http://purl.oclc.org/ooxml/officeDocument/relationships",
)
MARKUP_COMPATIBILITY_NAMESPACES = ("http://schemas.openxmlformats.org/markup-compatibility/2006",)

_RELATIONSHIP_TAG = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
_FEED_CHUNK_BYTES = 64 * 1024
# 属性の値の始まり。XML の属性は必ずこの形なので、数は属性の数以上になる。
_ATTRIBUTE_VALUE_START = re.compile(rb"=[ \t\r\n]*+[\"']")


def names_by_tag(namespaces: tuple[str, ...], local_names: tuple[str, ...]) -> Mapping[str, str]:
    """`{名前空間}名前` → 名前。通常と Strict の名前空間を同じに扱うための表。"""
    return {f"{{{namespace}}}{name}": name for namespace in namespaces for name in local_names}


_MARKUP_COMPATIBILITY_NAMES = names_by_tag(
    MARKUP_COMPATIBILITY_NAMESPACES, ("AlternateContent", "Choice", "Fallback")
)


def alternate_content_branch(element: etree._Element) -> etree._Element | None:
    """`element` が `mc:AlternateContent` なら、読む側の子を返す。違えば `element` のまま返す。

    最初の `Choice`、なければ `Fallback`(同じ内容の重複を避けるため)。どちらもなければ None。
    """
    if _MARKUP_COMPATIBILITY_NAMES.get(element.tag) != "AlternateContent":
        return element
    for wanted in ("Choice", "Fallback"):
        for child in element:
            if _MARKUP_COMPATIBILITY_NAMES.get(child.tag) == wanted:
                return child
    return None


@dataclass(frozen=True)
class Relationship:
    type: str
    target: str  # 書かれたままの値
    is_external: bool
    source_directory: str

    @cached_property
    def part_name(self) -> str:
        """参照先の部品名(外部でない関係だけで使う)。根の外に出るものは破損。

        使わない関係が根の外を指すだけで文書全体を失敗にしないよう、使うときに解決する。
        同じ関係を何度も参照されても、解決は 1 回だけにする。
        """
        return _resolve_target(self.source_directory, self.target)

    def has_type(self, suffix: str) -> bool:
        # 通常と Strict で URI の前半が違うので、末尾の役割名で判定する。
        return self.type.endswith(f"/{suffix}")


def relationship_id(element: etree._Element) -> str | None:
    for namespace in RELATIONSHIP_ID_NAMESPACES:
        value = element.get(f"{{{namespace}}}id")
        if value is not None:
            return value
    return None


def read_tree(package: OfficePackage, name: str) -> etree._Element:
    data = package.read_part(name, max_bytes=limits.MAX_TREE_PART_BYTES)
    # 木のメモリはノードの数で決まる。大きさの上限内でも、空の要素や属性だけで大きくできる。
    if _num_markup_items(data) > limits.MAX_TREE_PART_MARKUP:
        raise ExpandedSizeExceededError
    try:
        return etree.fromstring(data, _new_parser())
    except etree.XMLSyntaxError as error:
        raise CorruptPackageError from error


def _num_markup_items(data: bytes) -> int:
    """`<` と属性の数の合計。要素と文字のノードと、属性のノードの数の上限になる。"""
    return data.count(b"<") + sum(1 for _ in _ATTRIBUTE_VALUE_START.finditer(data))


def read_relationships(package: OfficePackage, source_part: str) -> dict[str, Relationship]:
    """`source_part`("" は ZIP の根)の関係。"""
    # 参照先の解決は参照元の名前の長さだけ時間がかかるので、長い名前は受け付けない。
    if len(source_part) > limits.MAX_PART_NAME_CHARS:
        raise CorruptPackageError
    directory, file_name = posixpath.split(source_part)
    rels_part = posixpath.join(directory, "_rels", f"{file_name}.rels")
    if not package.has_part(rels_part):
        return {}
    relationships: dict[str, Relationship] = {}
    for element in read_tree(package, rels_part).iterfind(_RELATIONSHIP_TAG):
        relationships[element.get("Id", "")] = Relationship(
            type=element.get("Type", ""),
            target=element.get("Target", ""),
            is_external=element.get("TargetMode") == "External",
            source_directory=directory,
        )
    return relationships


def office_document_part(package: OfficePackage) -> str:
    """本文の部品(Word の文書、Excel のブック、PowerPoint のプレゼンテーション)の名前。"""
    for relationship in read_relationships(package, "").values():
        if relationship.has_type("officeDocument") and not relationship.is_external:
            return relationship.part_name
    raise CorruptPackageError


class StopReading(Exception):
    """受け取り側が、部品の読み取りを途中で打ち切る。`stream_part` が受け止める。"""


class PartReceiver(Protocol):
    def start(self, tag: str, attrib: Mapping[str, str]) -> None: ...

    def data(self, text: str) -> None: ...

    def end(self, tag: str) -> None: ...


class ScanBudget:
    """逐次に読む部品全体で数える、要素の開始の数の上限。"""

    def __init__(self) -> None:
        self._num_remaining = limits.MAX_SCANNED_ELEMENTS

    def consume(self) -> None:
        if self._num_remaining == 0:
            raise StopReading
        self._num_remaining -= 1


class _CountingTarget:
    def __init__(self, receiver: PartReceiver, budget: ScanBudget, root_tags: frozenset[str]):
        self._budget = budget
        self._root_tags = root_tags
        self._is_root_checked = False
        self._receiver = receiver
        self.data = receiver.data
        self.end = receiver.end

    def start(self, tag: str, attrib: Mapping[str, str]) -> None:
        self._budget.consume()
        if not self._is_root_checked:
            if tag not in self._root_tags:
                raise CorruptPackageError
            self._is_root_checked = True
        self._receiver.start(tag, attrib)

    def close(self) -> None:
        pass


def stream_part(
    package: OfficePackage,
    name: str,
    receiver: PartReceiver,
    *,
    root_tags: frozenset[str],
    budget: ScanBudget,
    max_bytes: int,
) -> bool:
    """部品を `receiver` に通知しながら読む。途中で止めたら True。

    止めるのは、`receiver` が `StopReading` を送出したときと、走査量の上限に達したとき。
    止めた場合、その後ろの XML は検証しない。
    """
    data = package.read_part(name, max_bytes=max_bytes)
    parser = _new_parser(target=_CountingTarget(receiver, budget, root_tags))
    try:
        for offset in range(0, len(data), _FEED_CHUNK_BYTES):
            parser.feed(data[offset : offset + _FEED_CHUNK_BYTES])
        parser.close()
    except StopReading:
        return True
    except etree.XMLSyntaxError as error:
        raise CorruptPackageError from error
    return False


def _new_parser(target: object | None = None) -> etree.XMLParser:
    # `encoding` を固定し、検査したバイト列と解析の結果がずれないようにする。
    return etree.XMLParser(
        target=target,
        encoding="utf-8",
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        huge_tree=False,
        remove_comments=True,
        remove_pis=True,
    )


def _resolve_target(source_directory: str, target: str) -> str:
    """参照元からの相対パス(`/` 始まりは根から)を部品名にする。根の外に出るものは破損。"""
    base = "" if target.startswith("/") else source_directory
    resolved = posixpath.normpath(posixpath.join(base, target.lstrip("/")))
    if resolved == ".." or resolved.startswith("../"):
        raise CorruptPackageError
    return resolved
