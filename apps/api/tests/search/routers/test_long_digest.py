"""句読点・語区切りのない長い連続の `digest`(SC 13.1 の「応答の契約」・13.6 の 2 行目。S 2.2・2.7)。

OpenSearch は、`fragment_size`・`no_match_size` を超えて、1 断片が本文全体になることがある
(5 MiB の本文で最大 5,242,880 文字。SAPI-F-5)。API は 1 断片を 300 コードポイント以下に切り、
応答は壊れない。偽物の Reader が返すハイライトで確かめる(実際の OpenSearch での断片は、結合
テストの対象)。
"""

import json

import pytest
from fastapi.testclient import TestClient

from loreley_api.search.base.constants import MAX_DIGEST_FRAGMENT_LENGTH
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.search.factories import HIGHLIGHT_MARKS, SEARCH_PREFIX, marked, scored_hit, script_search

DOCUMENTS = f"{SEARCH_PREFIX}/documents"

N = MAX_DIGEST_FRAGMENT_LENGTH
LONG_FRAGMENT_LENGTHS = [1500, 1507, 100_000]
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
def test_a_long_fragment_is_cut_to_the_maximum_and_the_response_stays_valid_json(
    client: TestClient, readers: InMemoryReaders, kind: str, length: int
) -> None:
    """目印のない断片(キーワードなし・当たりが本文にない)は、先頭から最大長。"""
    plains = [FRAGMENT_KINDS[kind](length + shift) for shift in range(NUM_FRAGMENTS_PER_HIT)]
    script_search(
        readers,
        [scored_hit(f"{index:064x}", highlight=plains, score=1.5) for index in range(MAX_LIMIT)],
        total=MAX_LIMIT,
    )

    response = client.get(DOCUMENTS, params={"q": "検索語", "limit": MAX_LIMIT})

    assert response.status_code == 200
    items = json.loads(response.text)["items"]
    assert len(items) == MAX_LIMIT
    assert all(item["digest"] == [plain[:N] for plain in plains] for item in items)
    assert response.headers["content-type"] == "application/json"


@pytest.mark.parametrize("kind", FRAGMENT_KINDS)
def test_a_long_fragment_with_a_hit_is_cut_around_the_hit_without_the_marks(
    client: TestClient, readers: InMemoryReaders, kind: str
) -> None:
    plain = FRAGMENT_KINDS[kind](50_000)
    hit_start = 30_000
    fragment = marked(plain[:hit_start], plain[hit_start : hit_start + 3], plain[hit_start + 3 :])
    script_search(readers, [scored_hit(highlight=[fragment], score=1.5)], total=1)

    response = client.get(DOCUMENTS, params={"q": "検索語"})

    [item] = response.json()["items"]
    [digest] = item["digest"]
    assert len(digest) == N
    assert digest in plain
    assert plain[hit_start : hit_start + 3] in digest
    assert HIGHLIGHT_MARKS.start not in response.text
    assert HIGHLIGHT_MARKS.end not in response.text


def test_the_digest_of_every_hit_is_at_most_the_maximum_and_has_no_mark_of_the_request(
    client: TestClient, readers: InMemoryReaders
) -> None:
    """応答の契約: 各断片は最大長以下で、この要求の目印を含まない(本文自体の U+E000 は残る)。"""
    body_with_pua = "前\ue000\ue001後" + "あ" * 1_000
    script_search(
        readers,
        [
            scored_hit(
                f"{index:064x}",
                highlight=["短い", marked("あ" * 500, "当たり", "い" * 500), body_with_pua],
            )
            for index in range(5)
        ],
        total=5,
    )

    items = client.get(DOCUMENTS, params={"q": "当たり"}).json()["items"]

    for item in items:
        assert len(item["digest"]) == 3
        for digest in item["digest"]:
            assert len(digest) <= N
            assert HIGHLIGHT_MARKS.start not in digest
            assert HIGHLIGHT_MARKS.end not in digest
        # 本文にある U+E000・U+E001 は、この要求の目印ではないので残る。
        assert item["digest"][2].startswith("前\ue000\ue001後")


def test_a_fragment_with_markup_like_text_is_returned_as_it_is(
    client: TestClient, readers: InMemoryReaders
) -> None:
    """`digest` は HTML ではなくプレーンテキスト。API は加工しない(エスケープは表示側。S 2.2)。"""
    fragment = '<script>alert("x")</script> & <em>強調ではない</em>'
    script_search(readers, [scored_hit(highlight=[marked("", fragment)])], total=1)

    [item] = client.get(DOCUMENTS, params={"q": "x"}).json()["items"]

    assert item["digest"] == [fragment]
