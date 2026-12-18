"""テキスト系の原本を UTF-8 に変換する(Web 設計書 9.5)。

判定ライブラリは使わず、BOM・ISO-2022-JP のエスケープ列・HTTP の宣言・HTML の meta の宣言・
既定(UTF-8 → CP932)から候補を並べ、先頭から厳密に復号する。どれでも読めなければ None で、
呼び出し側は受信したバイト列をそのまま原本にする(Indexer が `extract_failed` にする)。

変換は決定的にする(同じ入力は同じ出力。原本のハッシュが再クロールで変わらないように)。
"""

import codecs
import re
from collections.abc import Iterator

_UTF32_BOMS = (codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)
_UTF16_BOMS = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
_ISO2022_JP_ESCAPES = (b"\x1b$B", b"\x1b$@", b"\x1b(J", b"\x1b(I")

# WHATWG のラベル → Python のコーデック。表にないラベルは候補にしない。
# latin1・windows-1252 になるラベル(`iso-8859-1`・`us-ascii` など)は意図して載せない(CW-P-43)。
# サーバの既定で ISO-8859-1 を名乗る Shift_JIS のページがあり、`cp1252` はほぼ何でも復号できて
# 文字化けを通すため。
_CODECS_BY_LABEL = {
    label: codec
    for codec, labels in {
        "utf-8": (
            "utf-8",
            "utf8",
            "unicode-1-1-utf-8",
            "unicode11utf8",
            "unicode20utf8",
            "x-unicode20utf8",
        ),
        # Python の `shift_jis` は CP932 の拡張文字を復号できないので `cp932` にする。
        "cp932": (
            "shift_jis",
            "shift-jis",
            "sjis",
            "ms_kanji",
            "csshiftjis",
            "windows-31j",
            "x-sjis",
            "ms932",
        ),
        "euc_jp": ("euc-jp", "cseucpkdfmtjapanese", "x-euc-jp"),
        # `_ext` は半角カナ(`ESC ( I`)も読める。
        "iso2022_jp_ext": ("iso-2022-jp", "csiso2022jp"),
        "utf-16": ("utf-16",),
        "utf-16-le": ("utf-16le",),
        "utf-16-be": ("utf-16be",),
    }.items()
    for label in labels
}

# Indexer の `decoding.py` と同じ範囲(アプリをまたいで import できないので、両方に持つ)。
# 片方を変えたらもう片方も変える。
_PRIVATE_USE_AREA_START = "\ue000"
_PRIVATE_USE_AREA_END = "\uf8ff"

# 以下は HTML 仕様の prescan(先頭のバイト列から meta の宣言を探す手順)。
_PRESCAN_BYTES = 1024
_META_OPEN = re.compile(rb"<meta(?=[\t\n\x0c\r /])", re.IGNORECASE)
_TAG_OPEN = re.compile(rb"</?[A-Za-z][^\t\n\x0c\r >]*")
# 閉じていない引用符は末尾(`\Z`)まで値にする。タグが閉じないので、宣言として扱われない。
_ATTRIBUTE = re.compile(
    rb"""[\t\n\x0c\r /]*
    (?P<name>[^\t\n\x0c\r />][^\t\n\x0c\r />=]*)
    (?:[\t\n\x0c\r ]*=[\t\n\x0c\r ]*
        (?:"(?P<double>[^"]*)(?:"|\Z)
          |'(?P<single>[^']*)(?:'|\Z)
          |(?P<bare>[^\t\n\x0c\r >]*))
    )?""",
    re.VERBOSE,
)
_TAG_END = re.compile(rb"[\t\n\x0c\r /]*>")
_CHARSET_IN_CONTENT = re.compile(
    rb"""charset[\t\n\x0c\r ]*=[\t\n\x0c\r ]*
    (?:"(?P<double>[^"]*)"
      |'(?P<single>[^']*)'
      |(?P<bare>[^\t\n\x0c\r ;"'][^\t\n\x0c\r ;]*))""",
    re.VERBOSE,
)


