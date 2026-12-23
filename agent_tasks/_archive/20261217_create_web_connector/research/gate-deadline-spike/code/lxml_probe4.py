"""CW-U-28 の補足 3: 打ち切りの対象が「1 つのテキストノード」か「同じ親の下のテキストの合計」か「文書全体のテキストの合計」かを切り分ける。"""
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

T = b"a" * 1000
cases = {
    "A same parent(body): 20000 x (1KB text + <br>) = 20MB": doc((T + b"<br>") * 20000),
    "B different parents: 20000 x <p>1KB</p> = 20MB": doc((b"<p>" + T + b"</p>") * 20000),
    "C same parent(body): 5 x (1MB text + <br>) = 5MB": doc((b"a" * MB + b"<br>") * 5),
    "D same parent(body): 9 x (1MB text + <br>) = 9MB": doc((b"a" * MB + b"<br>") * 9),
    "E same parent(body): 11 x (1MB text + <br>) = 11MB": doc((b"a" * MB + b"<br>") * 11),
    "F 20 x <div>(1MB text)</div> (different parents, 20MB)": doc((b"<div>" + b"a" * MB + b"</div>") * 20),
    "G 11 x <div>(1MB text)</div> (different parents, 11MB)": doc((b"<div>" + b"a" * MB + b"</div>") * 11),
    "H 3 x <p>(9MB text)</p> (different parents, 27MB)": doc((b"<p>" + b"a" * 9 * MB + b"</p>") * 3),
    "I 2 x <p>(6MB text)</p> (different parents, 12MB)": doc((b"<p>" + b"a" * 6 * MB + b"</p>") * 2),
    "J 2 x <p>(9MB text)</p> (different parents, 18MB)": doc((b"<p>" + b"a" * 9 * MB + b"</p>") * 2),
    "K 1 x <p>(9MB text)</p> + 2000 x <p>1KB</p>": doc(b"<p>" + b"a" * 9 * MB + b"</p>" + (b"<p>" + T + b"</p>") * 2000),
    "L 20MB of whitespace between tags (<p>x</p> + 1KB whitespace) x 20000": doc((b"<p>x</p>" + b" " * 1000) * 20000),
}
for k, d in cases.items():
    print(f"{len(d):>9} B  {k}: {run(d)}")
