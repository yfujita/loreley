"""`digest`(SC 5.4)。

OpenSearch の断片(要求ごとの目印つき)から、目印を除いたプレーンな文字列を作り、1 断片を
最大長(契約の上限。S 2.7)以下に切る。切り出す位置は最初の当たりが入るように決める。
長さ・位置はすべて、Python の `str` のコードポイントで数える。
"""

from collections.abc import Sequence

from loreley_api.search.base.constants import MAX_DIGEST_FRAGMENT_LENGTH
from loreley_api.search.base.models import HighlightMarks


def digest_of(highlight: Sequence[str], marks: HighlightMarks) -> tuple[str, ...]:
    """`highlight.content` の各断片を、並びと件数を変えずに 1 つの文字列にする。

    連結・trim・重複の除去をしない(空の断片も `""` のまま残す。SC 5.4)。`highlight` がない・
    `content` がない・配列でないときの `[]` は、読み取りの層が空の列にして渡す。
    """
    return tuple(cut_fragment(fragment, marks) for fragment in highlight)


def cut_fragment(
    fragment: str, marks: HighlightMarks, max_length: int = MAX_DIGEST_FRAGMENT_LENGTH
) -> str:
    """1 断片から目印を除き、`max_length` コードポイント以下にする(SC 5.4 の手順 1〜6)。

    省略記号は付けない。切り出したことも伝えない(SG3-33)。
    """
    plain = _without_marks(fragment, marks)
    if len(plain) <= max_length:
        return plain

    first_start_index = fragment.find(marks.start)
    if first_start_index < 0:
        # キーワードなし・当たりがタイトルや要約だけ・目印が付かなかった断片(終了だけの断片も)。
        return plain[:max_length]

    # 当たりの位置は、目印を除いた文字列(`plain`)の座標で数える。当たりの前後や中に別の目印が
    # あっても、すべて除いた長さで数える(SC 5.4 の手順 4)。
    hit_start = len(_without_marks(fragment[:first_start_index], marks))
    end_index = fragment.find(marks.end, first_start_index + len(marks.start))
    hit_end = len(_without_marks(fragment[:end_index], marks)) if end_index >= 0 else hit_start
    hit_length = hit_end - hit_start

    if hit_length >= max_length:
        window_start = hit_start
    else:
        # 当たりを中央に置く。
        window_start = hit_start - (max_length - hit_length) // 2
    # 本文の端では反対側へ寄せて、常に `max_length` コードポイントを返す。
    window_start = max(0, min(window_start, len(plain) - max_length))
    return plain[window_start : window_start + max_length]


def _without_marks(text: str, marks: HighlightMarks) -> str:
    """この要求の目印だけを除く。本文にある U+E000・U+E001 や他の要求の目印は残す。"""
    return text.replace(marks.start, "").replace(marks.end, "")
