"""Search API のサブアプリ(`/api/search/v1`。SD' 4.2。S 2.1・7)。

`install_common_http` は呼ばない(外側の `create_app` がマウント時に設置する。二重になるため)。
対話型ドキュメントは常に無効、末尾スラッシュはリダイレクトしない(A 5.1・5.4)。
サブアプリを素の `FastAPI(...)` で作ると `/openapi.json` が既定で公開されるので、`openapi_url` も
明示する(`tests/architecture/test_http_rules.py` が強制する)。OpenAPI JSON を公開するのは
`openapi_enabled` のときだけ(`LORELEY_API_OPENAPI_ENABLED`。既定は無効)。公開しなくても、
`app.openapi()` で書き出せる(`openapi_export.py`)。

OpenAPI は、FastAPI が作ったものを `_adjust_openapi` で直す(型生成の入力にするため)。Admin の
同名の関数は import しない(`admin` と `search` は互いに import しない。R-S4)ので、冪等・
失敗後の再試行の処理を含めて複製している。複製した処理は `tests/search/test_openapi.py` で固定する。
"""

from typing import Any, NamedTuple

from fastapi import FastAPI
from fastapi.routing import APIRoute

from loreley_api.search.base.constants import DEFAULT_LIMIT, DEFAULT_MAX_LENGTH, MIN_OFFSET
from loreley_api.search.dependencies import SearchDependencies
from loreley_api.search.routers import create_search_router

# 外側のアプリがサブアプリをマウントする位置。OpenAPI の `servers` にも書く。
SEARCH_API_PREFIX = "/api/search/v1"
# サブアプリの中のパス。公開するときは `SEARCH_API_PREFIX` の下の `/api/search/v1/openapi.json`。
OPENAPI_PATH = "/openapi.json"

# 型生成の入力になる OpenAPI の `info`。`version` は API の版(URL の `v1`)で、変更で揺れない。
OPENAPI_TITLE = "Loreley Search API"
OPENAPI_VERSION = "v1"

# FastAPI が、検証のある操作に既定で足す 422 の応答と、そのスキーマ。
_VALIDATION_ERROR_SCHEMAS = ("HTTPValidationError", "ValidationError")


class _QueryParameterType(NamedTuple):
    """OpenAPI のクエリパラメータに反映する型(`title` は FastAPI の生成を残す)。"""

    operation_id: str
    parameter_name: str
    schema: dict[str, Any]


# 実行時の検証は、違反をまとめて返し、整数の表記を自前で検査する(`request_input.py`)ために、
# `q`・`limit`・`offset`・`max_length` を `str`、`source_ids` を `list[str]` で受ける。FastAPI が
# 作る OpenAPI は `string | null`(`source_ids` は `string[] | null`)になるので、型生成が実際の
# 契約(S 3.1・4.1)に合う型になるよう、ここで直す。省略できるかは `required` が表すので、
# `null` は要らない。
_QUERY_PARAMETER_TYPES = (
    _QueryParameterType("search_documents", "q", {"type": "string"}),
    _QueryParameterType(
        "search_documents", "source_ids", {"type": "array", "items": {"type": "string"}}
    ),
    _QueryParameterType("search_documents", "limit", {"type": "integer", "default": DEFAULT_LIMIT}),
    _QueryParameterType("search_documents", "offset", {"type": "integer", "default": MIN_OFFSET}),
    _QueryParameterType("fetch_document", "offset", {"type": "integer", "default": MIN_OFFSET}),
    _QueryParameterType(
        "fetch_document", "max_length", {"type": "integer", "default": DEFAULT_MAX_LENGTH}
    ),
)


def _operation_id_of(route: APIRoute) -> str:
    """`operationId` はルート関数の名前にする(FastAPI の既定は、パスと HTTP メソッドを含み長い)。

    生成物の名前が、パスの変更で揺れないようにするため(A 5.4)。関数名は全体で一意で、Admin の
    ルート関数とも重ならない(`tests/server/test_search_openapi.py` が固定する)。
    """
    return route.name


