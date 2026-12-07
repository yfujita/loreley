"""ハイライトの設定(SC 5.2)。

`digest` は本文(`content`)の断片で、強調の印のないプレーンな文字列にする。unified ハイライタを
オフセット(`index_options: offsets`)で使う(plain は大きな本文で 400 になる)。値は仮値で、
評価(別タスク)で調整する(S 2.7)。`pre_tags`・`post_tags` は、要求ごとの目印を受け取って入れる
(当たりの位置を `digest` の組み立てに伝える。目印は `derivation/digest.py` が除く)。
"""

from loreley_api.search.base.models import HighlightMarks

HIGHLIGHT_FIELD = "content"
HIGHLIGHT_FRAGMENT_SIZE = 150
HIGHLIGHT_NUMBER_OF_FRAGMENTS = 3
# 当たりがないとき本文の先頭を返す。付けないと `highlight` キー自体が欠落する(SC 5.2)。
HIGHLIGHT_NO_MATCH_SIZE = 150
# `encoder` は指定しない: `html` にすると二重エンコードになる(SC 5.2)。


def highlight_settings(marks: HighlightMarks) -> dict[str, object]:
    """キーワードの有無を問わず同じ設定(キーワードなしでも本文の先頭が返る。SC 5.3)。"""
    return {
        "type": "unified",
        "fields": {HIGHLIGHT_FIELD: {}},
        "fragment_size": HIGHLIGHT_FRAGMENT_SIZE,
        "number_of_fragments": HIGHLIGHT_NUMBER_OF_FRAGMENTS,
        "no_match_size": HIGHLIGHT_NO_MATCH_SIZE,
        "pre_tags": [marks.start],
        "post_tags": [marks.end],
    }
