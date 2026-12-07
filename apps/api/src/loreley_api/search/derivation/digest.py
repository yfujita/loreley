"""`digest`(SC 5.4)。"""

from collections.abc import Sequence


def digest_of(highlight: Sequence[str]) -> tuple[str, ...]:
    """`highlight.content` の断片を、そのまま `digest` にする。

    連結・trim・切り詰めをしない(長い断片も通す。S 2.2。長さ・件数は OpenSearch の設定で決まる)。
    `highlight` がない・`content` がない・配列でないときの `[]` は、読み取りの層が空の列にして渡す。
    """
    return tuple(highlight)
