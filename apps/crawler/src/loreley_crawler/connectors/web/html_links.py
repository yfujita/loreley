"""HTML から、リンク・`base`・meta refresh・meta robots・`title` を取り出す(Web 設計書 6.1・6.3)。

値は文書に書かれたままを返し、相対 URL の解決・正規化・範囲の判定は呼び出し側が行う。
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

import lxml.html
from lxml import etree

_ELEMENT_TAGS = ("a", "area", "frame", "iframe", "link", "meta", "base", "title")
_LINK_ATTRIBUTES = {"a": "href", "area": "href", "frame": "src", "iframe": "src"}
_FOLLOWED_LINK_RELATIONS = frozenset({"next", "prev", "alternate"})
# `loreley-crawler` は、この Crawler だけに宛てた指定(製品トークン)。
_ROBOTS_META_NAMES = frozenset({"robots", "loreley-crawler"})
_FOLLOWED_SCHEMES = frozenset({"http", "https"})
_SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")
_C0_CONTROLS_AND_SPACE = "".join(map(chr, range(0x21)))
_IGNORED_IN_URL = str.maketrans("", "", "\t\n\r")
# 省略できる部分を空白以外の文字で始め、長い空白で後戻りが繰り返されないようにする。
_REFRESH_URL_PREFIX = re.compile(
    r"[\t\n\f\r ]*(?:[0-9.]+[\t\n\f\r ]*)?(?:[;,][\t\n\f\r ]*)?url[\t\n\f\r ]*=[\t\n\f\r ]*",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RobotsDirectives:
    noindex: bool = False
    nofollow: bool = False

    def __or__(self, other: "RobotsDirectives") -> "RobotsDirectives":
        """指定が複数あるときは、制限をすべて合わせる。"""
        return RobotsDirectives(self.noindex or other.noindex, self.nofollow or other.nofollow)


@dataclass(frozen=True)
class HtmlPage:
    """HTML 1 ページから取り出した値。

    - `title`: 最初の `<title>`。連続する空白は 1 つにして前後を除く。なければ・空なら None
    - `links`: 辿る候補の参照(属性の値のまま。文書の出現順で、重複を含む)。`http`・`https`
      以外のスキームを持つものは除く。相対参照の基準は `base_href`
    - `base_href`: 最初の `<base href>` の値
    - `robots`: `<meta name="robots">` の指定(従うかは呼び出し側が決める)
    - `parse_failed`: 解析が途中で打ち切られた。True のとき、他の値は文書の一部だけを表す
    """

    title: str | None
    links: tuple[str, ...]
    base_href: str | None
    robots: RobotsDirectives
    parse_failed: bool


def parse_robots_directives(value: str) -> RobotsDirectives:
    """カンマ区切りの指定(`noindex, nofollow`)を読む。知らない指定は無視する。"""
    tokens = {token.strip().lower() for token in value.split(",")}
    return RobotsDirectives(
        noindex=bool(tokens & {"noindex", "none"}),
        nofollow=bool(tokens & {"nofollow", "none"}),
    )


def parse_html(utf8_content: bytes) -> HtmlPage:
    """`utf8_content` は UTF-8 のバイト列(meta の古い `charset` の宣言より、こちらを優先する)。"""
    parser = lxml.html.HTMLParser(encoding="utf-8", huge_tree=False)
    # 要素が 1 つもない入力(空、コメントだけなど)は None。失敗ではなく、リンクのないページ。
    root = etree.fromstring(utf8_content, parser)
    # 巨大なテキストや深い入れ子で解析が打ち切られると、FATAL が記録され、木は途中までになる。
    # ERROR は、閉じタグの欠落のような通常の壊れた HTML でも出るので、失敗にしない。
    parse_failed = any(entry.level == etree.ErrorLevels.FATAL for entry in parser.error_log)

    title: str | None = None
    links: list[str] = []
    base_href: str | None = None
    robots = RobotsDirectives()
    for element in [] if root is None else _elements_of_document(root):
        link = None
        if element.tag in _LINK_ATTRIBUTES:
            link = element.get(_LINK_ATTRIBUTES[element.tag])
        elif element.tag == "link":
            relations = set(element.get("rel", "").lower().split())
            if relations & _FOLLOWED_LINK_RELATIONS:
                link = element.get("href")
        elif element.tag == "meta":
            if element.get("http-equiv", "").strip().lower() == "refresh":
                link = _refresh_url(element.get("content", ""))
            if element.get("name", "").strip().lower() in _ROBOTS_META_NAMES:
                robots |= parse_robots_directives(element.get("content", ""))
        elif element.tag == "base":
            if base_href is None:
                base_href = element.get("href")
        elif title is None:
            title = "".join(element.itertext())
        if link is not None and _has_followable_scheme(link):
            links.append(link)

    collapsed_title = " ".join((title or "").split())
    return HtmlPage(collapsed_title or None, tuple(links), base_href, robots, parse_failed)


def _elements_of_document(root: etree._Element) -> Iterator[etree._Element]:
    """取り出す対象の要素を、文書の順に返す。

    libxml2 は `</html>` より後の内容を根の兄弟の木に置くことがある。根の下だけを見ると、
    エラーの記録もなくリンクが失われる。XPath の和集合(`//a|//link|…`)は要素数の 2 乗の時間が
    かかるので使わない。
    """
    for top in (root, *root.itersiblings()):
        yield from top.iter(*_ELEMENT_TAGS)


def _refresh_url(content: str) -> str | None:
    """`5; url=/next`・`0;URL='next.html'` の URL の部分。"""
    prefix = _REFRESH_URL_PREFIX.match(content)
    if prefix is None:
        return None
    rest = content[prefix.end() :]
    if rest.startswith(("'", '"')):
        return rest[1:].partition(rest[0])[0] or None
    return rest.rstrip() or None


def _has_followable_scheme(reference: str) -> bool:
    """相対参照か、`http`・`https` の URL(`javascript:`・`mailto:` などは辿らない)。"""
    # ブラウザは、前後の制御文字・空白と、途中のタブ・改行を除いて読む。
    readable = reference.translate(_IGNORED_IN_URL).lstrip(_C0_CONTROLS_AND_SPACE)
    scheme = _SCHEME.match(readable)
    return scheme is None or scheme[1].lower() in _FOLLOWED_SCHEMES
