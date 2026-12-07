"""Search API の OpenAPI(A 5.4。SD' 4.2・8)。

型生成の入力として使える内容かを確かめる: 3 操作の `operationId`・タグ・エラー応答、422 がないこと、
自前で検査するクエリパラメータの型(整数・文字列の配列)、構造(参照先がある)。期待値は S の各 EP の
表から書いた。調整(`_adjust_openapi`)は Admin の関数を import せず複製したものなので、冪等性・
失敗後の再試行をここで固定する。書き出し(`openapi_export`)のテストもここに置く。
"""

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from fastapi import FastAPI

from loreley_api.search import app as app_module
from loreley_api.search import create_search_app
from loreley_api.search.openapi_export import (
    _Unconnected,
    build_openapi_schema,
    main,
    render_openapi_json,
)
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.openapi_structure import iter_operations, structure_problems
from tests.search.factories import make_search_dependencies

ERROR_RESPONSE_REF = "#/components/schemas/ErrorResponse"
JSON = "application/json"
ERROR_CODE_PREFIX = "error.code: "
SOURCE_DIRECTORY = Path(__file__).resolve().parents[2] / "src"


class ExpectedOperation(NamedTuple):
    """S の各 EP の記述から手書きした、操作ごとの期待値(実装から導かない)。"""

    operation_id: str
    method: str
    path: str
    tag: str
    ok_response: str
    # 宣言するエラーの「ステータス → `error.code` の集合」(S 3.6・4.5・5.3 の表)。
    error_codes: dict[int, set[str]]


OPERATIONS: dict[str, ExpectedOperation] = {
    "SEP-01": ExpectedOperation(
        "search_documents",
        "get",
        "/documents",
        "documents",
        "DocumentSearchResponse",
        {400: {"invalid_request"}, 503: {"unavailable"}},
    ),
    "SEP-02": ExpectedOperation(
        "fetch_document",
        "get",
        "/documents/{document_id}",
        "documents",
        "DocumentContentResponse",
        {400: {"invalid_request"}, 404: {"document_not_found"}, 503: {"unavailable"}},
    ),
    "SEP-03": ExpectedOperation(
        "list_search_sources",
        "get",
        "/sources",
        "sources",
        "SearchSourceListResponse",
        {400: {"invalid_request"}, 503: {"unavailable"}},
    ),
}
ENDPOINTS = list(OPERATIONS)


def fresh_app() -> FastAPI:
    return create_search_app(make_search_dependencies(InMemoryReaders(), InlineRunner()))


@pytest.fixture(scope="module")
def schema() -> dict[str, Any]:
    return fresh_app().openapi()


def operation_of(schema: dict[str, Any], endpoint: str) -> dict[str, Any]:
    expected = OPERATIONS[endpoint]
    return schema["paths"][expected.path][expected.method]


def declared_codes_of(response: dict[str, Any]) -> set[str]:
    """説明文の `error.code: a, b` を、集合にする。"""
    description: str = response["description"]
    assert ERROR_CODE_PREFIX in description, description
    return set(description.split(ERROR_CODE_PREFIX, 1)[1].split(", "))


def query_parameters_of(schema: dict[str, Any], endpoint: str) -> dict[str, dict[str, Any]]:
    parameters = operation_of(schema, endpoint).get("parameters", [])
    return {parameter["name"]: parameter for parameter in parameters if parameter["in"] == "query"}


# --- 3 操作がそろう ---


def test_exactly_the_three_operations_of_sep_01_to_sep_03_are_listed(
    schema: dict[str, Any],
) -> None:
    listed = {(method, path) for method, path, _ in iter_operations(schema)}

    assert listed == {(expected.method, expected.path) for expected in OPERATIONS.values()}
    assert len(listed) == 3


def test_the_structure_is_valid(schema: dict[str, Any]) -> None:
    assert structure_problems(schema) == []


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_the_operation_id_is_the_function_name(schema: dict[str, Any], endpoint: str) -> None:
    """パスや HTTP メソッドを含まない安定した名前(生成物の名前が版で揺れない。A 5.4)。"""
    assert operation_of(schema, endpoint)["operationId"] == OPERATIONS[endpoint].operation_id


