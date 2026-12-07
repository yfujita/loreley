"""句読点・語区切りのない長い連続の `digest`(SC 13.6 の 2 行目。S 2.2・6.4 R-1)。

OpenSearch は、`fragment_size`・`no_match_size` を超えて、1 断片が約 1,500 文字になることがある
(実測 1,506〜1,507 文字)。API は断片を切らず、応答も壊れない。偽物の Reader が返す
ハイライトで確かめる(実際の OpenSearch での断片長は、結合テストの対象)。
"""

import json

import pytest
from fastapi.testclient import TestClient

from tests.fakes.in_memory_readers import InMemoryReaders
from tests.search.factories import SEARCH_PREFIX, scored_hit, script_search

DOCUMENTS = f"{SEARCH_PREFIX}/documents"

LONG_FRAGMENT_LENGTHS = [1500, 1506, 1507]
NUM_FRAGMENTS_PER_HIT = 3
MAX_LIMIT = 100


def cycle(first_code_point: int, num_distinct: int, length: int) -> str:
    """切り詰め・取り違えがあれば内容が変わるよう、異なる文字を順に並べた文字列。"""
    return "".join(chr(first_code_point + index % num_distinct) for index in range(length))


# 語区切りのない連続の種類(漢字のみ・ひらがなのみ・カタカナ連続・空白なしの ASCII)。
FRAGMENT_KINDS = {
    "kanji": lambda length: cycle(0x4E00, 500, length),
    "hiragana": lambda length: cycle(0x3041, 82, length),
    "katakana": lambda length: cycle(0x30A1, 86, length),
    "ascii": lambda length: cycle(ord("a"), 26, length),
}


@pytest.mark.parametrize("length", LONG_FRAGMENT_LENGTHS)
@pytest.mark.parametrize("kind", FRAGMENT_KINDS)
def test_a_long_fragment_is_returned_whole_and_the_response_stays_valid_json(
    client: TestClient, readers: InMemoryReaders, kind: str, length: int
) -> None:
    fragments = [FRAGMENT_KINDS[kind](length + shift) for shift in range(NUM_FRAGMENTS_PER_HIT)]
    script_search(
        readers,
        [scored_hit(f"{index:064x}", highlight=fragments, score=1.5) for index in range(MAX_LIMIT)],
        total=MAX_LIMIT,
    )

    response = client.get(DOCUMENTS, params={"q": "検索語", "limit": MAX_LIMIT})

    assert response.status_code == 200
    items = json.loads(response.text)["items"]
    assert len(items) == MAX_LIMIT
    assert all(item["digest"] == fragments for item in items)
    assert response.headers["content-type"] == "application/json"


def test_a_fragment_with_markup_like_text_is_returned_as_it_is(
    client: TestClient, readers: InMemoryReaders
) -> None:
    """`digest` は HTML ではなくプレーンテキスト。API は加工しない(エスケープは表示側。S 2.2)。"""
    fragment = '<script>alert("x")</script> & <em>強調ではない</em>'
    script_search(readers, [scored_hit(highlight=[fragment])], total=1)

    [item] = client.get(DOCUMENTS, params={"q": "x"}).json()["items"]

    assert item["digest"] == [fragment]