def convert_to_utf8(received: bytes, *, http_charset: str | None, is_html: bool) -> bytes | None:
    """`received` を UTF-8(BOM なし)にする。復号できなければ None。

    `http_charset` は `Content-Type` の `charset` の値。meta の宣言は `is_html` のときだけ読む。
    """
    # UTF-32LE の BOM は UTF-16LE の BOM で始まる。UTF-16 として読むと、NUL 混じりの文字化けが
    # 「復号できた」ことになるので、先に外す。
    if received.startswith(_UTF32_BOMS):
        return None
    for codec in _candidate_codecs(received, http_charset=http_charset, is_html=is_html):
        text = _decode_strictly(received, codec)
        if text is not None:
            return text.encode("utf-8")
    return None


def _candidate_codecs(received: bytes, *, http_charset: str | None, is_html: bool) -> Iterator[str]:
    """試す順(重複なし)。前のほうほど確からしい根拠。"""
    candidates = (
        _codec_of_bom(received),
        # 宣言が誤っているページがあるので、エスケープ列は HTTP・meta の宣言より先に見る。
        _codec_of_iso2022_escape(received),
        None if http_charset is None else _codec_of_label(http_charset),
        _prescan_codec(received[:_PRESCAN_BYTES]) if is_html else None,
        "utf-8",
        "cp932",
    )
    return iter(dict.fromkeys(codec for codec in candidates if codec is not None))


def _codec_of_bom(received: bytes) -> str | None:
    if received.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    if received.startswith(_UTF16_BOMS):
        return "utf-16"
    return None


def _codec_of_iso2022_escape(received: bytes) -> str | None:
    if received.isascii() and any(escape in received for escape in _ISO2022_JP_ESCAPES):
        return "iso2022_jp_ext"
    return None


def _codec_of_label(label: str) -> str | None:
    return _CODECS_BY_LABEL.get(label.strip().lower())


def _decode_strictly(received: bytes, codec: str) -> str | None:
    try:
        text = received.decode(codec)
    except UnicodeDecodeError:
        return None
    # CP932 の私用領域は文字化けの典型(EUC-JP などの偶然の復号)。UTF-8 にして送ると、
    # Indexer の同じガードをすり抜ける。
    if codec == "cp932" and _contains_private_use_char(text):
        return None
    return text


def _contains_private_use_char(text: str) -> bool:
    return any(_PRIVATE_USE_AREA_START <= char <= _PRIVATE_USE_AREA_END for char in text)


def _prescan_codec(head: bytes) -> str | None:
    """コメントや他のタグの属性値の中の `<meta` は拾わない。"""
    position = head.find(b"<")
    while position >= 0:
        if head.startswith(b"<!--", position):
            end = head.find(b"-->", position + 2)
            if end < 0:
                return None
            position = end + len(b"-->")
        elif tag := _META_OPEN.match(head, position) or _TAG_OPEN.match(head, position):
            attributes: dict[bytes, bytes] = {}
            position = tag.end()
            while attribute := _ATTRIBUTE.match(head, position):
                value = attribute["double"] or attribute["single"] or attribute["bare"] or b""
                attributes.setdefault(attribute["name"].lower(), value.lower())
                position = attribute.end()
            tag_end = _TAG_END.match(head, position)
            if tag_end is None:  # 読む範囲がタグの途中で終わった
                return None
            position = tag_end.end()
            if tag.re is _META_OPEN and (codec := _codec_declared_by_meta(attributes)):
                return codec
        elif head.startswith((b"<!", b"</", b"<?"), position):
            end = head.find(b">", position + 2)
            if end < 0:
                return None
            position = end + 1
        else:
            position += 1
        position = head.find(b"<", position)
    return None


def _codec_declared_by_meta(attributes: dict[bytes, bytes]) -> str | None:
    label = attributes.get(b"charset")
    if label is None:
        if attributes.get(b"http-equiv") != b"content-type":
            return None
        declaration = _CHARSET_IN_CONTENT.search(attributes.get(b"content", b""))
        if declaration is None:
            return None
        label = declaration["double"] or declaration["single"] or declaration["bare"] or b""
    codec = _codec_of_label(label.decode("latin-1"))
    # ASCII として読めた meta が UTF-16 を名乗るのは矛盾なので、UTF-8 とみなす(HTML 仕様)。
    if codec is not None and codec.startswith("utf-16"):
        return "utf-8"
    return codec
