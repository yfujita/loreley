"""HTTP の表記の検査と、FastAPI の依存関係(`Depends`。SD' 4.3。A 5.3)。利用者の閲覧範囲の
受け取りもここに置く。

ここが扱うのは「表記」だけ: 未知のクエリパラメータ(出現順)、整数の表記、`source_ids` の繰り返し
(他のパラメータの重複は最後の値。Starlette の `get` が最後の値を返す)。値の規則(長さ・範囲・
形式・`q` の正規化)は `criteria` を呼ぶ。違反はすべて集めてから、S 2.4 の並びで 400 にする。

**依存関係はすべて `async def`**(同期の関数は共通のスレッドプールで動き、区分ごとの上限を
迂回して枯渇の原因になるため。`tests/architecture` が検査する)。

クエリパラメータを `str`(・`list[str]`)で宣言するのは、FastAPI の `int` の検証が `+1`・`1_0`・
`1.0` などを受け付けうるのに対し、整数の表記は S 2.4 の規則(`parse_integer_notation`)で自前に
検査するため。OpenAPI 上の型は `app.py` が直す。
"""

from collections.abc import Collection
from typing import Annotated

from fastapi import Depends, Path, Query, Request

from loreley_api.common.access import PRINCIPAL_STATE_KEY, GrantedSourceAccess, Principal
from loreley_api.common.http.handlers import format_field_name_part
from loreley_api.search.base.models import FetchCriteria, SearchCriteria
from loreley_api.search.base.violations import FieldViolation, Reason
from loreley_api.search.criteria.fetch import read_fetch_criteria
from loreley_api.search.criteria.integers import IntegerInput, parse_integer_notation
from loreley_api.search.criteria.search import read_search_criteria
from loreley_api.search.routers.api_errors import domain_errors_as_api_errors, invalid_request

SEARCH_QUERY_NAMES = frozenset({"q", "source_ids", "limit", "offset"})
FETCH_QUERY_NAMES = frozenset({"offset", "max_length"})


def unknown_query_names(request: Request, allowed_names: Collection[str]) -> list[str]:
    """定義にないクエリパラメータの名前を、リクエストでの出現順に(同じ名前は 1 回)返す。

    名前は入力に由来するので、制御文字・孤立サロゲート・長さを整えてから返す(A 5.2)。
    """
    formatted_names = (
        format_field_name_part(name)
        for name, _ in request.query_params.multi_items()
        if name not in allowed_names
    )
    return list(dict.fromkeys(formatted_names))


def _read_integer(raw: str | None) -> IntegerInput:
    """`None` は未指定(既定を使う)。生の文字列ごとに表記を判定する(`1_0` なども `type`)。"""
    return None if raw is None else parse_integer_notation(raw)


async def read_search_request(
    request: Request,
    q: Annotated[str | None, Query()] = None,
    source_ids: Annotated[list[str] | None, Query()] = None,
    limit: Annotated[str | None, Query()] = None,
    offset: Annotated[str | None, Query()] = None,
) -> SearchCriteria:
    """SEP-01 のクエリ。違反はすべて 400 `invalid_request`。"""
    with domain_errors_as_api_errors():
        return read_search_criteria(
            q=q,
            source_ids=source_ids or [],
            limit=_read_integer(limit),
            offset=_read_integer(offset),
            unknown_fields=unknown_query_names(request, SEARCH_QUERY_NAMES),
        )


async def read_fetch_request(
    request: Request,
    document_id: Annotated[str, Path()],
    offset: Annotated[str | None, Query()] = None,
    max_length: Annotated[str | None, Query()] = None,
) -> FetchCriteria:
    """SEP-02 のパス(`document_id` の形式)とクエリ。パス → 未知 → クエリの並びで 400。"""
    with domain_errors_as_api_errors():
        return read_fetch_criteria(
            document_id=document_id,
            offset=_read_integer(offset),
            max_length=_read_integer(max_length),
            unknown_fields=unknown_query_names(request, FETCH_QUERY_NAMES),
        )


async def reject_any_query(request: Request) -> None:
    """クエリを 1 つも受け付けない EP(SEP-03)で、未知のパラメータを 400 `unknown_field` にする。"""
    unknown_names = unknown_query_names(request, ())
    if unknown_names:
        raise invalid_request(
            [FieldViolation(name, Reason.UNKNOWN_FIELD) for name in unknown_names]
        )


async def read_source_access(request: Request) -> GrantedSourceAccess:
    """guard が置いた `Principal` の閲覧範囲。

    ないときは `AttributeError`(500)にする。guard の付け忘れを、全件の許可にしないため。
    """
    principal: Principal = getattr(request.state, PRINCIPAL_STATE_KEY)
    return principal.source_access


SourceAccessOfPrincipal = Annotated[GrantedSourceAccess, Depends(read_source_access)]
SearchCriteriaRequest = Annotated[SearchCriteria, Depends(read_search_request)]
FetchCriteriaRequest = Annotated[FetchCriteria, Depends(read_fetch_request)]
