"""CW-U-28: lxml の HTML パーサ(huge_tree 無効)で、解析の打ち切りをエラーログから検知できるか。

呼び出し方は設計書 6.1 / 7.5 のとおり: UTF-8 のバイト列と encoding="utf-8" を指定したパーサ(lxml.html.HTMLParser(encoding="utf-8", huge_tree=False))。
正解の判定: 文書の先頭と末尾に目印のリンク(/first, /after)を置き、末尾の目印が木に残らなければ「打ち切られた」。
"""
import json
import sys
import time
from collections import Counter

import lxml
import lxml.html
from lxml import etree

MB = 1_000_000


def doc(middle: bytes, head: bytes = b"<html><head><title>t</title></head><body>", tail: bytes = b"</body></html>") -> bytes:
    return head + b'<a href="/first">f</a>' + middle + b'<a href="/after">a</a>' + tail


def make_parser(huge_tree=False):
    return lxml.html.HTMLParser(encoding="utf-8", huge_tree=huge_tree)


def parse(data: bytes, huge_tree=False):
    parser = make_parser(huge_tree)
    root, exc = None, None
    try:
        root = etree.fromstring(data, parser)
    except etree.XMLSyntaxError as e:
        exc = f"XMLSyntaxError: {e}"
    entries = [
        {"level": e.level_name, "domain": e.domain_name, "type": e.type_name, "code": e.type, "msg": e.message.strip()[:90], "line": e.line}
        for e in parser.error_log
    ]
    hrefs = [] if root is None else [h for h in root.xpath("//@href | //@src")]
    return root, exc, entries, hrefs


def detect(entries, root):
    """候補の検知条件(あとで実測に基づいて 1 つに絞る)。"""
    return {
        "root_none": root is None,
        "any_fatal": any(e["level"] == "FATAL" for e in entries),
        "resource_limit": any(e["type"] == "ERR_RESOURCE_LIMIT" for e in entries),
    }


# ---------- 打ち切りのケース(huge_tree を有効にしない既定の上限に当たるもの。実測で確かめる) ----------
def truncating_cases():
    c = {}
    c["text_10.0M+1_in_p"] = doc(b"<p>" + b"a" * (10 * MB + 1) + b"</p>")
    c["text_11M_in_p"] = doc(b"<p>" + b"a" * (11 * MB) + b"</p>")
    c["text_11M_body_direct"] = doc(b"b" * (11 * MB))
    c["text_30M_in_p"] = doc(b"<p>" + b"a" * (30 * MB) + b"</p>")
    c["text_11M_with_entities"] = doc(b"<p>" + b"a&amp;" * (2 * MB) + b"</p>")
    c["text_11M_in_script"] = doc(b"<script>" + b"a" * (11 * MB) + b"</script>")
    c["text_11M_in_style"] = doc(b"<style>" + b"a" * (11 * MB) + b"</style>")
    c["text_11M_in_textarea"] = doc(b"<textarea>" + b"a" * (11 * MB) + b"</textarea>")
    c["text_11M_in_title"] = doc(b"<title>" + b"a" * (11 * MB) + b"</title>")
    c["comment_11M"] = doc(b"<!--" + b"a" * (11 * MB) + b"-->")
    c["attr_value_11M"] = doc(b'<a title="' + b"a" * (11 * MB) + b'" href="/x">x</a>')
    c["tagname_60000"] = doc(b"<" + b"x" * 60000 + b">z</" + b"x" * 60000 + b">")
    c["attrname_60000"] = doc(b"<div " + b"x" * 60000 + b'="1">z</div>')
    for n in (255, 256, 257, 300, 1000, 20000):
        c[f"depth_div_closed_{n}"] = doc(b"<div>" * n + b"x" + b"</div>" * n)
    c["depth_div_unclosed_1000"] = doc(b"<div>" * 1000 + b"x")
    c["depth_span_closed_1000"] = doc(b"<span>" * 1000 + b"x" + b"</span>" * 1000)
    c["depth_b_closed_1000"] = doc(b"<b>" * 1000 + b"x" + b"</b>" * 1000)
    c["depth_table_closed_500"] = doc(b"<table><tr><td>" * 500 + b"x" + b"</td></tr></table>" * 500)
    c["depth_ul_li_1000"] = doc(b"<ul><li>" * 1000 + b"x" + b"</li></ul>" * 1000)
    c["depth_div_unclosed_100000"] = doc(b"<div>" * 100000 + b"x")
    c["text_11M_after_deep_ok"] = doc(b"<div>" * 100 + b"<p>" + b"a" * (11 * MB) + b"</p>" + b"</div>" * 100)
    return c


