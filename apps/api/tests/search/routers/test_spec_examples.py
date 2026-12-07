"""S の JSON の例(3.7・4.6・5.4 の 15 ブロック)との往復(SC 13.2。SD' 7.3)。

`s_examples.json` は、S の 3.7(SEP-01 の例 1〜6)・4.6(SEP-02 の例 1〜6)・5.4(SEP-03 の例 1〜3)の
JSON ブロックを、そのまま写したもの(キー `sepNN_k` は、章の中での例の順番)。S の例を直したときは、
このファイルも直す(落ちて気づく)。テストは 2 つの向きで確かめる:

1. 応答の DTO を通して、例と同じ JSON になる(型・`null`・キーが S と一致する)。
2. 例の入力(リクエストと索引の状態)を再現してアプリに送ると、例と同じ JSON が返る。
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from loreley_api.common.results import Ok
from loreley_api.search.base.constants import MAX_DIGEST_FRAGMENT_LENGTH
from loreley_api.search.schemas.documents import DocumentContentResponse, DocumentSearchResponse
from loreley_api.search.schemas.errors import ErrorResponse
from loreley_api.search.schemas.sources import SearchSourceListResponse
from tests.fakes.in_memory_readers import SEARCH_UNAVAILABLE, InMemoryReaders
from tests.search.factories import SEARCH_PREFIX, marked, scored_hit, script_search

EXAMPLES: dict[str, Any] = json.loads(
    (Path(__file__).parent / "s_examples.json").read_text(encoding="utf-8")
)

DOCUMENTS = f"{SEARCH_PREFIX}/documents"
SOURCES = f"{SEARCH_PREFIX}/sources"
A1 = "00000000000000000000000000000000000000000000000000000000000000a1"
A3 = "00000000000000000000000000000000000000000000000000000000000000a3"
B1 = "00000000000000000000000000000000000000000000000000000000000000b1"
C1 = "00000000000000000000000000000000000000000000000000000000000000c1"

# 例のキー → 応答の DTO(エラーは共通の `ErrorResponse`)。
MODEL_OF: dict[str, type[BaseModel]] = {
    **dict.fromkeys(["sep01_1", "sep01_2", "sep01_3", "sep01_4"], DocumentSearchResponse),
    **dict.fromkeys(["sep02_1", "sep02_2", "sep02_3", "sep02_4"], DocumentContentResponse),
    **dict.fromkeys(["sep03_1", "sep03_2"], SearchSourceListResponse),
    **dict.fromkeys(["sep01_5", "sep01_6", "sep02_5", "sep02_6", "sep03_3"], ErrorResponse),
}
KEYS = [f"sep01_{n}" for n in range(1, 7)] + [f"sep02_{n}" for n in range(1, 7)]
KEYS += [f"sep03_{n}" for n in range(1, 4)]


def test_there_are_the_15_blocks_of_the_spec() -> None:
    assert sorted(EXAMPLES) == sorted(KEYS)
    assert sorted(MODEL_OF) == sorted(KEYS)


@pytest.mark.parametrize("key", KEYS)
def test_the_example_round_trips_through_the_response_model(key: str) -> None:
    example = EXAMPLES[key]

    # エラーの `details` は、ないときは出さない(`unset` を除く)。
    dumped = MODEL_OF[key].model_validate(example).model_dump(mode="json", exclude_unset=True)

    assert dumped == example


@pytest.mark.parametrize("key", [key for key in KEYS if key.startswith("sep01_")])
def test_every_digest_fragment_of_the_examples_is_within_the_maximum_length(key: str) -> None:
    """S の例の断片は、いずれも最大長(S 2.7)以下(切り出しの対象にならない)。"""
    for item in EXAMPLES[key].get("items", []):
        assert all(len(fragment) <= MAX_DIGEST_FRAGMENT_LENGTH for fragment in item["digest"])


# --- 例の入力を再現する ---


def script_hits_of(readers: InMemoryReaders, example: dict[str, Any]) -> None:
    """例の `items[]` を、`documents.search` の台本のヒットにする(`digest` はハイライト)。

    断片は OpenSearch が返す形(要求の目印つき)にする。API が目印を除いて、例の `digest` に戻る。
    """
    hits = [
        scored_hit(
            item["document_id"],
            highlight=[marked("", fragment) for fragment in item["digest"]],
            score=item["score"],
            **{
                name: item[name]
                for name in (
                    "source_id",
                    "title",
                    "summary",
                    "url",
                    "path",
                    "index_status",
                    "source_updated_at",
                )
            },
        )
        for item in example["items"]
    ]
    script_search(readers, hits, total=example["total"])


def seed_document_of(
    readers: InMemoryReaders, example: dict[str, Any], *, content: str | None
) -> None:
    """取得の例の文書。`content` は索引に保存された本文の全体(`extract_failed` は `None`)。"""
    fields = {
        name: example[name]
        for name in ("source_id", "title", "url", "path", "index_status", "truncated")
    }
    readers.put_document(example["document_id"], content=content, **fields)


def seed_sep01_1(readers: InMemoryReaders) -> None:
    script_hits_of(readers, EXAMPLES["sep01_1"])


def seed_sep01_2(readers: InMemoryReaders) -> None:
    script_hits_of(readers, EXAMPLES["sep01_2"])


def seed_sep01_3(readers: InMemoryReaders) -> None:
    script_hits_of(readers, EXAMPLES["sep01_3"])


def seed_sep01_4(readers: InMemoryReaders) -> None:
    script_hits_of(readers, EXAMPLES["sep01_4"])


def seed_sep01_6(readers: InMemoryReaders) -> None:
    readers.behavior.inject("documents.search", SEARCH_UNAVAILABLE)


def seed_sep02_1(readers: InMemoryReaders) -> None:
    example = EXAMPLES["sep02_1"]
    # 先頭の 40 コードポイントが例の `content`。全体の長さが `total_length`。
    whole = example["content"] + "。" * (example["total_length"] - example["length"])
    seed_document_of(readers, example, content=whole)


def seed_sep02_2(readers: InMemoryReaders) -> None:
    example = EXAMPLES["sep02_2"]
    seed_document_of(readers, example, content="。" * example["total_length"])


def seed_sep02_3(readers: InMemoryReaders) -> None:
    example = EXAMPLES["sep02_3"]
    # 末尾の範囲が例の `content`(索引化のサイズ上限で切り詰められた、保存済みの本文の終わり)。
    whole = "あ" * example["offset"] + example["content"]
    assert len(whole) == example["total_length"]
    seed_document_of(readers, example, content=whole)


def seed_sep02_4(readers: InMemoryReaders) -> None:
    seed_document_of(readers, EXAMPLES["sep02_4"], content=None)


def put_crawl(
    readers: InMemoryReaders, job_id: str, source_id: str, status: str, last_crawl: dict[str, Any]
) -> None:
    readers.put_job(
        job_id,
        source_id=source_id,
        status=status,
        queued_at=last_crawl["started_at"],
        started_at=last_crawl["started_at"],
        finished_at=last_crawl["finished_at"],
    )


def seed_sep03_1(readers: InMemoryReaders) -> None:
    docs_share, new_source, wiki_sample = EXAMPLES["sep03_1"]["items"]
    for item in (docs_share, new_source, wiki_sample):
        readers.put_source(
            item["source_id"],
            connector_type=item["connector_type"],
            description=item["description"],
            status=item["status"],
        )
    put_crawl(readers, "docs-share-crawl", "docs-share", "succeeded", docs_share["last_crawl"])
    # `wiki-sample` は最新のクロールが失敗で、最後の完了は、それより前の成功。
    earlier_success = {
        "started_at": "2026-10-30T18:00:00.000Z",
        "finished_at": wiki_sample["last_completed_at"],
    }
    put_crawl(readers, "wiki-sample-old", "wiki-sample", "succeeded", earlier_success)
    put_crawl(readers, "wiki-sample-new", "wiki-sample", "failed", wiki_sample["last_crawl"])
    readers.refresh_search()
    counts = {item["source_id"]: item["document_count"] for item in (docs_share, wiki_sample)}
    readers.behavior.inject("search_index.count_by_source", Ok({**counts, "new-source": 0}))


def seed_nothing(readers: InMemoryReaders) -> None:
    del readers


# 例のキー → (リクエストの URL(`/api/search/v1` から)、索引の状態を作る関数、ステータス)。
SCENARIOS: dict[str, tuple[str, Callable[[InMemoryReaders], None], int]] = {
    "sep01_1": (
        f"{DOCUMENTS}?q=経費精算 手順&source_ids=docs-share&limit=3",
        seed_sep01_1,
        200,
    ),
    "sep01_2": (f"{DOCUMENTS}?source_ids=wiki-sample", seed_sep01_2, 200),
    "sep01_3": (f"{DOCUMENTS}?q=該当なし&source_ids=no-such-source", seed_sep01_3, 200),
    "sep01_4": (
        f"{DOCUMENTS}?q=経費精算 手順&source_ids=docs-share&offset=100",
        seed_sep01_4,
        200,
    ),
    "sep01_5": (
        f"{DOCUMENTS}?sort=score&source_ids=Docs Share&limit=abc",
        seed_nothing,
        400,
    ),
    "sep01_6": (f"{DOCUMENTS}?q=経費精算", seed_sep01_6, 503),
    "sep02_1": (f"{DOCUMENTS}/{A1}?max_length=40", seed_sep02_1, 200),
    "sep02_2": (f"{DOCUMENTS}/{A1}?offset=5000", seed_sep02_2, 200),
    "sep02_3": (f"{DOCUMENTS}/{B1}?offset=1747614&max_length=100000", seed_sep02_3, 200),
    "sep02_4": (f"{DOCUMENTS}/{A3}", seed_sep02_4, 200),
    "sep02_5": (f"{DOCUMENTS}/ABC", seed_nothing, 400),
    "sep02_6": (f"{DOCUMENTS}/{C1}", seed_nothing, 404),
    "sep03_1": (SOURCES, seed_sep03_1, 200),
    "sep03_2": (SOURCES, seed_nothing, 200),
    "sep03_3": (f"{SOURCES}?q=docs", seed_nothing, 400),
}


def test_every_example_has_a_scenario() -> None:
    assert sorted(SCENARIOS) == sorted(KEYS)


@pytest.mark.parametrize("key", KEYS)
def test_the_app_returns_the_example_for_the_request_of_the_example(
    client: TestClient, readers: InMemoryReaders, key: str
) -> None:
    url, seed, expected_status = SCENARIOS[key]
    seed(readers)

    response = client.get(url)

    assert response.status_code == expected_status
    assert response.json() == EXAMPLES[key]