def test_the_operation_ids_are_unique(schema: dict[str, Any]) -> None:
    operation_ids = [operation["operationId"] for _, _, operation in iter_operations(schema)]

    assert len(operation_ids) == len(set(operation_ids)) == 3


# --- タグ ---


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_every_operation_has_exactly_one_tag_decided_by_its_resource(
    schema: dict[str, Any], endpoint: str
) -> None:
    assert operation_of(schema, endpoint)["tags"] == [OPERATIONS[endpoint].tag]


def test_the_operations_use_only_the_two_tags(schema: dict[str, Any]) -> None:
    used = {tag for _, _, operation in iter_operations(schema) for tag in operation["tags"]}

    assert used == {"documents", "sources"}


# --- エラー応答: 422 を宣言せず、400 などは共通のエラースキーマ ---


def test_no_operation_declares_422_and_its_schemas_are_removed(schema: dict[str, Any]) -> None:
    """基盤は検証エラーを 400 に変えるので、FastAPI が足す 422 は実際の応答と食い違う。"""
    for method, path, operation in iter_operations(schema):
        assert "422" not in operation["responses"], f"{method} {path}"
    assert "HTTPValidationError" not in schema["components"]["schemas"]
    assert "ValidationError" not in schema["components"]["schemas"]


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_every_operation_declares_the_400_with_the_common_error_schema(
    schema: dict[str, Any], endpoint: str
) -> None:
    response = operation_of(schema, endpoint)["responses"]["400"]

    assert response["content"][JSON]["schema"] == {"$ref": ERROR_RESPONSE_REF}
    assert "invalid_request" in response["description"]


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_the_declared_errors_are_those_of_the_endpoint_in_s(
    schema: dict[str, Any], endpoint: str
) -> None:
    """ステータスだけでなく、ステータスごとの `error.code` も S と一致する。"""
    operation = operation_of(schema, endpoint)
    expected = OPERATIONS[endpoint].error_codes

    declared_statuses = {int(status) for status in operation["responses"] if int(status) >= 400}
    assert declared_statuses == set(expected)
    for status, codes in expected.items():
        response = operation["responses"][str(status)]
        assert response["content"][JSON]["schema"] == {"$ref": ERROR_RESPONSE_REF}
        assert declared_codes_of(response) == codes, f"{endpoint} {status}"


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_the_success_response_is_the_200_with_the_response_model(
    schema: dict[str, Any], endpoint: str
) -> None:
    responses = operation_of(schema, endpoint)["responses"]

    assert {int(status) for status in responses if int(status) < 400} == {200}
    assert responses["200"]["content"][JSON]["schema"] == {
        "$ref": f"#/components/schemas/{OPERATIONS[endpoint].ok_response}"
    }


def test_the_error_schema_is_the_common_format_of_a_5_2(schema: dict[str, Any]) -> None:
    components = schema["components"]["schemas"]

    assert components["ErrorResponse"]["required"] == ["error"]
    assert set(components["ErrorBody"]["required"]) == {"code", "message", "retryable"}
    assert "details" not in components["ErrorBody"]["required"]
    assert components["ErrorBody"]["properties"]["code"]["type"] == "string"
    assert components["ErrorDetails"]["required"] == ["errors"]
    assert set(components["FieldError"]["required"]) == {"field", "reason"}
    assert components["Reason"]["enum"] == ["type", "format", "range", "unknown_field"]


# --- クエリパラメータ: 自前で検査するものを、契約の型にする ---


def test_the_search_query_parameters_have_the_contract_types(schema: dict[str, Any]) -> None:
    parameters = query_parameters_of(schema, "SEP-01")

    assert set(parameters) == {"q", "source_ids", "limit", "offset"}
    assert parameters["q"]["schema"] == {"title": "Q", "type": "string"}
    assert parameters["source_ids"]["schema"] == {
        "title": "Source Ids",
        "type": "array",
        "items": {"type": "string"},
    }
    assert parameters["limit"]["schema"] == {"title": "Limit", "type": "integer", "default": 10}
    assert parameters["offset"]["schema"] == {"title": "Offset", "type": "integer", "default": 0}
    assert all(parameter["required"] is False for parameter in parameters.values())


