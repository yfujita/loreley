"""HTTP の表記の検査(`request_input.py`。S 2.4。SC 13.5)。

整数の表記は生の文字列ごとに判定する。パラメータの重複は最後の値(`source_ids` だけ繰り返しを
受ける)。未知のパラメータは出現順に 1 回ずつ。値の規則(範囲・形式)そのものは
`tests/search/criteria` が確かめる。
"""

from typing import Any

import anyio
import pytest
from fastapi.testclient import TestClient
from starlette.types import ASGIApp

from loreley_api.search import create_search_app
from loreley_api.search.query.builder import build_search_body
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.fakes.principals import PrincipalLayer
from tests.search.factories import (
    ALL_SOURCES,
    DOCUMENT_ID,
    HIGHLIGHT_MARKS,
    SEARCH_PREFIX,
    errors_of,
    make_search_dependencies,
    search_criteria,
)

DOCUMENTS = f"{SEARCH_PREFIX}/documents"
DOCUMENT = f"{DOCUMENTS}/{DOCUMENT_ID}"
SOURCES = f"{SEARCH_PREFIX}/sources"

# 半角の 10 進数字だけ(先頭の `0` は許す)。これ以外は、桁数や値に関係なく `type`(S 2.4)。
NOT_INTEGERS = [
    "+1",
    " 1",
    "1 ",
    "1_0",
    "1.0",
    "1e3",
    "0x10",
    "--1",
    "\uff11",  # 全角数字
    "",
    "1\n",  # 末尾の改行も不一致(全体一致)
    "\u0661",  # アラビア・インド数字
]


def sent_body(readers: InMemoryReaders) -> dict[str, Any]:
    [body] = readers.documents.requested_bodies
    return dict(body)


# --- 整数の表記(S 2.4) ---


@pytest.mark.parametrize("raw", NOT_INTEGERS)
@pytest.mark.parametrize("name", ["limit", "offset"])
def test_a_non_integer_notation_is_a_type_violation_on_the_search(
    client: TestClient, readers: InMemoryReaders, name: str, raw: str
) -> None:
    response = client.get(DOCUMENTS, params={name: raw})

    assert errors_of(response) == [{"field": name, "reason": "type"}]
    assert readers.behavior.calls == []


@pytest.mark.parametrize("raw", NOT_INTEGERS)
@pytest.mark.parametrize("name", ["offset", "max_length"])
def test_a_non_integer_notation_is_a_type_violation_on_the_fetch(
    client: TestClient, readers: InMemoryReaders, name: str, raw: str
) -> None:
    response = client.get(DOCUMENT, params={name: raw})

    assert errors_of(response) == [{"field": name, "reason": "type"}]
    assert readers.behavior.calls == []


def test_a_plus_sign_in_a_raw_query_is_a_space_and_so_a_type_violation(
    client: TestClient,
) -> None:
    """`limit=+1` を符号つきの 1 として読まない(URL では `+` は空白)。"""
    assert errors_of(client.get(f"{DOCUMENTS}?limit=+1")) == [{"field": "limit", "reason": "type"}]
    assert errors_of(client.get(f"{DOCUMENTS}?limit=%2B1")) == [
        {"field": "limit", "reason": "type"}
    ]


@pytest.mark.parametrize(
    ("raw", "expected_limit"), [("010", 10), ("0001", 1), ("00000000000000000000100", 100)]
)
def test_leading_zeros_are_an_integer(client: TestClient, raw: str, expected_limit: int) -> None:
    response = client.get(DOCUMENTS, params={"limit": raw})

    assert response.status_code == 200
    assert response.json()["limit"] == expected_limit


def test_a_huge_number_is_a_range_violation_and_not_a_type_violation(
    client: TestClient,
) -> None:
    """int64 を超える値は、桁数が多くても `range`(S 2.4)。"""
    huge = "9" * 400

    assert errors_of(client.get(DOCUMENTS, params={"offset": huge})) == [
        {"field": "offset", "reason": "range"}
    ]
    assert errors_of(client.get(DOCUMENTS, params={"limit": huge})) == [
        {"field": "limit", "reason": "range"}
    ]
    assert errors_of(client.get(DOCUMENT, params={"max_length": huge, "offset": f"-{huge}"})) == [
        {"field": "offset", "reason": "range"},
        {"field": "max_length", "reason": "range"},
    ]


def test_int64_max_is_accepted_as_a_fetch_offset_and_one_more_is_a_range_violation(
    client: TestClient, readers: InMemoryReaders
) -> None:
    readers.put_document(
        DOCUMENT_ID, source_id="docs", index_status="indexed", content="本文", truncated=False
    )

    ok = client.get(DOCUMENT, params={"offset": "9223372036854775807"})

    assert ok.status_code == 200
    assert (ok.json()["content"], ok.json()["next_offset"]) == ("", None)
    assert errors_of(client.get(DOCUMENT, params={"offset": "9223372036854775808"})) == [
        {"field": "offset", "reason": "range"}
    ]


# --- パラメータの重複 ---


