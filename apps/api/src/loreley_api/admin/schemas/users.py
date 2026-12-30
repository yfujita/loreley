"""EP-16〜20(ユーザー管理)の DTO。

応答に、パスワードのハッシュと `auth_version` は含めない。
"""

from typing import Annotated

from pydantic import Field

from loreley_api.admin.base.codes import SourceAccessMode
from loreley_api.admin.schemas.common import RequestModel, ResponseModel
from loreley_api.common.access import Role

# 本文では `str` で受け、列挙にない値は `services` がほかの値の違反とまとめて返す。OpenAPI には
# 列挙を書く(型生成が、列挙にない値を送れる型にしないため)。
RoleValue = Annotated[str, Field(json_schema_extra={"enum": [role.value for role in Role]})]
SourceAccessModeValue = Annotated[
    str, Field(json_schema_extra={"enum": [mode.value for mode in SourceAccessMode]})
]
Password = Annotated[str, Field(repr=False)]


class SourceAccessBody(RequestModel):
    """閲覧範囲の指定。`mode=all` のとき `source_ids` は空。"""

    mode: SourceAccessModeValue
    source_ids: list[str]


class CreateUserBody(RequestModel):
    """EP-17 の本文。"""

    username: str
    password: Password
    role: RoleValue
    source_access: SourceAccessBody


class UpdateUserBody(RequestModel):
    """EP-19 の本文(全置換なので、全項目が必須)。"""

    role: RoleValue
    enabled: bool
    source_access: SourceAccessBody
    version: str


class SetUserPasswordBody(RequestModel):
    """EP-20 の本文。"""

    password: Password


class UserSourceAccess(ResponseModel):
    mode: SourceAccessMode
    # `mode=all` のときは空。
    source_ids: list[str]


class User(ResponseModel):
    username: str
    role: Role
    # 組み込みの guest は、保存された値ではなく、今の構成で匿名利用に使えるか。
    enabled: bool
    password_change_required: bool
    # 組み込みの guest か(同じ名前の一般の利用者は `false`)。
    is_guest: bool
    # guest が保存上は有効だが、公開構成での利用が許可されていない(`guest` 以外は `false`)。
    needs_public_approval: bool
    source_access: UserSourceAccess
    created_at: str
    updated_at: str
    # EP-19 の本文に入れて返す値。クライアントは中身を解釈しない。
    version: str


class UserListResponse(ResponseModel):
    """EP-16。全件を `username` の昇順で返す。"""

    items: list[User]
