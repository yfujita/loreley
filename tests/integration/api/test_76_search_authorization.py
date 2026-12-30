"""AIT-76: Search API の閲覧範囲(認証・認可設計書 12 章)。

目的:
    実 OpenSearch の検索で、閲覧範囲と要求の `source_ids` の積集合だけが返ること、範囲外の文書が本文の
    取得・データソースの一覧にも出ないこと、権限の変更が再索引なしで効くことを確かめる。
    クエリのフィルターが実際の索引に効くことは、単体テストでは確認できない。
    ログインしていない利用者には、組み込みの guest の閲覧範囲が同じように効くことも確かめる。

扱うシナリオ: AIT-76
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest

from auth_support import (
    ALL_SOURCES,
    UserAdmin,
    UserSession,
    Visitor,
    selected_sources,
)
from support import (
    SEARCH_API_PREFIX,
    AdminApi,
    SourceDirectory,
    SyntheticDocument,
    SyntheticDocumentWriter,
    expect_error,
    expect_json,
    register_source,
    wait_for_job_terminal,
)

# 2 つのデータソースの文書だけに含まれる語。
MARKER = f"authzprobe{uuid.uuid4().hex[:8]}"
UNKNOWN_SOURCE_ID = "it-search-unknown-source"


@dataclass(frozen=True)
class Corpus:
    north_id: str
    south_id: str
    north_document_id: str
    south_document_id: str

    def source_ids(self, labels: tuple[str, ...]) -> list[str]:
        by_label = {"north": self.north_id, "south": self.south_id, "unknown": UNKNOWN_SOURCE_ID}
        return [by_label[label] for label in labels]


@pytest.fixture(scope="module")
def corpus(api: AdminApi, synthetic_documents: SyntheticDocumentWriter) -> Iterator[Corpus]:
    """登録済みのデータソース 2 つと、合成文書 1 件ずつ。"""
    directories: list[SourceDirectory] = []
    document_ids: list[str] = []
    try:
        for label in ("north", "south"):
            directory = SourceDirectory(synthetic_documents.new_source_id(f"authz-{label}"))
            directory.create()
            directories.append(directory)
            register_source(api, directory)
            document = SyntheticDocument(f"{label}.txt", f"{label} note", f"{MARKER} {label}")
            document_ids += synthetic_documents.write(directory.source_id, [document])
        north, south = directories
        yield Corpus(north.source_id, south.source_id, *document_ids)
    finally:
        for directory in directories:
            synthetic_documents.delete_source(directory.source_id)
            accepted = expect_json(api.start_source_delete(directory.source_id), 202)
            wait_for_job_terminal(api, accepted["job_id"])
            directory.cleanup()


@pytest.fixture(scope="module")
def users(user_admin: UserAdmin, corpus: Corpus) -> dict[str, UserSession]:
    """閲覧範囲の違う利用者。`all`・北だけ・空。"""
    return {
        "all": user_admin.create_signed_in(),
        "north": user_admin.create_signed_in(source_access=selected_sources([corpus.north_id])),
        "none": user_admin.create_signed_in(source_access=selected_sources([])),
    }


def search(user: UserSession | Visitor, source_ids: list[str] | None = None) -> dict:
    params = [("q", MARKER)] + [("source_ids", source_id) for source_id in source_ids or []]
    return dict(expect_json(user.search(params), 200))


def found_sources(body: dict) -> set[str]:
    return {item["source_id"] for item in body["items"]}


def guest_access_of(corpus: Corpus, labels: tuple[str, ...] | None) -> dict[str, Any]:
    return ALL_SOURCES if labels is None else selected_sources(corpus.source_ids(labels))


@pytest.mark.parametrize(
    ("user", "requested", "expected"),
    [
        ("all", (), ("north", "south")),
        ("all", ("north",), ("north",)),
        ("north", (), ("north",)),
        ("north", ("north", "south"), ("north",)),
        ("north", ("south",), ()),
        ("north", ("unknown",), ()),
        ("none", (), ()),
        ("none", ("north",), ()),
    ],
    ids=[
        "all-unfiltered",
        "all-filtered",
        "selected-unfiltered",
        "selected-intersection",
        "selected-outside",
        "selected-unknown",
        "empty-unfiltered",
        "empty-filtered",
    ],
)
def test_the_search_covers_only_the_permitted_and_requested_sources(
    corpus: Corpus,
    users: dict[str, UserSession],
    user: str,
    requested: tuple[str, ...],
    expected: tuple[str, ...],
) -> None:
    body = search(users[user], corpus.source_ids(requested))

    assert found_sources(body) == set(corpus.source_ids(expected))
    assert body["total"] == len(expected)


def test_the_score_is_hidden_only_from_a_restricted_user(users: dict[str, UserSession]) -> None:
    unrestricted = search(users["all"])["items"]
    restricted = search(users["north"])["items"]

    assert unrestricted and all(isinstance(item["score"], float) for item in unrestricted)
    assert restricted and all(item["score"] is None for item in restricted)


def test_a_document_outside_the_permitted_sources_looks_missing(
    corpus: Corpus, users: dict[str, UserSession]
) -> None:
    north_user = users["north"]
    path = f"{SEARCH_API_PREFIX}/documents"

    permitted = north_user.get(f"{path}/{corpus.north_document_id}")
    hidden = north_user.get(f"{path}/{corpus.south_document_id}")
    missing = north_user.get(f"{path}/{'0' * 64}")

    assert MARKER in expect_json(permitted, 200)["content"]
    expect_error(hidden, 404, "document_not_found")
    assert hidden.json() == missing.json()


@pytest.mark.parametrize(
    ("user", "expected"), [("all", ("north", "south")), ("north", ("north",)), ("none", ())]
)
def test_the_source_list_shows_only_the_permitted_sources(
    corpus: Corpus, users: dict[str, UserSession], user: str, expected: tuple[str, ...]
) -> None:
    body = expect_json(users[user].get(f"{SEARCH_API_PREFIX}/sources"), 200)

    listed = {item["source_id"] for item in body["items"]}
    corpus_sources = {corpus.north_id, corpus.south_id}
    assert listed & corpus_sources == set(corpus.source_ids(expected))
    if user != "all":
        assert listed == set(corpus.source_ids(expected))


def test_the_admin_role_does_not_widen_the_permitted_sources(user_admin: UserAdmin) -> None:
    admin = user_admin.create_signed_in(role="admin", source_access=selected_sources([]))

    assert search(admin)["total"] == 0


def test_a_permission_change_applies_without_reindexing(
    corpus: Corpus, user_admin: UserAdmin
) -> None:
    user = user_admin.create_signed_in(source_access=selected_sources([corpus.north_id]))
    assert found_sources(search(user)) == {corpus.north_id}

    user_admin.update(user.username, source_access=selected_sources([corpus.south_id]))

    assert found_sources(search(user)) == {corpus.south_id}


# ---- 組み込みの guest(ログインしていない利用者) ----


@pytest.mark.parametrize(
    ("granted", "expected"),
    [(None, ("north", "south")), (("north",), ("north",)), ((), ())],
    ids=["all", "selected", "empty"],
)
def test_a_visitor_reads_only_the_sources_permitted_to_the_guest(
    corpus: Corpus,
    user_admin: UserAdmin,
    granted: tuple[str, ...] | None,
    expected: tuple[str, ...],
) -> None:
    """検索・件数・一覧・ID 指定の取得のすべてに、guest の閲覧範囲が効く。"""
    visitor = Visitor()
    documents = {"north": corpus.north_document_id, "south": corpus.south_document_id}
    corpus_sources = {corpus.north_id, corpus.south_id}

    with user_admin.configured_guest(source_access=guest_access_of(corpus, granted)):
        body = search(visitor)
        listed = expect_json(visitor.get(f"{SEARCH_API_PREFIX}/sources"), 200)["items"]
        fetched = {
            label: visitor.get(f"{SEARCH_API_PREFIX}/documents/{document_id}").status_code
            for label, document_id in documents.items()
        }

    assert found_sources(body) == set(corpus.source_ids(expected))
    assert body["total"] == len(expected)
    listed_ids = {item["source_id"] for item in listed}
    assert listed_ids & corpus_sources == set(corpus.source_ids(expected))
    if granted is not None:
        assert listed_ids == set(corpus.source_ids(expected))
    assert fetched == {label: 200 if label in expected else 404 for label in documents}


def test_narrowing_and_disabling_the_guest_apply_from_the_next_request(
    corpus: Corpus, user_admin: UserAdmin
) -> None:
    visitor = Visitor()
    with user_admin.configured_guest(source_access=selected_sources([corpus.north_id])):
        assert found_sources(search(visitor)) == {corpus.north_id}

        user_admin.update("guest", source_access=selected_sources([corpus.south_id]))

        assert found_sources(search(visitor)) == {corpus.south_id}

        user_admin.update("guest", enabled=False)

        expect_error(visitor.search([("q", MARKER)]), 401, "unauthenticated")


@pytest.mark.parametrize(("user", "expected"), [("north", ("north",)), ("none", ())])
def test_a_logged_in_user_does_not_get_the_sources_of_the_guest(
    corpus: Corpus, users: dict[str, UserSession], user: str, expected: tuple[str, ...]
) -> None:
    assert found_sources(search(Visitor())) == {corpus.north_id, corpus.south_id}

    assert found_sources(search(users[user])) == set(corpus.source_ids(expected))
