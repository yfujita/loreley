"""パスの ID・クエリ・本文の検証(B 2.12。A 5.3)。FastAPI の依存関係(`Depends`)として使う。

**依存関係はすべて `async def`**(同期の関数は共通のスレッドプールで動き、区分ごとの上限を
迂回して枯渇の原因になるため。D R9。`tests/architecture` が検査する)。

違反は 400 `invalid_request`。`details.errors` には項目名と理由だけを載せ、値は載せない。
検証の順序は パス → クエリ → 本文(A 5.3)。
"""

import json
import re
import unicodedata
from collections.abc import Awaitable, Callable, Collection
from dataclasses import dataclass
from typing import Annotated, Any, NoReturn

from fastapi import Depends, Path, Query, Request
from pydantic import BaseModel, ValidationError

from loreley_api.admin.base.codes import Reason
from loreley_api.admin.base.constants import (
    DEFAULT_ITEMS_PER_PAGE,
    ITEMS_PER_PAGE_CHOICES,
    PAGE_WINDOW_LIMIT,
    SOURCE_ID_PATTERN,
)
from loreley_api.admin.base.errors import FieldViolation, invalid_request
from loreley_api.common.access import Principal
from loreley_api.common.http.body import read_limited_body
from loreley_api.common.http.handlers import describe_validation_errors, format_field_name_part
from loreley_api.common.identifiers import Username

JOB_ID_MAX_BYTES = 256
JSON_MEDIA_TYPE = "application/json"

_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def _is_valid_job_id(job_id: str) -> bool:
    """空でない・UTF-8 で 256 バイト以内・制御文字なし(Crawler の `job_id` と同じ規則)。"""
    if not job_id or _LONE_SURROGATE.search(job_id):
        return False
    if len(job_id.encode("utf-8")) > JOB_ID_MAX_BYTES:
        return False
    return not any(unicodedata.category(character) == "Cc" for character in job_id)


# --- パス ---


async def read_source_id(source_id: Annotated[str, Path()]) -> str:
    if SOURCE_ID_PATTERN.fullmatch(source_id) is None:
        raise invalid_request([FieldViolation("source_id", Reason.FORMAT)])
    return source_id


async def read_job_id(job_id: Annotated[str, Path()]) -> str:
    if not _is_valid_job_id(job_id):
        raise invalid_request([FieldViolation("job_id", Reason.FORMAT)])
    return job_id


async def read_username(username: Annotated[str, Path()]) -> Username:
    parsed = Username.parse(username)
    if parsed is None:
        raise invalid_request([FieldViolation("username", Reason.FORMAT)])
    return parsed


SourceIdPath = Annotated[str, Depends(read_source_id)]
JobIdPath = Annotated[str, Depends(read_job_id)]
UsernamePath = Annotated[Username, Depends(read_username)]


# --- 認証済みの利用者 ---


async def read_acting_username(request: Request) -> str:
    """操作している利用者。guard が置く `Principal` がなければ、500 になる(素通りさせない)。"""
    principal: Principal = request.state.principal
    return principal.username


# --- クエリ ---


def reject_unknown_query(allowed_names: Collection[str]) -> Callable[[Request], Awaitable[None]]:
    """EP が定義していないクエリ(未知の項目)を 400 `unknown_field` にする依存関係を作る。"""

    async def check_query_names(request: Request) -> None:
        unknown_names = sorted(set(request.query_params) - set(allowed_names))
        if unknown_names:
            raise invalid_request(
                [
                    FieldViolation(format_field_name_part(name), Reason.UNKNOWN_FIELD)
                    for name in unknown_names
                ]
            )

    return check_query_names


# クエリを 1 つも受け付けない EP(クエリがあれば 400 `unknown_field`)で共有する。
reject_any_query = reject_unknown_query(frozenset())


async def read_rerun_of(rerun_of: Annotated[str | None, Query()] = None) -> str | None:
    """EP-05 の任意クエリ `rerun_of`(削除ジョブの ID)。空文字列も形式の違反(B 2.12)。"""
    if rerun_of is not None and not _is_valid_job_id(rerun_of):
        raise invalid_request([FieldViolation("rerun_of", Reason.FORMAT)])
    return rerun_of


@dataclass(frozen=True)
class PageParams:
    page: int
    items_per_page: int
    sort_field: str
    descending: bool