def _apply_query_parameter_type(schema: dict[str, Any], rule: _QueryParameterType) -> None:
    for path_item in schema["paths"].values():
        for operation in path_item.values():
            if operation["operationId"] != rule.operation_id:
                continue
            for parameter in operation["parameters"]:
                if parameter["in"] == "query" and parameter["name"] == rule.parameter_name:
                    title = parameter["schema"].get("title")
                    parameter["schema"] = {**({"title": title} if title else {}), **rule.schema}
                    return
    # 黙って飛ばすと、操作やパラメータの名前を変えたときに、反映が外れたことに気づけない。
    raise ValueError(
        f"OpenAPI query parameter not found: {rule.operation_id} {rule.parameter_name}"
    )


def _adjust_openapi(schema: dict[str, Any]) -> None:
    """FastAPI の OpenAPI を、実際の応答と合わせる(A 5.4。SD' 4.2)。

    - 422 の宣言と、そのスキーマを取り除く。基盤が検証エラーを 400 `invalid_request` に変えるため。
    - 自前で検査するクエリパラメータの型を、契約の型にする(`_QUERY_PARAMETER_TYPES`)。
    """
    for path_item in schema["paths"].values():
        for operation in path_item.values():
            operation["responses"].pop("422", None)

    for rule in _QUERY_PARAMETER_TYPES:
        _apply_query_parameter_type(schema, rule)

    component_schemas: dict[str, Any] = schema["components"]["schemas"]
    for name in _VALIDATION_ERROR_SCHEMAS:
        component_schemas.pop(name, None)


def _install_openapi_adjustment(app: FastAPI) -> None:
    """`app.openapi()` を、FastAPI の生成の後に `_adjust_openapi` を適用するものにする。

    `/openapi.json` の応答も `app.openapi()` を呼ぶので、公開と書き出しは同じ内容になる。

    調整の要否は「FastAPI が返した dict が、調整済みとして記録した dict か」で決める。
    `app.openapi_schema` が None かどうかでは決めない。FastAPI は調整の前にキャッシュするので、
    調整が失敗した後の呼び出しが、未調整のスキーマを黙って返してしまう。また、ルートが変わって
    FastAPI がスキーマを作り直したときに、調整が走らず 422 が復活してしまう。調整は冪等なので、
    失敗後の再試行は安全で、失敗が続く限り、呼び出しのたびに同じ失敗が伝わる。
    """
    generate_openapi = app.openapi
    adjusted_schema: dict[str, Any] | None = None

    def openapi() -> dict[str, Any]:
        nonlocal adjusted_schema
        schema = generate_openapi()
        if schema is not adjusted_schema:
            _adjust_openapi(schema)
            adjusted_schema = schema
        return schema

    app.openapi = openapi  # type: ignore[method-assign]


def create_search_app(deps: SearchDependencies, *, openapi_enabled: bool = False) -> FastAPI:
    """`deps` のサービスを、ルーターに個別に渡して組み立てる。"""
    app = FastAPI(
        title=OPENAPI_TITLE,
        version=OPENAPI_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=OPENAPI_PATH if openapi_enabled else None,
        redirect_slashes=False,
        generate_unique_id_function=_operation_id_of,
        # パスはマウント位置からの相対(`/documents`)なので、`servers` に位置を書く。FastAPI は
        # 公開時だけ `root_path` を足し、書き出しには足さない(両者が食い違う)ので、固定する。
        servers=[{"url": SEARCH_API_PREFIX}],
        root_path_in_servers=False,
    )
    app.include_router(
        create_search_router(
            document_search=deps.document_search,
            document_fetch=deps.document_fetch,
            source_list=deps.source_list,
        )
    )
    _install_openapi_adjustment(app)
    return app
