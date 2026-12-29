"""Auth API の入力の検査(認証・認可設計書 6.4)。

違反はすべて集めて 400 `invalid_request` にする。値は応答にもログにも載せない。
型の違う値・欠けている値はモデルの検査が報告するので、値の規則は型の合うものだけを調べる。
"""

import json
import re
import unicodedata
from collections.abc import Callable, Collection, Mapping
from typing import Any, NoReturn

from pydantic import BaseModel, ValidationError
from starlette.requests import Request

from loreley_api.auth.errors import FieldViolation, invalid_request
from loreley_api.common.http.body import read_limited_body
from loreley_api.common.http.handlers import describe_validation_errors, format_field_name_part
from loreley_api.common.password_policy import MAX_PASSWORD_LENGTH, find_password_violations
from loreley_api.identity import MAX_API_TOKEN_LIFETIME_DAYS

JSON_MEDIA_TYPE = "application/json"
MAX_LOGIN_USERNAME_LENGTH = 128
MAX_TOKEN_NAME_LENGTH = 100
VERIFY_VIEWS: frozenset[str] = frozenset({"user", "admin"})

_UUID = re.compile(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")

# 型の検査の前の本文(JSON のオブジェクト)から、値の違反を集める関数。
FindViolations = Callable[[Mapping[str, Any]], list[FieldViolation]]


def reject_unknown_query(request: Request, allowed_names: Collection[str] = ()) -> None:
    unknown_names = sorted(set(request.query_params) - set(allowed_names))
    if unknown_names:
        raise invalid_request(
            [
                FieldViolation(format_field_name_part(name), "unknown_field")
                for name in unknown_names
            ]
        )


async def read_body[ModelT: BaseModel](
    request: Request, model: type[ModelT], find_value_violations: FindViolations
) -> ModelT:
    """JSON のオブジェクトの本文を読み、型と値を検査する。"""
    body = await _read_json_object(request)
    violations: list[FieldViolation] = []
    parsed = None
    try:
        parsed = model.model_validate(body)
    except ValidationError as error:
        violations += [
            FieldViolation(item["field"], item["reason"])
            for item in describe_validation_errors(error.errors(include_input=False))
        ]
    violations += find_value_violations(body)
    if parsed is None or violations:
        raise invalid_request(violations)
    return parsed


def login_violations(body: Mapping[str, Any]) -> list[FieldViolation]:
    """ユーザー名の形は調べない(合わない名前は、照合して 401 にする)。"""
    violations: list[FieldViolation] = []
    username = body.get("username")
    if isinstance(username, str) and len(username) > MAX_LOGIN_USERNAME_LENGTH:
        violations.append(FieldViolation("username", "range"))
    violations += _presented_password_violations(body, "password")
    return violations


def password_change_violations(username: str) -> FindViolations:
    def find(body: Mapping[str, Any]) -> list[FieldViolation]:
        violations = _presented_password_violations(body, "current_password")
        new_password = body.get("new_password")
        if isinstance(new_password, str):
            current_password = body.get("current_password")
            reasons = find_password_violations(
                new_password,
                username=username,
                current_password=(current_password if isinstance(current_password, str) else None),
            )
            violations += [FieldViolation("new_password", reason) for reason in reasons]
        return violations

    return find


def token_issue_violations(body: Mapping[str, Any]) -> list[FieldViolation]:
    violations: list[FieldViolation] = []
    name = body.get("name")
    if isinstance(name, str):
        if not 1 <= len(name) <= MAX_TOKEN_NAME_LENGTH:
            violations.append(FieldViolation("name", "range"))
        if any(unicodedata.category(character) in ("Cc", "Cs") for character in name):
            violations.append(FieldViolation("name", "format"))
    days = body.get("expires_in_days")
    # `bool` は `int` の派生なので、型の違反として扱うためにここでは調べない。
    if type(days) is int and not 1 <= days <= MAX_API_TOKEN_LIFETIME_DAYS:
        violations.append(FieldViolation("expires_in_days", "range"))
    return violations


def read_token_id(token_id: str) -> str:
    if _UUID.fullmatch(token_id) is None:
        raise invalid_request([FieldViolation("token_id", "format")])
    return token_id


def read_verify_view(request: Request) -> str:
    reject_unknown_query(request, {"view"})
    view = request.query_params.get("view")
    if view is None:
        raise invalid_request([FieldViolation("view", "required")])
    if view not in VERIFY_VIEWS:
        raise invalid_request([FieldViolation("view", "unsupported")])
    return view


def _presented_password_violations(body: Mapping[str, Any], field: str) -> list[FieldViolation]:
    """照合に使うパスワード。短いものは通す(初期値 `admin` があるため)。"""
    password = body.get(field)
    if not isinstance(password, str):
        return []
    if len(password) > MAX_PASSWORD_LENGTH:
        return [FieldViolation(field, "range")]
    # 対にならないサロゲートは UTF-8 にできず、ハッシュの計算が失敗する。
    if any(unicodedata.category(character) == "Cs" for character in password):
        return [FieldViolation(field, "format")]
    return []


def _reject_json_constant(constant: str) -> NoReturn:
    """`NaN`・`Infinity` は JSON ではない(Python の `json` は既定で受け付ける)。"""
    raise ValueError("invalid JSON constant")


async def _read_json_object(request: Request) -> dict[str, Any]:
    body = await read_limited_body(request)
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type != JSON_MEDIA_TYPE:
        raise invalid_request()
    try:
        parsed = json.loads(body.decode("utf-8"), parse_constant=_reject_json_constant)
    except (ValueError, RecursionError):
        raise invalid_request() from None
    if not isinstance(parsed, dict):
        raise invalid_request([FieldViolation("body", "type")])
    return parsed
