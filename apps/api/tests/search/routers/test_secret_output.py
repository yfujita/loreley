"""機密(`q`・`source_ids`・`document_id`・本文)が、アクセスログ・4xx の応答・エラー応答・ログに
出ないこと(SC 11.2・13.5。SAA-K-6)。

センチネル値を入力に仕込み、200・400・404・503・500 のそれぞれで、応答の本文(エラー応答のとき)と
サーバー側のログ記録(DEBUG まで。引数・`extra`・例外を含む)に出ないことを確かめる。SEP-01 の 200
は `q`・`source_ids` を応答にエコーしないので、応答の本文も見る。SEP-02 の 200 は本文・`document_id`
を持つので、応答の本文は対象にしない(ログだけを見る)。

例外: SEP-02 の形の異常の ERROR ログだけは、索引の `_id`(`document_id`)を出す(S 2.6)。そのテスト
では、`document_id` ではなく本文のセンチネルだけを見る。
"""

import logging
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.fakes.in_memory_readers import SEARCH_UNAVAILABLE, STORE_UNAVAILABLE, InMemoryReaders
from tests.log_records import server_side_records
from tests.search.factories import (
    HIGHLIGHT_MARKS,
    SEARCH_PREFIX,
    marked,
    scored_hit,
    script_search,
)
from tests.secret_assertions import assert_secret_absent

Q_SENTINEL = "SENTINEL-Q-KEYWORD"
SOURCE_ID_SENTINEL = "SENTINEL-SOURCE-ID"
# 64 桁の小文字 16 進(形式として正しい `document_id`)。
DOCUMENT_ID_SENTINEL = "feedc0de" * 8
BODY_SENTINEL = "SENTINEL-BODY-TEXT"
# ハイライトの目印(SC 11.2)。応答・ログに出ない(OpenSearch への要求の本文にだけ入る)。
MARK_SECRETS = (HIGHLIGHT_MARKS.start, HIGHLIGHT_MARKS.end, "0123456789abcdef")

ALL_SENTINELS = (Q_SENTINEL, SOURCE_ID_SENTINEL, DOCUMENT_ID_SENTINEL, BODY_SENTINEL)

DOCUMENTS = f"{SEARCH_PREFIX}/documents"
DOCUMENT = f"{DOCUMENTS}/{DOCUMENT_ID_SENTINEL}"
SOURCES = f"{SEARCH_PREFIX}/sources"

SEARCH_PARAMS = [("q", Q_SENTINEL), ("source_ids", SOURCE_ID_SENTINEL)]


def seed_document(readers: InMemoryReaders, **fields: Any) -> None:
    stored: dict[str, Any] = {
        "source_id": SOURCE_ID_SENTINEL,
        "title": "表題",
        "index_status": "indexed",
        "content": BODY_SENTINEL,
        "truncated": False,
    }
    stored.update(fields)
    readers.put_document(DOCUMENT_ID_SENTINEL, **stored)


class Case:
    """1 つの要求。`secrets` は、応答の本文(エラーのとき)とログに出てはならない値。"""

    def __init__(
        self,
        name: str,
        *,
        url: str,
        status: int,
        secrets: tuple[str, ...],
        params: list[tuple[str, str]] | None = None,
        seed: Callable[[InMemoryReaders], None] | None = None,
        check_response: bool = True,
    ) -> None:
        self.name = name
        self.url = url
        self.params = params
        self.status = status
        self.secrets = secrets
        self.seed = seed
        self.check_response = check_response

    def __repr__(self) -> str:
        return self.name


def seed_nothing(readers: InMemoryReaders) -> None:
    del readers


def search_ok(readers: InMemoryReaders) -> None:
    script_search(readers, [scored_hit(highlight=[marked("前", "断片", "後")])], total=1)


def search_failed(readers: InMemoryReaders) -> None:
    readers.behavior.inject("documents.search", SEARCH_UNAVAILABLE)


def search_bug(readers: InMemoryReaders) -> None:
    # 想定外の例外のメッセージに入力値が入っていても、応答・ログには出ない(外側が固定文にする)。
    readers.behavior.inject("documents.search", RuntimeError(f"bug {Q_SENTINEL}"))


def fetch_failed(readers: InMemoryReaders) -> None:
    readers.behavior.inject("documents.get", SEARCH_UNAVAILABLE)


def fetch_failed_with_a_document(readers: InMemoryReaders) -> None:
    seed_document(readers)
    fetch_failed(readers)


def fetch_bug(readers: InMemoryReaders) -> None:
    readers.behavior.inject("documents.get", RuntimeError(f"bug {DOCUMENT_ID_SENTINEL}"))


def sources_failed(readers: InMemoryReaders) -> None:
    readers.put_source(SOURCE_ID_SENTINEL, connector_type="file_system")
    readers.refresh_search()
    readers.behavior.inject("sources.list_all", STORE_UNAVAILABLE)


