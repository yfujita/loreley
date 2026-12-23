"""CW-U-28 の補足 2: 「Buffer size limit exceeded」の対象が、1 つのテキストノードなのか、入力全体の大きさ(encoding を指定したとき)なのかを切り分ける。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import lxml.html
from lxml import etree
from lxml_probe import MB, doc

def run(data, **kw):
    p = lxml.html.HTMLParser(**kw)
    r = etree.fromstring(data, p)
    hrefs = [] if r is None else r.xpath("//@href")
    fatal = [e.type_name for e in p.error_log if e.level == etree.ErrorLevels.FATAL]
    return {"after": "/after" in hrefs, "n_links": len(hrefs), "fatal": fatal}

def links(n_bytes):
    unit = b'<a href="/p">p</a>\n'
    return unit * (n_bytes // len(unit))

print("lxml", lxml.__version__, "libxml2", etree.LIBXML_VERSION)
print("## 1. one text node, size sweep (encoding=utf-8)")
for n in (9_000_000, 9_500_000, 9_900_000, 9_990_000, 9_999_000, 9_999_900, 10_000_000):
    print(n, run(doc(b"<p>" + b"a" * n + b"</p>"), encoding="utf-8"))
print("## 2. many small elements (no big text node), total size sweep (encoding=utf-8)")
for n in (5 * MB, 9 * MB, 9_900_000, 10_000_000, 10_500_000, 12 * MB, 30 * MB):
    print(n, run(doc(links(n)), encoding="utf-8"))
print("## 3. same without encoding= (parser default)")
for n in (9_900_000, 10_500_000, 12 * MB):
    print("links", n, run(doc(links(n))))
for n in (9_900_000, 10_500_000, 12 * MB):
    print("text", n, run(doc(b"<p>" + b"a" * n + b"</p>")))
print("## 4. text node 9MB x 3 split by <br>, no encoding= / with encoding=")
d = doc((b"a" * (9 * MB) + b"<br>") * 3)
print("no enc", run(d), "enc", run(d, encoding="utf-8"))
print("## 5. text 5MB x 6 split by <br>")
d = doc((b"a" * (5 * MB) + b"<br>") * 6)
print("no enc", run(d), "enc", run(d, encoding="utf-8"))
print("## 6. whole-input size with huge_tree=True (reference)")
print(run(doc(links(30 * MB)), encoding="utf-8", huge_tree=True))