def test_the_fetch_query_parameters_have_the_contract_types(schema: dict[str, Any]) -> None:
    parameters = query_parameters_of(schema, "SEP-02")

    assert set(parameters) == {"offset", "max_length"}
    assert parameters["offset"]["schema"] == {"title": "Offset", "type": "integer", "default": 0}
    assert parameters["max_length"]["schema"] == {
        "title": "Max Length",
        "type": "integer",
        "default": 10_000,
    }
    assert all(parameter["required"] is False for parameter in parameters.values())


def test_no_query_parameter_is_nullable_in_the_schema(schema: dict[str, Any]) -> None:
    """省略できるかは `required` が表す。`null` を許す型にしない(`anyOf` が残っていない)。"""
    for endpoint in ENDPOINTS:
        for name, parameter in query_parameters_of(schema, endpoint).items():
            assert "anyOf" not in parameter["schema"], f"{endpoint} {name}"


def test_the_document_id_is_a_required_path_parameter(schema: dict[str, Any]) -> None:
    parameters = operation_of(schema, "SEP-02")["parameters"]

    [path_parameter] = [parameter for parameter in parameters if parameter["in"] == "path"]
    assert path_parameter["name"] == "document_id"
    assert path_parameter["required"] is True
    assert path_parameter["schema"]["type"] == "string"


def test_the_sources_operation_has_no_parameter(schema: dict[str, Any]) -> None:
    assert "parameters" not in operation_of(schema, "SEP-03")


# --- 応答のスキーマ: 項目を省略せず、`null` 可の項目は S のとおり ---

SEARCH_ITEM_KEYS = [
    "document_id",
    "source_id",
    "title",
    "digest",
    "summary",
    "url",
    "path",
    "index_status",
    "source_updated_at",
    "score",
]
SEARCH_ITEM_NULLABLE = {"summary", "url", "path", "source_updated_at", "score"}
CONTENT_KEYS = [
    "document_id",
    "source_id",
    "title",
    "url",
    "path",
    "index_status",
    "content",
    "offset",
    "length",
    "total_length",
    "next_offset",
    "truncated",
]
CONTENT_NULLABLE = {"url", "path", "content", "total_length", "next_offset"}
SOURCE_KEYS = [
    "source_id",
    "connector_type",
    "description",
    "status",
    "document_count",
    "last_crawl",
    "last_completed_at",
]
SOURCE_NULLABLE = {"description", "last_crawl", "last_completed_at"}
LAST_CRAWL_KEYS = ["status", "started_at", "finished_at"]


def is_nullable(property_schema: dict[str, Any]) -> bool:
    return {"type": "null"} in property_schema.get("anyOf", [])


@pytest.mark.parametrize(
    ("component", "keys", "nullable"),
    [
        ("DocumentSearchItem", SEARCH_ITEM_KEYS, SEARCH_ITEM_NULLABLE),
        ("DocumentContentResponse", CONTENT_KEYS, CONTENT_NULLABLE),
        ("SearchSourceItem", SOURCE_KEYS, SOURCE_NULLABLE),
        (
            "SearchLastCrawl",
            ["status", "started_at", "finished_at"],
            {"status", "started_at", "finished_at"},
        ),
    ],
)
def test_every_item_is_required_and_exactly_the_null_able_ones_allow_null(
    schema: dict[str, Any], component: str, keys: list[str], nullable: set[str]
) -> None:
    model = schema["components"]["schemas"][component]

    assert list(model["properties"]) == keys
    assert model["required"] == keys
    assert {name for name, prop in model["properties"].items() if is_nullable(prop)} == nullable


def test_the_digest_states_the_maximum_length_in_its_description_and_has_no_max_length(
    schema: dict[str, Any],
) -> None:
    """上限は説明文で伝える。`maxLength` は出さない(応答の検証エラー 500 を避ける。SG3-34)。"""
    digest = schema["components"]["schemas"]["DocumentSearchItem"]["properties"]["digest"]

    assert digest["type"] == "array"
    assert digest["items"] == {"type": "string"}
    assert "300 code points" in digest["description"]
    assert "maxLength" not in json.dumps(schema)
    assert "minLength" not in json.dumps(schema)


def test_the_top_level_items_of_the_responses_are_required(schema: dict[str, Any]) -> None:
    components = schema["components"]["schemas"]

    assert components["DocumentSearchResponse"]["required"] == ["items", "total", "limit", "offset"]
    assert components["SearchSourceListResponse"]["required"] == ["items"]