CASES = [
    # SEP-01
    Case(
        "search-200",
        url=DOCUMENTS,
        params=SEARCH_PARAMS,
        status=200,
        secrets=(Q_SENTINEL, SOURCE_ID_SENTINEL, *MARK_SECRETS),
        seed=search_ok,
    ),
    Case(
        "search-400",
        url=DOCUMENTS,
        params=[*SEARCH_PARAMS, ("limit", Q_SENTINEL), ("offset", f"-{SOURCE_ID_SENTINEL}")],
        status=400,
        secrets=(Q_SENTINEL, SOURCE_ID_SENTINEL),
    ),
    Case(
        "search-400-format",
        url=DOCUMENTS,
        params=[("q", Q_SENTINEL * 30), ("source_ids", f"{SOURCE_ID_SENTINEL} x")],
        status=400,
        secrets=(Q_SENTINEL, SOURCE_ID_SENTINEL),
    ),
    Case(
        "search-503",
        url=DOCUMENTS,
        params=SEARCH_PARAMS,
        status=503,
        secrets=(Q_SENTINEL, SOURCE_ID_SENTINEL, *MARK_SECRETS),
        seed=search_failed,
    ),
    Case(
        "search-500",
        url=DOCUMENTS,
        params=SEARCH_PARAMS,
        status=500,
        secrets=(Q_SENTINEL, SOURCE_ID_SENTINEL, *MARK_SECRETS),
        seed=search_bug,
    ),
    # SEP-02
    # 200 は応答に本文・`document_id` が入るので、応答の本文は見ない
    Case(
        "fetch-200",
        url=DOCUMENT,
        status=200,
        secrets=(DOCUMENT_ID_SENTINEL, BODY_SENTINEL),
        seed=seed_document,
        check_response=False,
    ),
    Case(
        "fetch-400",
        url=DOCUMENT,
        params=[("offset", BODY_SENTINEL), ("max_length", f"-{BODY_SENTINEL}")],
        status=400,
        secrets=(DOCUMENT_ID_SENTINEL, BODY_SENTINEL),
        seed=seed_document,
    ),
    Case(
        "fetch-400-document-id",
        url=f"{DOCUMENTS}/{DOCUMENT_ID_SENTINEL.upper()}",
        status=400,
        secrets=(DOCUMENT_ID_SENTINEL, DOCUMENT_ID_SENTINEL.upper()),
        seed=seed_document,
    ),
    Case(
        "fetch-404",
        url=DOCUMENT,
        status=404,
        secrets=(DOCUMENT_ID_SENTINEL,),
    ),
    Case(
        "fetch-503",
        url=DOCUMENT,
        status=503,
        secrets=(DOCUMENT_ID_SENTINEL, BODY_SENTINEL),
        seed=fetch_failed_with_a_document,
    ),
    Case(
        "fetch-500",
        url=DOCUMENT,
        status=500,
        secrets=(DOCUMENT_ID_SENTINEL, BODY_SENTINEL),
        seed=fetch_bug,
    ),
    # SEP-03
    Case(
        "sources-400",
        url=SOURCES,
        params=[("q", Q_SENTINEL), ("source_ids", SOURCE_ID_SENTINEL)],
        status=400,
        secrets=(Q_SENTINEL, SOURCE_ID_SENTINEL),
    ),
    Case(
        "sources-503",
        url=SOURCES,
        status=503,
        secrets=(SOURCE_ID_SENTINEL,),
        seed=sources_failed,
    ),
]


@pytest.mark.parametrize("case", CASES, ids=repr)
def test_the_sentinels_are_in_neither_the_error_response_nor_any_log_record(
    client: TestClient, readers: InMemoryReaders, caplog: pytest.LogCaptureFixture, case: Case
) -> None:
    caplog.set_level(logging.DEBUG)
    if case.seed is not None:
        case.seed(readers)

    response = client.get(case.url, params=case.params)

    assert response.status_code == case.status
    for secret in case.secrets:
        assert_secret_absent(
            secret,
            response_text=response.text if case.check_response else "",
            records=caplog.records,
        )


def test_the_access_log_has_the_route_template_and_never_the_real_path_or_the_query(
    client: TestClient, readers: InMemoryReaders, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    seed_document(readers)
    script_search(readers, [], total=0)

    client.get(DOCUMENTS, params=SEARCH_PARAMS)
    client.get(DOCUMENT, params={"offset": "1"})
    client.get(f"{DOCUMENTS}/NOT-AN-ID-SENTINEL")

    lines = [r.getMessage() for r in caplog.records if r.name == "loreley_api.access"]
    assert [line.rsplit(" ", 1)[0] for line in lines] == [
        "GET /api/search/v1/documents 200",
        "GET /api/search/v1/documents/{document_id} 200",
        "GET /api/search/v1/documents/{document_id} 400",
    ]
    for line in lines:
        assert not any(secret in line for secret in ALL_SENTINELS)
        assert "NOT-AN-ID-SENTINEL" not in line
        assert "offset" not in line


def test_the_error_log_of_an_unreadable_document_never_has_the_body(
    client: TestClient, readers: InMemoryReaders, caplog: pytest.LogCaptureFixture
) -> None:
    """`document_id`・`source_id`・項目名だけを出す ERROR ログ(S 2.6)。本文は出さない。"""
    caplog.set_level(logging.DEBUG)
    # `index_status` が読めない(型違い)。本文は文字列だが、形の異常として 503 になる。
    seed_document(readers, index_status=123)

    response = client.get(DOCUMENT)

    assert response.status_code == 503
    assert_secret_absent(BODY_SENTINEL, response_text=response.text, records=caplog.records)
    assert_secret_absent(DOCUMENT_ID_SENTINEL, response_text=response.text)
    errors = [r for r in server_side_records(caplog.records) if r.levelno >= logging.ERROR]
    assert len(errors) == 1


def test_a_search_hit_without_required_fields_is_logged_without_the_query(
    client: TestClient, readers: InMemoryReaders, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    script_search(
        readers,
        [scored_hit(source_id=None, title=BODY_SENTINEL, highlight=[BODY_SENTINEL])],
        total=1,
    )

    response = client.get(DOCUMENTS, params=SEARCH_PARAMS)

    assert response.status_code == 200
    assert response.json()["items"] == []
    for secret in (Q_SENTINEL, SOURCE_ID_SENTINEL, BODY_SENTINEL):
        assert_secret_absent(secret, records=caplog.records)
