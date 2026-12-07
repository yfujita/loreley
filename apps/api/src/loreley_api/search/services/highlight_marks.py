"""ハイライトの目印を、検索 1 回ごとに作る(SC 5.2。SD' 4.5)。

乱数は純粋でないので、`query`・`derivation` には置かず、ここで作って引数で渡す。
`search` の中で `secrets` を import するのはこのファイルだけ。
"""

import secrets

from loreley_api.search.base.models import HighlightMarks

# 私用領域(PUA)の文字。本文に偶然現れにくい。開始と終了を別の文字にして、当たりの終わりを
# 開始と区別して取る。
_START_MARK_CHARACTER = "\ue000"
_END_MARK_CHARACTER = "\ue001"
# 暗号論的な乱数にして、文書の作成者が目印を予測して本文に仕込めないようにする。
_NONCE_NUM_BYTES = 8


def new_highlight_marks() -> HighlightMarks:
    """開始・終了で同じ乱数(16 桁の小文字 16 進)を使う。呼ぶたびに別の値になる。"""
    nonce = secrets.token_hex(_NONCE_NUM_BYTES)
    return HighlightMarks(
        start=f"{_START_MARK_CHARACTER}{nonce}", end=f"{_END_MARK_CHARACTER}{nonce}"
    )
