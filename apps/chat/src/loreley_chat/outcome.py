"""最終の回答が得られたときの結果の判定(CAA 3.3 の表)。"""

from loreley_chat.contract import Outcome


def decide_outcome(
    *,
    has_citations: bool,
    has_unresolved_failure: bool,
    has_successful_search: bool,
    has_found_documents: bool,
) -> Outcome | None:
    """`None` は検索の失敗。失敗を「文書がない」と伝えない。"""
    if has_citations:
        return Outcome.ANSWERED
    if has_unresolved_failure:
        return None
    if has_successful_search and not has_found_documents:
        return Outcome.NOT_FOUND
    return Outcome.NO_CITATION
