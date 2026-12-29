"""利用者の閲覧範囲の当てはめ(認証・認可の設計書 12.1)。

どの経路も、`AllSources` のときだけ制限をかけない。それ以外は `selected` として扱い、判断できない
ものは見せない側に倒す。
"""

from collections.abc import Sequence

from loreley_api.common.access import AllSources, SelectedSources, SourceAccess


def is_visible(source_id: object, access: SourceAccess) -> bool:
    """保存された値の `source_id` を受ける。`selected` では、読めない値(文字列でない)は見せない。"""
    if isinstance(access, AllSources):
        return True
    return isinstance(source_id, str) and source_id in access.source_ids


def selected_search_targets(requested: Sequence[str], access: SelectedSources) -> list[str]:
    """`selected` の利用者の検索対象(昇順)。許可と要求の積集合で、要求の省略は許可の全体。

    空は「何も見えない」で、フィルターなしではない。呼ぶ側は OpenSearch に問い合わせない。
    """
    if not requested:
        return sorted(access.source_ids)
    return sorted(access.source_ids.intersection(requested))
