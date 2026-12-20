"""ハイライトの設定(SC 5.2)。

`digest` は本文(`content`)の断片で、強調の印のないプレーンな文字列にする。unified ハイライタを
オフセット(`index_options: offsets`)で使う(plain は大きな本文で 400 になる)。対象は kuromoji の
サブフィールドで、2-gram の当たりも `matched_fields` で同じ断片に入れる。親の `content` は索引化
しないので対象にしない(本文を再解析し、長い本文で 400 になる)。値は仮値で、
評価(別タスク)で調整する(S 2.7)。`pre_tags`・`post_tags` は、要求ごとの目印を受け取って入れる
(当たりの位置を `digest` の組み立てに伝える。目印は `derivation/digest.py` が除く)。
"""

from loreley_api.search.base.models import HighlightMarks
from loreley_api.search.query.fields import BIGRAM, KUROMOJI

# 応答の `highlight` のキーにもなる。読み取り層には、この定数を渡す。
HIGHLIGHT_FIELD = f"content.{KUROMOJI}"
HIGHLIGHT_MATCHED_FIELD = f"content.{BIGRAM}"
HIGHLIGHT_FRAGMENT_SIZE = 150
HIGHLIGHT_NUMBER_OF_FRAGMENTS = 3
# 当たりがないとき本文の先頭を返す。付けないと `highlight` キー自体が欠落する(SC 5.2)。
HIGHLIGHT_NO_MATCH_SIZE = 150
# `encoder` は指定しない: `html` にすると二重エンコードになる(SC 5.2)。


def highlight_settings(keyword: str | None, marks: HighlightMarks) -> dict[str, object]:
    """キーワードなしでも付ける(本文の先頭が返る。SC 5.3)。"""
    return {
        "type": "unified",
        "fields": {HIGHLIGHT_FIELD: {"matched_fields": [HIGHLIGHT_MATCHED_FIELD]}},
        "highlight_query": _highlight_query(keyword),
        "fragment_size": HIGHLIGHT_FRAGMENT_SIZE,
        "number_of_fragments": HIGHLIGHT_NUMBER_OF_FRAGMENTS,
        "no_match_size": HIGHLIGHT_NO_MATCH_SIZE,
        "pre_tags": [marks.start],
        "post_tags": [marks.end],
    }


def _highlight_query(keyword: str | None) -> dict[str, object]:
    if keyword is None:
        # 本文の先頭だけが要る。何も当てないと、長い本文でも速い。
        return {"match_none": {}}
    # 検索のクエリはフィールドとアナライザをまたぐ AND なので、そのまま使うと本文に強調が
    # 1 つも付かないことがある。本文の中の当たりだけを拾う(kuromoji はどれか 1 語でよい)。
    return {
        "bool": {
            "should": [
                {"match": {HIGHLIGHT_FIELD: {"query": keyword}}},
                {"match_phrase": {HIGHLIGHT_MATCHED_FIELD: {"query": keyword}}},
            ]
        }
    }