def resolve_paging(
    page: int, items_per_page: int, sort: str, *, sortable_fields: Collection[str]
) -> PageParams | list[FieldViolation]:
    """`page`・`items_per_page`・`sort` の値を検証する(B 2.1)。違反があれば、すべて返す。

    `sort` は単一の項目で、先頭の `-` が降順。`page * items_per_page` が窓(10,000)を超えると、
    `page` の `range`(`items_per_page` が不正なら窓は判定できないので、そちらだけ返す)。
    """
    violations: list[FieldViolation] = []
    if items_per_page not in ITEMS_PER_PAGE_CHOICES:
        violations.append(FieldViolation("items_per_page", Reason.UNSUPPORTED))
    elif page * items_per_page > PAGE_WINDOW_LIMIT:
        violations.append(FieldViolation("page", Reason.RANGE))
    sort_field = sort.removeprefix("-")
    if sort_field not in sortable_fields:
        violations.append(FieldViolation("sort", Reason.UNSUPPORTED))
    if violations:
        return violations
    return PageParams(page, items_per_page, sort_field, descending=sort.startswith("-"))


def read_paging(
    *, sortable_fields: Collection[str], default_sort: str
) -> Callable[..., Awaitable[PageParams]]:
    """`page`・`items_per_page`・`sort` の依存関係を作る(B 2.1)。

    `default_sort` は `-queued_at` のように書く。並べ替えの項目が実行時の値で決まる EP は、
    `resolve_paging` を直接呼ぶ。
    """

    async def read_page_request(
        page: Annotated[int, Query(ge=1)] = 1,
        items_per_page: Annotated[int, Query()] = DEFAULT_ITEMS_PER_PAGE,
        sort: Annotated[str, Query()] = default_sort,
    ) -> PageParams:
        resolved = resolve_paging(page, items_per_page, sort, sortable_fields=sortable_fields)
        if isinstance(resolved, list):
            raise invalid_request(resolved)
        return resolved

    return read_page_request


# --- 本文 ---


def _reject_json_constant(constant: str) -> NoReturn:
    """`NaN`・`Infinity` は JSON ではない(Python の `json` は既定で受け付ける)。"""
    raise ValueError("invalid JSON constant")


def _media_type_of(request: Request) -> str:
    content_type = request.headers.get("content-type", "")
    return content_type.partition(";")[0].strip().lower()


async def read_json_object(request: Request) -> dict[str, Any]:
    """本文を JSON のオブジェクトとして読む(EP-03・04・06)。型・必須項目の検証は呼び出し側。

    - 本文が空なら、`Content-Type` を問わず `{}`(EP-06 は本文なしと `{}` が同じ)。
    - 本文があるとき、`Content-Type: application/json` でない・JSON として読めない・1 MiB 超は
      400(`details` なし)。オブジェクトでなければ `body` の `type`。
    """
    body = await read_limited_body(request)
    if not body:
        return {}
    if _media_type_of(request) != JSON_MEDIA_TYPE:
        raise invalid_request()
    try:
        parsed = json.loads(body.decode("utf-8"), parse_constant=_reject_json_constant)
    except (ValueError, RecursionError):
        raise invalid_request() from None
    if not isinstance(parsed, dict):
        raise invalid_request([FieldViolation("body", Reason.TYPE)])
    return parsed


JsonObjectBody = Annotated[dict[str, Any], Depends(read_json_object)]


def read_body_as[ModelT: BaseModel](model: type[ModelT]) -> Callable[..., Awaitable[ModelT]]:
    """本文を JSON のオブジェクトとして読み、`model`(型は厳密・未知の項目は拒否)で検証する依存関係。

    違反は、すべて 400 `invalid_request`(`details.errors` の項目名と理由だけ。値は載せない)。
    範囲・排他などの Admin API の値の検証は、型が通った後に `services` が行う(B 2.12 の順序)。
    """

    async def read_model(body: JsonObjectBody) -> ModelT:
        try:
            return model.model_validate(body)
        except ValidationError as error:
            violations = [
                FieldViolation(item["field"], Reason(item["reason"]))
                for item in describe_validation_errors(error.errors(include_input=False))
            ]
            raise invalid_request(violations) from None

    return read_model
