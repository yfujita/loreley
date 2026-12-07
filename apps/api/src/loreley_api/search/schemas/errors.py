"""エラー応答の OpenAPI 上の宣言(A 5.2・5.4。S 2.5)。

実際のエラー応答は `common/http` のハンドラが組み立てる JSON で、ここのモデルは OpenAPI の
記述のためだけにある(応答の検証や生成には使わない)。`details` は `invalid_request` の
`errors` だけを持つ。`code` は列挙にしない。共通 code や将来の code が増えても、型の生成物が
壊れないようにするため(操作ごとに返しうる code は、応答の `description` に書く)。
"""

from pydantic import BaseModel

from loreley_api.search.base.violations import Reason


class FieldError(BaseModel):
    """`details.errors[]` の 1 件。値は載せない(A 5.2)。"""

    field: str
    reason: Reason


class ErrorDetails(BaseModel):
    errors: list[FieldError]


class ErrorBody(BaseModel):
    code: str
    # 固定の英語文(診断用)。入力値・ID・例外のメッセージを含まない。
    message: str
    retryable: bool
    # 400 `invalid_request` で項目の違反があるときだけ。
    details: ErrorDetails | None = None


class ErrorResponse(BaseModel):
    """エラー応答の共通スキーマ(A 5.2)。"""

    error: ErrorBody
