"""CW-U-28 の補足 4: 合計 15 MB のテキストを、チャンクの大きさを変えて(別々の <p> に)置いたとき、どの大きさから FATAL になるか。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import lxml.html
from lxml import etree
from lxml_probe import MB, doc

def run(data):
    p = lxml.html.HTMLParser(encoding="utf-8")
    r = etree.fromstring(data, p)
    hrefs = [] if r is None else r.xpath("//@href")
    fatal = [e.type_name for e in p.error_log if e.level == etree.ErrorLevels.FATAL]
    return {"after": "/after" in hrefs, "fatal": fatal}

total = 15 * MB
for size in (1_000, 4_000, 10_000, 30_000, 100_000, 300_000, 1_000_000):
    n = total // size
    d = doc((b"<p>" + b"a" * size + b"</p>") * n)
    print(f"chunk={size:>9} x {n:>6} = {len(d)/MB:5.1f}MB:", run(d))
# 同じ合計で、ASCII ではなく日本語(3 バイト)のテキスト
size = 100_000
d = doc(("<p>" + "あ" * (size // 3) + "</p>").encode() * (total // size))
print("japanese 100KB chunks, 15MB:", run(d))
