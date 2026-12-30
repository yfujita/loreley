"""Auth API の要求と応答(認証・認可設計書 6.2)。

要求は型と項目の有無だけをモデルで検査する。値の範囲などは `request_input` が調べる。
"""

from pydantic import BaseModel, ConfigDict, Field

from loreley_api.common.access import Role


class _RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class LoginRequest(_RequestBody):
    username: str
    password: str = Field(repr=False)


class PasswordChangeRequest(_RequestBody):
    current_password: str = Field(repr=False)
    new_password: str = Field(repr=False)


class TokenIssueRequest(_RequestBody):
    name: str
    expires_in_days: int


class MeResponse(BaseModel):
    username: str
    role: Role
    password_change_required: bool
    is_guest: bool


class GuestCredentialResponse(BaseModel):
    """代理資格情報の発行(AU-09)の応答。"""

    token: str = Field(repr=False)
    expires_at: str


class ApiTokenItem(BaseModel):
    token_id: str
    name: str
    created_at: str
    expires_at: str


class ApiTokenListResponse(BaseModel):
    items: list[ApiTokenItem]


class IssuedApiTokenResponse(ApiTokenItem):
    # 返すのは発行の応答だけ。
    token: str = Field(repr=False)
