"""`q` の処理(S 2.4。SC 4.6)。"""

import unicodedata
from dataclasses import dataclass

from loreley_api.search.base.constants import MAX_KEYWORD_LENGTH


@dataclass(frozen=True)
class NormalizedKeyword:
    # 検索・ハイライトに使う文字列。キーワードなし(未指定・空・空白のみ)は `None`。
    text: str | None
    # 前処理の後の長さが上限(`MAX_KEYWORD_LENGTH`)を超えた。
    too_long: bool


def normalize_keyword(raw: str | None) -> NormalizedKeyword:
    """(1) 前後の空白を除く → (2) NFC → (3) 空ならキーワードなし → (4) 長さを判定する。

    空白は `str.strip()` の判定(全角空白 U+3000 を含む。U+200B は空白ではない)。NFKC にしない:
    半角・全角と大小文字の表記揺れは、索引と検索の両方でアナライザ(ICU の `nfkc_cf`)が吸収し、
    API はアナライザの処理を再現しない。長さは NFC の後で数える(結合文字が合成されて短くなる
    入力があるため。順序は S 2.4)。
    """
    if raw is None:
        return NormalizedKeyword(text=None, too_long=False)
    text = unicodedata.normalize("NFC", raw.strip())
    if text == "":
        return NormalizedKeyword(text=None, too_long=False)
    return NormalizedKeyword(text=text, too_long=len(text) > MAX_KEYWORD_LENGTH)