def test_the_components_are_exactly_the_response_and_error_models(schema: dict[str, Any]) -> None:
    assert set(schema["components"]["schemas"]) == {
        "DocumentContentResponse",
        "DocumentSearchItem",
        "DocumentSearchResponse",
        "ErrorBody",
        "ErrorDetails",
        "ErrorResponse",
        "FieldError",
        "Reason",
        "SearchLastCrawl",
        "SearchSourceItem",
        "SearchSourceListResponse",
    }


# --- 調整(複製した `_adjust_openapi`)の冪等性・失敗後の再試行 ---


def declares_validation_errors(schema: dict[str, Any]) -> bool:
    return any("422" in operation["responses"] for _, _, operation in iter_operations(schema)) or (
        "HTTPValidationError" in schema["components"]["schemas"]
    )


def test_the_raw_fastapi_schema_has_what_the_adjustment_changes() -> None:
    """調整の対象が実際にある(調整のテストが空振りしていない)。"""
    raw_schema = FastAPI.openapi(fresh_app())  # 調整を通さない FastAPI の生成

    assert declares_validation_errors(raw_schema)
    raw_limit = next(
        parameter
        for parameter in raw_schema["paths"]["/documents"]["get"]["parameters"]
        if parameter["name"] == "limit"
    )
    assert "type" not in raw_limit["schema"]  # `string | null` の `anyOf`


def test_the_adjustment_is_idempotent(schema: dict[str, Any]) -> None:
    adjusted_again = copy.deepcopy(schema)

    app_module._adjust_openapi(adjusted_again)

    assert adjusted_again == schema


def test_the_same_schema_object_is_returned_while_it_is_cached() -> None:
    app = fresh_app()

    assert app.openapi() is app.openapi()


def test_a_failed_adjustment_is_retried_and_no_unadjusted_schema_is_ever_returned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """調整が失敗した後の呼び出しで、FastAPI がキャッシュ済みの未調整のスキーマを返さない。

    失敗は呼び出しのたびに伝わる(調整は冪等なので、原因が直れば次の呼び出しで調整される)。
    """
    app = fresh_app()
    real_adjust = app_module._adjust_openapi
    num_calls = 0

    def fail_on_the_first_call(schema: dict[str, Any]) -> None:
        nonlocal num_calls
        num_calls += 1
        if num_calls == 1:
            raise ValueError("OpenAPI query parameter not found: sample")
        real_adjust(schema)

    monkeypatch.setattr(app_module, "_adjust_openapi", fail_on_the_first_call)

    with pytest.raises(ValueError, match="not found"):
        app.openapi()
    retried = app.openapi()

    assert not declares_validation_errors(retried)
    assert query_parameters_of(retried, "SEP-01")["limit"]["schema"]["type"] == "integer"
    assert num_calls == 2


def test_a_failure_that_continues_is_raised_by_every_call(monkeypatch: pytest.MonkeyPatch) -> None:
    app = fresh_app()

    def always_fail(schema: dict[str, Any]) -> None:
        raise ValueError("OpenAPI query parameter not found: sample")

    monkeypatch.setattr(app_module, "_adjust_openapi", always_fail)

    for _ in range(2):
        with pytest.raises(ValueError, match="not found"):
            app.openapi()


def test_the_adjustment_is_applied_again_when_fastapi_regenerates_the_schema() -> None:
    """ルートの追加で FastAPI がスキーマを作り直しても、422 が復活しない。"""
    app = fresh_app()
    assert not declares_validation_errors(app.openapi())

    @app.get("/added-later")
    async def added_later(limit: int) -> dict[str, int]:  # 検証のある引数は、422 を足させる
        return {"limit": limit}

    regenerated = app.openapi()

    assert "/added-later" in regenerated["paths"]
    assert not declares_validation_errors(regenerated)
    assert query_parameters_of(regenerated, "SEP-01")["limit"]["schema"]["type"] == "integer"