def test_a_repeated_parameter_other_than_source_ids_uses_the_last_value(
    client: TestClient,
) -> None:
    assert client.get(DOCUMENTS, params=[("limit", "5"), ("limit", "7")]).json()["limit"] == 7
    assert client.get(DOCUMENTS, params=[("offset", "5"), ("offset", "7")]).json()["offset"] == 7


def test_only_the_last_value_is_validated(client: TestClient) -> None:
    assert client.get(DOCUMENTS, params=[("limit", "abc"), ("limit", "5")]).status_code == 200
    assert errors_of(client.get(DOCUMENTS, params=[("limit", "5"), ("limit", "abc")])) == [
        {"field": "limit", "reason": "type"}
    ]


def test_a_repeated_q_uses_the_last_value(client: TestClient, readers: InMemoryReaders) -> None:
    client.get(DOCUMENTS, params=[("q", "最初"), ("q", "最後")])

    assert sent_body(readers) == build_search_body(
        search_criteria(keyword="最後"), HIGHLIGHT_MARKS, ALL_SOURCES
    )


def test_a_repeated_fetch_parameter_uses_the_last_value(
    client: TestClient, readers: InMemoryReaders
) -> None:
    readers.put_document(
        DOCUMENT_ID, source_id="docs", index_status="indexed", content="0123456789", truncated=False
    )

    body = client.get(DOCUMENT, params=[("max_length", "1"), ("max_length", "3")]).json()

    assert body["content"] == "012"


def test_source_ids_accepts_repetition_and_keeps_the_order_and_the_duplicates(
    client: TestClient, readers: InMemoryReaders
) -> None:
    client.get(DOCUMENTS, params=[("source_ids", "b"), ("source_ids", "a"), ("source_ids", "b")])

    expected = build_search_body(
        search_criteria(source_ids=("b", "a", "b")), HIGHLIGHT_MARKS, ALL_SOURCES
    )
    assert sent_body(readers) == expected


def test_source_ids_are_not_split_at_commas(client: TestClient, readers: InMemoryReaders) -> None:
    response = client.get(DOCUMENTS, params={"source_ids": "a,b"})

    assert errors_of(response) == [{"field": "source_ids[0]", "reason": "format"}]
    assert readers.behavior.calls == []


def test_the_source_ids_count_includes_duplicates(client: TestClient) -> None:
    response = client.get(DOCUMENTS, params=[("source_ids", "same")] * 51)

    assert errors_of(response) == [{"field": "source_ids", "reason": "range"}]
    assert client.get(DOCUMENTS, params=[("source_ids", "same")] * 50).status_code == 200


# --- 未知のパラメータ ---


def test_unknown_parameters_are_listed_once_each_in_the_order_of_appearance(
    client: TestClient,
) -> None:
    response = client.get(
        DOCUMENTS,
        params=[("zeta", "1"), ("q", "x"), ("alpha", "1"), ("zeta", "2"), ("limit", "abc")],
    )

    assert errors_of(response) == [
        {"field": "zeta", "reason": "unknown_field"},
        {"field": "alpha", "reason": "unknown_field"},
        {"field": "limit", "reason": "type"},
    ]


def test_the_unknown_parameters_of_the_fetch_are_checked_after_the_path_and_before_the_query(
    client: TestClient,
) -> None:
    response = client.get(
        f"{DOCUMENTS}/ABC", params=[("sort", "x"), ("max_length", "0"), ("offset", "a")]
    )

    assert errors_of(response) == [
        {"field": "document_id", "reason": "format"},
        {"field": "sort", "reason": "unknown_field"},
        {"field": "offset", "reason": "type"},
        {"field": "max_length", "reason": "range"},
    ]


def test_a_name_that_comes_from_the_input_is_escaped_and_truncated(client: TestClient) -> None:
    response = client.get(DOCUMENTS, params=[("a\nb", "1"), ("z" * 300, "1")])

    assert errors_of(response) == [
        {"field": "a\\nb", "reason": "unknown_field"},
        {"field": "z" * 100, "reason": "unknown_field"},
    ]


def test_the_fetch_does_not_accept_the_search_parameters(client: TestClient) -> None:
    response = client.get(DOCUMENT, params={"q": "x", "limit": "1", "source_ids": "a"})

    assert errors_of(response) == [
        {"field": "q", "reason": "unknown_field"},
        {"field": "limit", "reason": "unknown_field"},
        {"field": "source_ids", "reason": "unknown_field"},
    ]


def test_the_sources_accept_no_parameter(client: TestClient, readers: InMemoryReaders) -> None:
    response = client.get(SOURCES, params=[("limit", "1"), ("q", "x"), ("limit", "2")])

    assert errors_of(response) == [
        {"field": "limit", "reason": "unknown_field"},
        {"field": "q", "reason": "unknown_field"},
    ]
    assert readers.behavior.calls == []


# --- document_id(パス) ---


@pytest.mark.parametrize(
    "document_id",
    ["A" * 64, "a" * 63, "a" * 65, "g" * 64, "ABC", f"{'a' * 63}%20"],
)
def test_a_malformed_document_id_is_a_400_and_never_a_404(
    client: TestClient, readers: InMemoryReaders, document_id: str
) -> None:
    response = client.get(f"{DOCUMENTS}/{document_id}")

    assert errors_of(response) == [{"field": "document_id", "reason": "format"}]
    assert readers.behavior.calls == []


