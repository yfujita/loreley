"""Office 文書の ZIP の、検査と上限つきの読み取り(arch 4.5.7)。ZIP を開くのはここだけ。

上限は定数で、環境変数にしない。値と根拠の正本は arch 4.5.7(変えるときは併せて見直す)。
定数はテストで差し替えられるよう、どのモジュールも `package.MAX_...` の形で実行時に参照する。
"""

import copy
import io
import re
import zipfile
import zlib

from loreley_indexer.documents.extraction.office.errors import (
    CorruptPackageError,
    EncryptedPackageError,
    ExpandedSizeExceededError,
)

_MIB = 1024 * 1024

MAX_ENTRIES = 10_000
MAX_TREE_PART_BYTES = 32 * _MIB  # 木に展開する 1 部品
MAX_TREE_PART_MARKUP = 4_000_000  # 同上の `<` と属性の数の合計(木のノードの数を抑える)
MAX_STREAMED_PART_BYTES = 128 * _MIB  # 逐次に読む 1 部品
MAX_SHARED_STRINGS_BYTES = 64 * _MIB  # 共有文字列は全件をメモリに持つ
MAX_DOCUMENT_TOTAL_BYTES = 64 * _MIB  # docx・pptx で読む合計
MAX_SPREADSHEET_TOTAL_BYTES = 128 * _MIB  # xlsx で読む合計
MAX_SCANNED_ELEMENTS = 5_000_000  # Excel の走査量(要素の開始の数)
# `<` から次の `<` まで(開始タグと後ろの文字)。Excel のセルの上限(32,767 文字)は、
# 文字参照で書かれても収まる。
MAX_MARKUP_SEGMENT_BYTES = 1 * _MIB
# 名前空間の宣言の値。Office の標準の名前空間は 100 バイトに満たない。
MAX_NAMESPACE_URI_BYTES = 128
MAX_PART_NAME_CHARS = 256  # 参照先を持つ部品の名前

_OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ENCRYPTED_STREAM_NAME = "EncryptedPackage".encode("utf-16-le")
_CENTRAL_DIRECTORY_SIGNATURE = b"PK\x01\x02"
_ENCRYPTED_FLAG = 0x1
_SUPPORTED_COMPRESSIONS = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
_READ_CHUNK_BYTES = 64 * 1024
# 壊れた ZIP で `zipfile` が送出する例外。広い型を含むので、`zipfile` の呼び出しだけで受ける。
_BROKEN_ZIP_ERRORS = (
    zipfile.BadZipFile,
    zlib.error,  # 圧縮データの破損
    EOFError,  # 途中で終わるデータ
    NotImplementedError,  # 対応していない版・機能を示すヘッダー
    ValueError,  # 範囲外の位置を指すヘッダー、解釈できない部品名
)

_UTF8_BOM = b"\xef\xbb\xbf"
_XML_DECLARATION_START = re.compile(rb"<\?xml\s")
_MAX_XML_DECLARATION_BYTES = 1024
_DECLARED_ENCODING = re.compile(rb"encoding\s*=\s*[\"']([^\"']*)[\"']")
# 長すぎる値を持つ名前空間の宣言。パーサーは要素・属性の名前に宣言の値を毎回付けるので、1 回の
# 宣言で「値の長さ x 要素数(属性数)」の時間とメモリがかかる。特に、1 つのタグに大量の属性があると、
# 属性の数だけの文字列を同時に持つ。値の中の文字参照は、解決後の方が短くなる。
# 先頭を固定の文字列にし、後戻りしない量指定子を使って、大きな部品でも線形の時間で調べる。
_LONG_NAMESPACE_DECLARATION = re.compile(
    rb"xmlns(?<=\sxmlns)(?::[^\s=<]*+)?\s*+=\s*+(?:\"[^\"<]{%(length)d}|'[^'<]{%(length)d})"
    % {b"length": MAX_NAMESPACE_URI_BYTES + 1}
)