def test_the_adjustment_is_not_repeated_while_the_schema_is_cached(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = fresh_app()
    first = app.openapi()

    monkeypatch.setattr(app_module, "_adjust_openapi", lambda schema: pytest.fail("repeated"))

    assert app.openapi() is first


def test_a_parameter_that_the_adjustment_expects_but_is_missing_fails_loudly(
    schema: dict[str, Any],
) -> None:
    """操作やパラメータの名前を変えたときに、反映が黙って外れない。"""
    broken = copy.deepcopy(schema)
    broken["paths"]["/documents"]["get"]["parameters"] = [
        parameter
        for parameter in broken["paths"]["/documents"]["get"]["parameters"]
        if parameter["name"] != "limit"
    ]

    with pytest.raises(ValueError, match="query parameter not found: search_documents limit"):
        app_module._adjust_openapi(broken)


# --- 書き出し(`openapi_export`。SD' 8) ---


def test_it_writes_a_valid_openapi_json_without_any_network_access(
    tmp_path: Path, forbid_network_connections: None
) -> None:
    output_path = tmp_path / "openapi.json"

    main([str(output_path)])

    written = json.loads(output_path.read_text(encoding="utf-8"))
    assert written["openapi"].startswith("3.")
    assert structure_problems(written) == []
    assert len(list(iter_operations(written))) == 3  # SEP-01〜03


def test_two_exports_are_identical_and_the_format_is_stable(tmp_path: Path) -> None:
    first, second = tmp_path / "first.json", tmp_path / "second.json"

    main([str(first)])
    main([str(second)])

    text = first.read_text(encoding="utf-8")
    assert text == second.read_text(encoding="utf-8")
    assert text.endswith("}\n")
    assert text.startswith('{\n  "components"')  # キーを並べ替え、インデントは 2
    parsed = json.loads(text)
    assert text == json.dumps(parsed, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_the_export_matches_the_openapi_of_an_app_built_with_fakes() -> None:
    """書き出しの依存(どこにもつながらない代役)は、OpenAPI の内容を変えない。"""
    assert build_openapi_schema() == fresh_app().openapi()


def test_the_unconnected_stand_in_fails_if_anything_uses_it() -> None:
    """代役が使われたら(OpenAPI の生成がサービスを呼んだら)、黙って通らず失敗する。"""
    with pytest.raises(RuntimeError, match="does not connect anywhere"):
        _Unconnected().list_all()


def test_the_unconnected_stand_in_hides_dunder_attributes_but_fails_on_the_others() -> None:
    """ダンダー名の探索(`copy` など)は `AttributeError`(存在しない)で返し、それ以外は失敗する。"""
    unconnected = _Unconnected()

    assert not hasattr(unconnected, "__deepcopy__")
    assert copy.copy(unconnected) is not None  # `__copy__` の探索で `RuntimeError` にならない
    with pytest.raises(RuntimeError, match="does not connect anywhere"):
        unconnected.name  # noqa: B018


def test_the_export_does_not_depend_on_the_openapi_enabled_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """公開の既定が無効でも、有効でも、書き出しは同じ(SD' 8)。"""
    disabled = render_openapi_json()
    monkeypatch.setenv("LORELEY_API_OPENAPI_ENABLED", "true")

    assert render_openapi_json() == disabled


def run_export_in_a_clean_process(output_path: Path) -> subprocess.CompletedProcess[str]:
    """設定の環境変数を 1 つも渡さない別プロセスで、`python -m` の入口を実行する。"""
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("LORELEY_", "OPENSEARCH_", "CRAWLER_", "INDEXER_"))
    }
    environment["PYTHONPATH"] = str(SOURCE_DIRECTORY)
    return subprocess.run(
        [sys.executable, "-m", "loreley_api.search.openapi_export", str(output_path)],
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_the_module_entry_point_needs_no_required_settings(tmp_path: Path) -> None:
    """`python -m loreley_api.search.openapi_export <出力パス>`。必須の環境変数がなくても動く。"""
    output_path = tmp_path / "openapi.json"

    completed = run_export_in_a_clean_process(output_path)

    assert completed.returncode == 0, completed.stderr
    assert json.loads(output_path.read_text(encoding="utf-8")) == build_openapi_schema()
    assert completed.stdout == ""


def test_the_entry_point_requires_the_output_path_argument() -> None:
    with pytest.raises(SystemExit) as exit_info:
        main([])

    assert exit_info.value.code == 2


def test_the_export_writes_nothing_but_the_given_file(tmp_path: Path) -> None:
    output_path = tmp_path / "openapi.json"

    main([str(output_path)])

    assert [path.name for path in tmp_path.iterdir()] == ["openapi.json"]
