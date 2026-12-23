"""CW-U-28 の補足 5: 根が得られない(root is None)入力の種類と、未閉じの要素の深さの実測。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import lxml.html
from lxml import etree
from lxml_probe import doc

def run(data):
    p = lxml.html.HTMLParser(encoding="utf-8")
    r = etree.fromstring(data, p)
    return {"root": None if r is None else r.tag, "after": None if r is None else "/after" in r.xpath("//@href"),
            "levels": [e.level_name for e in p.error_log][:3]}

print("## root is None になる入力")
for label, d in {
    "b''": b"", "whitespace": b" \n\t", "doctype only": b"<!DOCTYPE html>", "comment only": b"<!-- c -->", "xml prolog only": b"<?xml version='1.0'?>",
    "doctype+comment": b"<!DOCTYPE html><!-- c -->", "text only": b"hello", "text with entity only": b"a &amp; b", "'<' only": b"<", "'<!' only": b"<!",
    "NUL only": b"\x00\x00", "'<!--' unterminated only": b"<!-- x", "'</p>' only": b"</p>", "'&lt;' only": b"&lt;", "<p>x</p> fragment": b"<p>x</p>", "<a href=/after>x</a> fragment": b'<a href="/after">x</a>',
    "bytes 0xff x10": b"\xff" * 10,
}.items():
    print(f"{label!r:35} {run(d)}")

print("## 未閉じ・入れ子の要素 N 個(links の目印 /after は最後)")
for tag in (b"b", b"font", b"span", b"div", b"i", b"a", b"li", b"p", b"tr", b"option"):
    for n in (200, 300):
        d = doc(b"<" + tag + b">" * 1 if False else (b"<" + tag + b">") * n)
        print(f"unclosed <{tag.decode()}> x{n}:", run(d))