class OfficePackage:
    def __init__(self, raw_content: bytes, *, max_total_bytes: int) -> None:
        self._max_total_bytes = max_total_bytes
        self._num_read_bytes = 0
        self._read_names: set[str] = set()
        self._zip = _open_zip(raw_content)
        self._entries = _checked_entries(self._zip)

    def has_part(self, name: str) -> bool:
        return name in self._entries

    def read_part(self, name: str, *, max_bytes: int) -> bytes:
        """部品の全体を読み、XML として解析してよいことを検査して返す(BOM は除く)。

        同じ部品は 1 回しか読まない。同じシート・スライドの重複参照で処理が増えることと、
        1 つの部品に 2 つの役割を持たせることを防ぐ。
        """
        entry = self._entries.get(name)
        if entry is None or name in self._read_names:
            raise CorruptPackageError
        self._read_names.add(name)
        data = self._read_bytes(entry, max_bytes)
        return _checked_xml(data)

    def _read_bytes(self, entry: zipfile.ZipInfo, max_bytes: int) -> bytes:
        # `ZipFile.open()` は宣言された大きさに達すると、続きがあってもエラーなしで終わる。
        # 1 バイト多く宣言して開き、実際に読んだ量を宣言と突き合わせる。
        # `ZipFile.read()` は宣言を超えて展開するので使わない。
        probe = copy.copy(entry)
        probe.file_size = entry.file_size + 1
        data = bytearray()
        try:
            with self._zip.open(probe) as stream:
                while chunk := stream.read(_READ_CHUNK_BYTES):
                    data += chunk
                    self._num_read_bytes += len(chunk)
                    if len(data) > max_bytes or self._num_read_bytes > self._max_total_bytes:
                        raise ExpandedSizeExceededError
        except _BROKEN_ZIP_ERRORS as error:
            raise CorruptPackageError from error
        if len(data) != entry.file_size:
            raise CorruptPackageError
        return bytes(data)


def _open_zip(raw_content: bytes) -> zipfile.ZipFile:
    if raw_content.startswith(_OLE_SIGNATURE):
        # パスワードつきの Office 文書は ZIP ではなく OLE になる。それ以外は旧形式の改名など。
        if _ENCRYPTED_STREAM_NAME in raw_content:
            raise EncryptedPackageError
        raise CorruptPackageError
    # `zipfile` は開いた時点で全項目をメモリに読むので、その前に数える。
    if raw_content.count(_CENTRAL_DIRECTORY_SIGNATURE) > MAX_ENTRIES:
        raise ExpandedSizeExceededError
    try:
        return zipfile.ZipFile(io.BytesIO(raw_content))
    except _BROKEN_ZIP_ERRORS as error:
        raise CorruptPackageError from error


def _checked_entries(archive: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    entries: dict[str, zipfile.ZipInfo] = {}
    for entry in archive.infolist():
        if entry.flag_bits & _ENCRYPTED_FLAG:
            raise EncryptedPackageError
        if entry.compress_type not in _SUPPORTED_COMPRESSIONS or entry.filename in entries:
            raise CorruptPackageError
        entries[entry.filename] = entry
    return entries


def _checked_xml(data: bytes) -> bytes:
    """パーサーに渡す前に、UTF-8 以外、DTD、大きすぎる開始タグなどを、設定に頼らず拒否する。"""
    # NUL を含むのは UTF-16・UTF-32 か壊れた部品。後の検査がバイト列の照合なので、先に拒否する。
    if b"\x00" in data:
        raise CorruptPackageError
    body = data.removeprefix(_UTF8_BOM)
    if _XML_DECLARATION_START.match(body):
        _check_declared_encoding(body)
    # 実体の宣言を使った増幅と外部の参照を防ぐ。本文中の文字は `&lt;` になるので当たらない。
    if b"<!DOCTYPE" in body:
        raise CorruptPackageError
    if _LONG_NAMESPACE_DECLARATION.search(body):
        raise CorruptPackageError
    # libxml2 の 1 つのタグの制限は、メモリを抑えない(逐次の解析では、大きすぎるタグも全部の属性を
    # 渡した後でエラーになる)。開始タグは `<` を含まないので、この範囲に収まる。
    if re.search(rb"<[^<]{%d}" % (MAX_MARKUP_SEGMENT_BYTES + 1), body):
        raise ExpandedSizeExceededError
    return body


def _check_declared_encoding(body: bytes) -> None:
    end = body.find(b"?>", 0, _MAX_XML_DECLARATION_BYTES)
    if end < 0:
        raise CorruptPackageError
    declared = _DECLARED_ENCODING.search(body, 0, end)
    if declared is not None and declared.group(1).lower() != b"utf-8":
        raise CorruptPackageError