def test_a_newline_in_the_document_id_never_reaches_the_service_but_is_a_not_found_path(
    client: TestClient, readers: InMemoryReaders
) -> None:
    """観測の固定: パスに改行(`%0A`)があると、マウントのルート(`.*`)が改行を含められず、
    `document_id` の検査まで届かない。400 `invalid_request` ではなく、JSON の 404 `not_found`。

    Admin API も同じ(Starlette の `Mount` の挙動)。OpenSearch には届かず、値は応答に出ない。
    """
    response = client.get(f"{DOCUMENTS}/{'a' * 63}%0A")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert readers.behavior.calls == []


def test_a_valid_looking_document_id_that_does_not_exist_is_a_404(client: TestClient) -> None:
    response = client.get(f"{DOCUMENTS}/{'0123456789abcdef' * 4}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "document_not_found"


# --- リクエスト本文 ---


def test_the_request_body_of_a_get_is_ignored(client: TestClient) -> None:
    response = client.request(
        "GET", DOCUMENTS, content=b'{"limit": "abc", "q": 1}', headers={"content-type": "text/json"}
    )

    assert response.status_code == 200
    assert response.json()["limit"] == 10


# --- 不正な UTF-8 のパーセント符号化(SAPI-U-12 (a)・SAA-U-9) ---


def test_invalid_utf8_percent_encoding_in_q_is_replaced_by_the_replacement_character(
    client: TestClient, readers: InMemoryReaders
) -> None:
    """Starlette は不正な UTF-8 の列を U+FFFD に置換する(エラーにも 500 にもしない)。

    `q` は置換後の文字列がそのまま検索語になる(`%FF%FE` → `\\ufffd\\ufffd`)。
    落ちたときは契約の変更ではなく、依存の挙動の観測の更新で足りる
    (0011 の観測。S の契約は応答に値が出ないこと)。
    """
    response = client.get(f"{DOCUMENTS}?q=%FF%FE")

    assert response.status_code == 200
    assert sent_body(readers) == build_search_body(
        search_criteria(keyword="��"), HIGHLIGHT_MARKS, ALL_SOURCES
    )


def test_invalid_utf8_percent_encoding_in_source_ids_is_a_format_violation(
    client: TestClient, readers: InMemoryReaders
) -> None:
    response = client.get(f"{DOCUMENTS}?source_ids=ok&source_ids=%FF")

    assert errors_of(response) == [{"field": "source_ids[1]", "reason": "format"}]
    assert "�" not in response.text
    assert readers.behavior.calls == []


def test_a_lone_surrogate_in_percent_encoding_is_replaced_and_never_reaches_the_json(
    client: TestClient,
) -> None:
    """`%ED%A0%80`(UTF-8 では不正な、サロゲートの符号化)も置換される。応答の JSON が壊れない。

    落ちたときは契約の変更ではなく、依存の挙動の観測の更新で足りる
    (0011 の観測。S の契約は応答に値が出ないこと)。
    """
    response = client.get(f"{DOCUMENTS}?%ED%A0%80=1")

    assert errors_of(response) == [{"field": "�" * 3, "reason": "unknown_field"}]


@pytest.mark.anyio
async def test_raw_non_ascii_bytes_in_the_query_are_decoded_as_latin1_by_starlette(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    """観測の固定: パーセント符号化されていない UTF-8 のバイトは、Latin-1 として読まれる(文字化け)。

    Starlette の `QueryParams` は、クエリ文字列のバイト列を Latin-1 で復号してから `%` を外す。
    ブラウザ・HTTP クライアントは非 ASCII をパーセント符号化するので通常は起きないが、符号化せずに
    送る `curl 'http://…/documents?q=経費'` のようなリクエストでは、`q` が文字化けして検索される。
    Search API 側では直さない(Starlette の挙動。設計書の確認事項 SAPI-U-12 (a) の報告に載せる)。
    落ちたときは契約の変更ではなく、依存の挙動の観測の更新で足りる
    (0011 の観測。S の契約は応答に値が出ないこと)。
    """
    app = create_search_app(make_search_dependencies(readers, inline_runner))

    status = await asgi_get(PrincipalLayer(app), "/documents", "q=経費".encode())

    assert status == 200
    expected_keyword = "経費".encode().decode("latin-1")
    assert sent_body(readers) == build_search_body(
        search_criteria(keyword=expected_keyword), HIGHLIGHT_MARKS, ALL_SOURCES
    )


async def asgi_get(app: ASGIApp, path: str, raw_query: bytes) -> int:
    """クエリ文字列のバイト列をそのまま ASGI のスコープに渡す(HTTP クライアントを通さない)。"""
    sent: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": raw_query,
        "root_path": "",
        "headers": [(b"host", b"testserver")],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }
    with anyio.fail_after(10):
        await app(scope, receive, send)  # type: ignore[arg-type]
    [start] = [message for message in sent if message["type"] == "http.response.start"]
    return int(start["status"])
