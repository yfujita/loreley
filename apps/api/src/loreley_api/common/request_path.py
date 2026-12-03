"""OpenSearch への中継(EP-15)で受け付けるパスの条件(B 7.2。C 2.3 (6)・3.8)。

条件は、設定の URL(末尾の `/` を除く)にパスを連結したとき、スキーム・ホスト・ユーザー情報の
部分(authority)が変わらないためのもの。`@evil.example/` のような `/` で始まらない値や、`//host`
の形を通さない。入口の検証(`admin.services`)と、送信する層(`infrastructure.opensearch.request_relay`)の
両方が、この 1 つの関数で検査する(二重の検査で、条件が食い違わないようにする)。
"""

import re

# `/` で始まり、`//` で始まらず、制御文字(U+0000〜U+001F・U+007F)を含まない。
_RELAYABLE_PATH = re.compile(r"/(?!/)[^\x00-\x1f\x7f]*")


def is_relayable_path(path: str) -> bool:
    return _RELAYABLE_PATH.fullmatch(path) is not None