# ---------- 通常の壊れた HTML(失敗にしてはいけない) ----------
def normal_broken_cases():
    c = {}
    c["unclosed_tags"] = doc(b"<div><p>text<div><span>x")
    c["misnested_inline"] = doc(b"<b><i>text</b></i>")
    c["stray_close_tags"] = doc(b"</div></p></span>text</b>")
    c["unquoted_attr"] = doc(b"<a href=foo/bar class=x>link</a>")
    c["unclosed_attr_quote_inside_tag"] = doc(b"<a href='/x>y</a>")  # 引用符が閉じない(以降が属性値になる。ブラウザも同様)
    c["duplicate_attrs"] = doc(b'<a href="/1" href="/2">dup</a>')
    c["unknown_tags"] = doc(b"<foo>x</foo><custom-element a=1>y</custom-element><o:p>z</o:p>")
    c["nested_a"] = doc(b'<a href="/1"><a href="/2">x</a></a>')
    c["p_in_p"] = doc(b"<p>a<p>b<p>c")
    c["table_garbage"] = doc(b"<table><div>x</div><tr><td>y</table>")
    c["bad_charrefs"] = doc(b"&#xZZ; &#0; &#99999999; &notanentity; &amp &lt &#x110000; &#xD800;")
    c["lt_in_text"] = doc(b"a < b && c > d <3 <>")
    c["malformed_doctype"] = b'<!DOCTYPE html PUBLIC "-//W3C//DTD" garbage><html><body><a href="/first">f</a><a href="/after">a</a></body></html>'
    c["xml_prolog"] = b'<?xml version="1.0" encoding="utf-8"?><html><body><a href="/first">f</a><a href="/after">a</a></body></html>'
    c["php_pi"] = doc(b"<?php echo 1; ?>")
    c["cdata_in_html"] = doc(b"<![CDATA[ x ]]>")
    c["uppercase_tags"] = doc(b"<DIV><A HREF='/up'>U</A></DIV>")
    c["multiple_html_body"] = b'<html><html><body><a href="/first">f</a></body><body><a href="/after">a</a></body></html>'
    c["frameset"] = b'<html><frameset><frame src="/first"></frameset><body><a href="/after">a</a></body></html>'
    c["control_chars"] = doc(b"a\x01\x02\x08\x0b\x1f b")
    c["nul_byte_mid"] = doc(b"a\x00b")
    c["bom_prefix"] = b"\xef\xbb\xbf" + doc(b"x")
    c["invalid_utf8_bytes"] = doc(b"\xff\xfe\xc3\x28 bad \xe3\x81")
    c["text_9.9M"] = doc(b"<p>" + b"a" * (99 * MB // 10) + b"</p>")
    c["depth_div_closed_200"] = doc(b"<div>" * 200 + b"x" + b"</div>" * 200)
    c["depth_div_closed_250"] = doc(b"<div>" * 250 + b"x" + b"</div>" * 250)
    c["many_attrs_5000"] = doc(b"<div " + b" ".join(b'a%d="1"' % i for i in range(5000)) + b">x</div>")
    c["many_links_200000"] = doc(b"".join(b'<a href="/p%d">p</a>' % i for i in range(200000)))
    c["long_line_5M"] = doc(b"<p>" + b"word " * MB + b"</p>")
    c["text_only_no_tags"] = b"hello world, this is plain text"
    c["only_doctype"] = b"<!DOCTYPE html>"
    c["only_html_open"] = b"<html>"
    c["only_comment"] = b"<!-- just a comment -->"
    return c


# ---------- 根が得られない・ブラウザでも以降が読めないケース(分類のため別枠) ----------
def edge_cases():
    c = {}
    c["empty_bytes"] = b""
    c["whitespace_only"] = b"   \n\t  "
    c["nul_only_100"] = b"\x00" * 100
    c["binary_garbage_pdf_like"] = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< /Type /Catalog >>\nendobj\n" + bytes(range(256)) * 50
    c["binary_random_bytes"] = bytes((i * 131 + 7) % 256 for i in range(5000))
    c["unterminated_comment"] = doc(b"<!-- never closed ")  # ブラウザでも以降はコメントになる(意味上の打ち切り)
    c["unterminated_script"] = doc(b"<script>var x = 1; ")  # 同上
    c["unterminated_attr_quote_swallow"] = doc(b'<a href="/x>y</a>')  # 同上
    c["unterminated_tag_at_eof"] = b'<html><body><a href="/first">f</a><a href="/aft'
    return c


def verdict_complete(hrefs):
    return "/first" in hrefs and "/after" in hrefs


def run(groups):
    rows = []
    for gname, cases in groups:
        for name, data in cases.items():
            t0 = time.monotonic()
            root, exc, entries, hrefs = parse(data)
            dt = time.monotonic() - t0
            _, _, _, hrefs_huge = parse(data, huge_tree=True) if len(data) < 40 * MB else (None, None, None, [])
            has_markers = b"/after" in data  # 目印がもともと入力にないケース(テキストだけ・doctype だけ等)は正解の判定の対象外
            is_trunc = (not verdict_complete(hrefs)) if has_markers else None
            rows.append({
                "group": gname, "case": name, "size": len(data), "secs": round(dt, 2),
                "root": None if root is None else root.tag, "exc": exc,
                "hrefs_found": len(hrefs), "after_marker_found": "/after" in hrefs, "first_marker_found": "/first" in hrefs,
                "after_marker_found_with_huge_tree": "/after" in hrefs_huge,
                "truncated": is_trunc, "n_errors": len(entries),
                "levels": dict(Counter(e["level"] for e in entries)),
                "types": dict(Counter(e["type"] for e in entries)),
                "detect": detect(entries, root),
                "fatal_msgs": sorted({e["msg"] for e in entries if e["level"] == "FATAL"})[:3],
                "first_errors": entries[:3],
            })
    return rows


if __name__ == "__main__":
    print("lxml", lxml.__version__, "libxml2", etree.LIBXML_VERSION, "compiled", etree.LIBXML_COMPILED_VERSION)
    only = sys.argv[1] if len(sys.argv) > 1 else None
    groups = [("TRUNC", truncating_cases()), ("NORMAL", normal_broken_cases()), ("EDGE", edge_cases())]
    if only:
        groups = [g for g in groups if g[0] == only]
    for r in run(groups):
        print(json.dumps(r, ensure_ascii=False, default=str), flush=True)
