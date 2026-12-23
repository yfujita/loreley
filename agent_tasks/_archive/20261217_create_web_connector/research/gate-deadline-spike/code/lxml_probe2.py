"""CW-U-28 の補足: 追加の上限ケース、境界値、API の経路、パーサの再利用、ランダムな壊れた HTML による誤検知の確認。"""
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lxml
import lxml.html
from lxml import etree

from lxml_probe import MB, doc, make_parser

FATAL = etree.ErrorLevels.FATAL


def is_failed(parser, root) -> bool:
    """候補の検知条件: パーサのエラーログに FATAL 水準の項目がある、または根が得られない。"""
    return root is None or any(e.level == FATAL for e in parser.error_log)


def parse(data):
    parser = make_parser()
    root = etree.fromstring(data, parser)
    return parser, root


print("lxml", lxml.__version__, "libxml2", etree.LIBXML_VERSION)
print("ErrorLevels.FATAL =", int(etree.ErrorLevels.FATAL), "ERROR =", int(etree.ErrorLevels.ERROR), "WARNING =", int(etree.ErrorLevels.WARNING))
print("ErrorTypes.ERR_RESOURCE_LIMIT =", int(etree.ErrorTypes.ERR_RESOURCE_LIMIT))

# 1. 追加の上限ケース
print("\n## extra limit cases (marker /after lost? FATAL detected?)")
extra = {
    "doctype_11M": doc(b"", head=b"<!DOCTYPE " + b"a" * (11 * MB) + b"><html><body>"),
    "pi_11M": doc(b"<?" + b"a" * (11 * MB) + b">"),
    "cdata_bogus_comment_11M": doc(b"<![CDATA[" + b"a" * (11 * MB) + b"]]>"),
    "unquoted_attr_value_11M": doc(b"<a title=" + b"a" * (11 * MB) + b' href="/x">x</a>'),
    "whitespace_text_11M": doc(b"<p>" + b" " * (11 * MB) + b"</p>"),
    "whitespace_body_direct_11M": doc(b"\n" * (11 * MB)),
    "utf8_3byte_text_11M": doc(("<p>" + "あ" * (11 * MB // 3 + 1) + "</p>").encode("utf-8")),
    "entity_name_11M": doc(b"&" + b"a" * (11 * MB) + b";"),
    "text_exactly_10_000_000": doc(b"<p>" + b"a" * 10_000_000 + b"</p>"),
    "text_9_999_999": doc(b"<p>" + b"a" * 9_999_999 + b"</p>"),
    "many_10MB_text_nodes_split_by_br_total_30M": doc((b"a" * (9 * MB) + b"<br>") * 3),
}
for name, data in extra.items():
    parser, root = parse(data)
    hrefs = [] if root is None else root.xpath("//@href")
    ents = [(str(e.level_name), e.type_name, e.message.strip()[:60]) for e in parser.error_log]
    print(f"{name}: after_marker_found={'/after' in hrefs} failed_by_rule={is_failed(parser, root)} log={ents[:2]}")

# 2. API の経路(同じエラーログが得られるか。根がないときの挙動)
print("\n## API variants on a 11MB text doc and on empty input")
big = doc(b"<p>" + b"a" * (11 * MB) + b"</p>")
p1 = make_parser(); r1 = etree.fromstring(big, p1)
p2 = make_parser(); r2 = lxml.html.document_fromstring(big, parser=p2)
p3 = make_parser(); r3 = etree.HTML(big, p3)
p4 = make_parser(); r4 = lxml.html.fromstring(big, parser=p4)
for label, p in (("etree.fromstring", p1), ("html.document_fromstring", p2), ("etree.HTML", p3), ("html.fromstring", p4)):
    print(label, [(e.level_name, e.type_name) for e in p.error_log])
for label, fn in (("etree.fromstring(b'')", lambda: etree.fromstring(b"", make_parser())),
                  ("html.document_fromstring(b'')", lambda: lxml.html.document_fromstring(b"", parser=make_parser())),
                  ("html.fromstring(b'')", lambda: lxml.html.fromstring(b"", parser=make_parser())),
                  ("etree.HTML(b'')", lambda: etree.HTML(b"", make_parser()))):
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "-> raises", type(e).__name__, e)

# 3. パーサの再利用: 失敗の後の通常の解析でログが残らないか
print("\n## parser reuse")
pr = make_parser()
etree.fromstring(big, pr)
n_after_big = len(list(pr.error_log))
etree.fromstring(doc(b"<p>ok</p>"), pr)
n_after_ok = len(list(pr.error_log))
print("log entries after big:", n_after_big, "after a following normal parse (same parser):", n_after_ok)

# 4. ランダムな壊れた HTML(小さい文書。上限に当たらない)で FATAL が出ないか
print("\n## fuzz: random tag soup / byte mutation (docs < 200KB, depth may exceed 256 only if generated)")
rnd = random.Random(20261218)
VOCAB = [b"<div>", b"</div>", b"<p>", b"</p>", b"<b>", b"</b>", b"<i>", b"</i>", b"<a href=", b'"/x">', b"'/y'>", b"</a>", b"<table>", b"<tr>", b"<td>", b"</table>",
         b"<script>", b"</script>", b"<style>", b"</style>", b"<!--", b"-->", b"<![CDATA[", b"]]>", b"<?php", b"?>", b"&amp;", b"&#xZZ;", b"&bogus;", b"&#0;", b"&", b"<", b">",
         b'"', b"'", b"=", b" ", b"\n", b"text", b"\x00", b"\xff\xfe", b"\xe3\x81", b"<frameset>", b"<frame src=a>", b"<html>", b"<body>", b"<head>", b"<title>", b"</title>",
         b"<select>", b"<option>", b"<li>", b"<ul>", b"<form>", b"<textarea>", b"</textarea>", b"<iframe src=z>", b"<svg>", b"<math>", b"<foo:bar>", b"<!DOCTYPE", b"<br/>", b"<img src=q>"]
levels, types, n_fatal_docs, n_root_none = Counter(), Counter(), 0, 0
fatal_examples = []
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
t0 = time.monotonic()
for i in range(N):
    n_tokens = rnd.choice([5, 20, 100, 400, 2000])
    data = b"".join(rnd.choice(VOCAB) for _ in range(n_tokens))
    if rnd.random() < 0.2:  # バイト列の変異
        ba = bytearray(data)
        for _ in range(rnd.randint(1, 20)):
            if ba:
                ba[rnd.randrange(len(ba))] = rnd.randrange(256)
        data = bytes(ba)
    parser, root = parse(data)
    if root is None:
        n_root_none += 1
    seen = set()
    for e in parser.error_log:
        levels[e.level_name] += 1
        types[(e.level_name, e.type_name)] += 1
        seen.add(e.level_name)
    if "FATAL" in seen:
        n_fatal_docs += 1
        if len(fatal_examples) < 3:
            fatal_examples.append([(e.level_name, e.type_name, e.message.strip()[:80]) for e in parser.error_log if e.level == FATAL][:1] + [len(data)])
print(f"docs={N} secs={time.monotonic()-t0:.1f} root_none={n_root_none} docs_with_FATAL={n_fatal_docs}")
print("levels:", dict(levels))
print("types:", {f"{k[0]}:{k[1]}": v for k, v in types.items()})
print("FATAL examples:", fatal_examples)
