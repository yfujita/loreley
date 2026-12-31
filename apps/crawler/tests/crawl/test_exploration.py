"""探索のループ(crawl-state の 4章。interface 3.3・5.3・10章 #4・#7)。

重複・衝突・文書数の上限、探索の順序、処理済みの扱い、打ち切りを、メモリのストアで確かめる。
"""

from collections.abc import Iterator, Mapping, Sequence

import pytest

from loreley_crawler.common.errors import StoreUnexpectedResponseError
from loreley_crawler.connectors.interface import (
    Connector,
    ConnectorError,
    ConnectorInterrupted,
    DocumentRef,
    EnumerationSession,
    ErrorCategory,
    ErrorScope,
    ExplorationOrder,
    FetchedDocument,
    FindVisited,
    FoundTarget,
    RetryHint,
    TargetExplored,
    VisitedTarget,
)
from loreley_crawler.crawl import exploration as exploration_module
from loreley_crawler.crawl.failure import CrawlFailure
from loreley_crawler.crawl.settings import CrawlSettings
from loreley_crawler.crawl_state import TargetStatus
from loreley_crawler.documents import DocumentsSettings, EnumeratedDocument, compute_document_id
from loreley_crawler.jobs import FailureReason
from tests.fakes.fake_connector import NEXT, FakeConnector, enumeration_skip
from tests.fakes.session_stream import (
    Completed,
    ExplorationEnv,
    drain_exploration,
    new_exploration,
)

SOURCE_ID = "src-fs"
LONE_SURROGATE = chr(0xDC80)


def ref(external_id: str) -> DocumentRef:
    return DocumentRef(external_id=external_id, locator=f"locator:{external_id}")


class TargetConnector(Connector):
    """対象ごとの台本(`targets`: キー → 返す値)で探索する。

    台本の `TargetExplored` を省くと、既定の値を足す(`append_explored=False` なら足さない)。
    """

    def __init__(
        self,
        targets: Mapping[str, Sequence[object]],
        *,
        start: Sequence[str] = ("root",),
        order: ExplorationOrder = ExplorationOrder.OLDEST_FIRST,
        max_counted_targets: int | None = None,
        append_explored: bool = True,
    ) -> None:
        self.targets = targets
        self.start = tuple(start)
        self.order = order
        self.max_counted_targets = max_counted_targets
        self.append_explored = append_explored
        self.explored_keys: list[str] = []
        self.find_visited: FindVisited | None = None

    def open_enumeration(self, *, find_visited: FindVisited, resumed: bool) -> EnumerationSession:
        self.find_visited = find_visited
        return _TargetSession(self)

    def fetch(self, ref: DocumentRef, max_bytes: int) -> FetchedDocument:
        raise AssertionError("fetch is not used")

    def close(self) -> None:
        pass


class _TargetSession(EnumerationSession):
    def __init__(self, connector: TargetConnector) -> None:
        self._connector = connector
        self.order = connector.order
        self.max_counted_targets = connector.max_counted_targets

    def start_targets(self) -> Sequence[str]:
        return self._connector.start

    def explore(self, target: str, *, is_retry: bool = False) -> Iterator[object]:
        self._connector.explored_keys.append(target)
        items = self._connector.targets.get(target, ())
        for item in items:
            if callable(item):
                item()
            else:
                yield item
        has_explored = any(isinstance(item, TargetExplored) for item in items)
        if not has_explored and self._connector.append_explored:
            yield TargetExplored(counted=True)

    def ensure_source_available(self) -> None:
        raise AssertionError("ensure_source_available is not used")

    def close(self) -> None:
        pass


def open_exploration(connector: Connector, **options: object) -> ExplorationEnv:
    env = new_exploration(connector, source_id=SOURCE_ID, **options)  # type: ignore[arg-type]
    env.exploration.open(resumed=False)
    env.exploration.prepare()
    return env


def external_ids(documents: list[EnumeratedDocument]) -> list[str]:
    return [document.external_id for document in documents]


def explore_items(*items: object, **options: object) -> ExplorationEnv:
    """台本の列挙(`FakeConnector`)を開く。"""
    return open_exploration(FakeConnector(items), **options)  # type: ignore[arg-type]


# --- 文書の受け付けと重複 ---


def test_documents_are_processed_with_the_final_external_id_the_id_and_the_original_ref() -> None:
    first = ref("docs/a.md")
    env = explore_items(first, ref("b.txt"), Completed())

    _, documents = drain_exploration(env)

    assert documents == [
        EnumeratedDocument(compute_document_id(SOURCE_ID, "docs/a.md"), "docs/a.md", first),
        EnumeratedDocument(compute_document_id(SOURCE_ID, "b.txt"), "b.txt", ref("b.txt")),
    ]
    assert env.exploration.enumerated_count == 2


def test_an_empty_enumeration_completes_with_zero_documents() -> None:
    env = explore_items(Completed())

    assert drain_exploration(env) == ([], [])
    assert env.exploration.enumerated_count == 0


def test_the_same_document_returned_twice_is_counted_and_processed_once() -> None:
    env = explore_items(ref("a.txt"), ref("b.txt"), ref("a.txt"), Completed())

    _, documents = drain_exploration(env)

    assert external_ids(documents) == ["a.txt", "b.txt"]
    assert env.exploration.enumerated_count == 2


def test_a_duplicate_with_a_different_locator_is_still_a_duplicate() -> None:
    first = DocumentRef("a.txt", locator="one")
    env = explore_items(first, DocumentRef("a.txt", locator="two"), Completed())

    _, documents = drain_exploration(env)

    assert [document.ref for document in documents] == [first]


def test_duplicates_are_detected_for_ids_with_lone_surrogates_too() -> None:
    name = f"x{LONE_SURROGATE}.txt"
    env = explore_items(ref(name), ref(name), Completed())

    _, documents = drain_exploration(env)

    assert len(documents) == 1
    assert env.exploration.enumerated_count == 1


# --- 衝突の検出 ---


def test_a_backslash_name_and_a_slash_name_with_the_same_id_are_a_collision() -> None:
    env = explore_items(ref("a\\b.txt"), ref("a/b.txt"), ref("c"), Completed())

    with pytest.raises(CrawlFailure) as exc_info:
        drain_exploration(env)

    failure = exc_info.value
    assert failure.reason is FailureReason.EXTERNAL_ID_COLLISION
    assert failure.unresumable_reason == "external_id_collision"
    # `failure_detail` には、後に検出された 1 件の external_id と共有する document_id を載せる。
    assert "a/b.txt" in failure.detail
    assert compute_document_id(SOURCE_ID, "a/b.txt") in failure.detail
    assert env.exploration.enumerated_count == 1


def test_nfc_and_nfd_names_in_one_target_are_a_collision() -> None:
    nfc = chr(0x304C) + ".txt"
    nfd = chr(0x304B) + chr(0x3099) + ".txt"
    connector = TargetConnector({"root": [ref(nfc), ref(nfd)]})

    with pytest.raises(CrawlFailure) as exc_info:
        drain_exploration(open_exploration(connector))

    assert exc_info.value.reason is FailureReason.EXTERNAL_ID_COLLISION


def test_the_collision_message_shows_the_external_id_in_a_safe_truncated_form() -> None:
    long_name = "dir/" + "x" * 300
    env = explore_items(
        ref(f"{long_name}\nline\\.txt"), ref(f"{long_name}\nline/.txt"), Completed()
    )

    with pytest.raises(CrawlFailure) as exc_info:
        drain_exploration(env)

    assert "\n" not in exc_info.value.detail
    assert "x" * 201 not in exc_info.value.detail


# --- 識別子エラー ---


def test_an_invalid_external_id_is_saved_and_the_enumeration_continues() -> None:
    env = explore_items(ref("/leading"), ref("ok.txt"), ref(""), ref("/leading"), Completed())

    _, documents = drain_exploration(env)

    assert external_ids(documents) == ["ok.txt"]
    # 識別子エラーの文書は `enumerated_count` に含めない。同じ値は 1 件にする。
    assert env.exploration.enumerated_count == 1
    invalid = env.store.list_invalid_documents(env.ref, limit=10)
    assert [document.external_id for document in invalid] == ["/leading", ""]


# --- max_enumerated_documents ---


def test_exceeding_the_limit_fails_the_crawl() -> None:
    settings = DocumentsSettings(max_enumerated_documents=2)
    env = explore_items(ref("a"), ref("b"), ref("c"), Completed(), documents_settings=settings)

    with pytest.raises(CrawlFailure) as exc_info:
        drain_exploration(env)

    assert exc_info.value.reason is FailureReason.ENUMERATION_TOO_LARGE
    assert exc_info.value.unresumable_reason == "enumeration_too_large"


def test_a_limit_of_n_allows_exactly_n_documents_and_duplicates_do_not_count() -> None:
    settings = DocumentsSettings(max_enumerated_documents=2)
    env = explore_items(
        ref("a"), ref("b"), ref("a"), ref("b"), ref("/x"), Completed(), documents_settings=settings
    )

    drain_exploration(env)

    assert env.exploration.enumerated_count == 2


# --- Connector の失敗・想定外の例外 ---


def test_a_connector_error_passes_through() -> None:
    failure = ConnectorError.of(ErrorCategory.ENUMERATION_INCOMPLETE, "unreadable")
    env = explore_items(ref("a"), failure, Completed())

    with pytest.raises(ConnectorError) as exc_info:
        drain_exploration(env)

    assert exc_info.value is failure


@pytest.mark.parametrize(
    "error", [RuntimeError("SECRET-DETAIL"), OSError(24, "too many"), StopIteration()]
)
def test_an_unexpected_exception_becomes_an_internal_error_of_scope_source(
    error: Exception,
) -> None:
    env = explore_items(ref("a"), error, Completed())

    with pytest.raises(ConnectorError) as exc_info:
        drain_exploration(env)

    converted = exc_info.value
    assert converted.category is ErrorCategory.CONNECTOR_INTERNAL_ERROR
    assert (converted.scope, converted.retry) == (ErrorScope.SOURCE, RetryHint.UNKNOWN)
    assert "SECRET" not in converted.message
    assert converted.__cause__ is None  # 元の例外を連鎖に残さない(R11)


def test_a_connector_interrupted_passes_through() -> None:
    connector = FakeConnector([ref("a"), Completed()])
    connector.behavior.inject(NEXT, ConnectorInterrupted())

    with pytest.raises(ConnectorInterrupted):
        drain_exploration(open_exploration(connector))


@pytest.mark.parametrize("bad_item", [None, "a.txt", 1, object()])
def test_a_connector_returning_something_else_is_an_internal_error(bad_item: object) -> None:
    connector = FakeConnector()
    connector.behavior.inject(NEXT, bad_item)

    with pytest.raises(ConnectorError) as exc_info:
        drain_exploration(open_exploration(connector))

    assert exc_info.value.category is ErrorCategory.CONNECTOR_INTERNAL_ERROR
    assert exc_info.value.scope is ErrorScope.SOURCE


@pytest.mark.parametrize(
    ("items", "append_explored"),
    [
        ([], False),  # 調べ終えたことの申告がない
        ([TargetExplored(), FoundTarget("x")], False),  # 申告の後に値が続く
    ],
)
def test_a_target_that_does_not_end_with_target_explored_is_an_internal_error(
    items: list[object], append_explored: bool
) -> None:
    connector = TargetConnector({"root": items}, append_explored=append_explored)

    with pytest.raises(ConnectorError) as exc_info:
        drain_exploration(open_exploration(connector))

    assert exc_info.value.category is ErrorCategory.CONNECTOR_INTERNAL_ERROR


@pytest.mark.parametrize("limit", [0, -1, True, 1.0])
def test_a_session_with_a_malformed_limit_is_an_internal_error(limit: object) -> None:
    connector = TargetConnector({}, max_counted_targets=limit)  # type: ignore[arg-type]

    with pytest.raises(ConnectorError) as exc_info:
        open_exploration(connector)

    assert exc_info.value.category is ErrorCategory.CONNECTOR_INTERNAL_ERROR


def test_a_skip_is_passed_through_and_the_exploration_continues() -> None:
    skip = enumeration_skip("docs/private")
    env = explore_items(ref("a"), skip, skip, ref("b"), Completed())

    skips, documents = drain_exploration(env)

    assert skips == [skip, skip]
    assert external_ids(documents) == ["a", "b"]


def test_the_secret_url_count_is_summed_in_the_saved_state() -> None:
    connector = TargetConnector(
        {
            "root": [FoundTarget("a"), TargetExplored(counted=True, secret_url_excluded_count=2)],
            "a": [TargetExplored(counted=True, secret_url_excluded_count=1)],
        }
    )
    env = open_exploration(connector)

    drain_exploration(env)

    assert env.exploration.summarize().secret_url_excluded_count == 3


def test_closing_the_exploration_closes_only_the_session() -> None:
    connector = FakeConnector([ref("a"), Completed()])
    env = open_exploration(connector)

    env.exploration.close()

    assert connector.streams[0].closed is True
    assert connector.close_count == 0  # Connector 自体は閉じない(`fetch` に使い続けられる)


# --- 順序と処理済み ---


def tree(order: ExplorationOrder) -> TargetConnector:
    return TargetConnector(
        {
            "root": [FoundTarget("a"), FoundTarget("b")],
            "a": [FoundTarget("a1"), FoundTarget("root")],
            "b": [FoundTarget("b1"), FoundTarget("b2"), FoundTarget("a")],
        },
        order=order,
    )


@pytest.mark.parametrize(
    ("order", "expected"),
    [
        (ExplorationOrder.OLDEST_FIRST, ["root", "a", "b", "a1", "b1", "b2"]),
        (ExplorationOrder.NEWEST_FIRST, ["root", "b", "b2", "b1", "a", "a1"]),
    ],
)
def test_each_found_target_is_explored_once_in_the_order_of_the_session(
    order: ExplorationOrder, expected: list[str]
) -> None:
    connector = tree(order)

    drain_exploration(open_exploration(connector))

    assert connector.explored_keys == expected


@pytest.mark.parametrize("page_size", [1, 100])
def test_a_small_target_page_does_not_change_the_order(page_size: int) -> None:
    connector = tree(ExplorationOrder.OLDEST_FIRST)

    drain_exploration(
        open_exploration(connector, settings=CrawlSettings(crawl_state_target_page_size=page_size))
    )

    assert connector.explored_keys == ["root", "a", "b", "a1", "b1", "b2"]


def test_a_key_visited_through_another_target_is_not_explored() -> None:
    connector = TargetConnector(
        {
            "root": [FoundTarget("a"), FoundTarget("b")],
            "a": [TargetExplored(visited=(VisitedTarget("a"), VisitedTarget("b", '["x"]')))],
        }
    )
    env = open_exploration(connector)

    drain_exploration(env)

    assert connector.explored_keys == ["root", "a"]
    assert env.exploration.summarize().pending_targets == 0


@pytest.mark.parametrize("settle_targets", [1, 100])
def test_find_visited_answers_for_buffered_and_saved_keys(settle_targets: int) -> None:
    answers: list[VisitedTarget | None] = []
    connector = TargetConnector({})

    def look_up() -> None:
        assert connector.find_visited is not None
        answers.extend(connector.find_visited(key) for key in ("seen", "failed", "unseen"))

    connector.targets = {
        "root": [
            FoundTarget("a"),
            TargetExplored(visited=(VisitedTarget("seen"), VisitedTarget("failed", '["x"]'))),
        ],
        "a": [look_up],
    }

    drain_exploration(
        open_exploration(
            connector, settings=CrawlSettings(crawl_state_settle_targets=settle_targets)
        )
    )

    assert answers == [VisitedTarget("seen"), VisitedTarget("failed", '["x"]'), None]


def test_a_store_failure_in_find_visited_is_not_turned_into_a_connector_failure() -> None:
    connector = TargetConnector({})

    def look_up() -> None:
        assert connector.find_visited is not None
        connector.find_visited("a")

    connector.targets = {"root": [look_up]}
    env = open_exploration(connector)
    env.store.behavior.inject("find_target", StoreUnexpectedResponseError("boom"))

    with pytest.raises(StoreUnexpectedResponseError):
        drain_exploration(env)


# --- 打ち切り ---


@pytest.mark.parametrize(
    ("limit", "explored", "truncated_at"),
    [
        (2, ["root", "a"], 2),
        (3, ["root", "a", "b"], None),  # ちょうど上限で尽きたら打ち切りではない
    ],
)
def test_the_exploration_stops_at_the_limit_only_when_targets_remain(
    limit: int, explored: list[str], truncated_at: int | None
) -> None:
    connector = TargetConnector(
        {"root": [FoundTarget("a"), FoundTarget("b")]}, max_counted_targets=limit
    )
    env = open_exploration(connector)

    drain_exploration(env)

    assert connector.explored_keys == explored
    assert env.exploration.truncated_at == truncated_at


def test_a_target_that_is_not_counted_does_not_use_the_limit() -> None:
    connector = TargetConnector(
        {
            "root": [FoundTarget("a"), FoundTarget("b")],
            "a": [TargetExplored(counted=False)],
        },
        max_counted_targets=2,
    )
    env = open_exploration(connector)

    drain_exploration(env)

    assert connector.explored_keys == ["root", "a", "b"]
    assert env.exploration.truncated_at is None


# --- 保存 ---


def test_the_creations_of_a_large_target_are_written_in_batches() -> None:
    connector = TargetConnector({"root": [ref(str(number)) for number in range(5)]})
    env = open_exploration(connector, settings=CrawlSettings(crawl_state_write_batch_size=2))

    _, documents = drain_exploration(env)

    assert len(env.store.behavior.calls_of("add_documents")) == 3
    assert external_ids(documents) == ["0", "1", "2", "3", "4"]


def test_a_chunk_is_returned_as_soon_as_it_is_full() -> None:
    connector = TargetConnector(
        {
            "root": [ref("1"), ref("2"), ref("3"), FoundTarget("a")],
            "a": [ref("4")],
        }
    )
    env = open_exploration(connector, settings=CrawlSettings(chunk_size=2))

    events = env.exploration.explore()
    first_chunk = next(event for event in events if isinstance(event, list))

    assert external_ids(first_chunk) == ["1", "2"]
    assert connector.explored_keys == ["root"]


def test_a_chunk_whose_outcomes_are_not_saved_is_not_taken_again() -> None:
    env = explore_items(ref("a"), Completed())
    for _ in env.exploration.explore():
        pass

    with pytest.raises(RuntimeError, match="not saved"):
        list(env.exploration.remaining_chunks())


def test_the_targets_are_settled_after_a_while_without_filling_the_batch() -> None:
    statuses: list[TargetStatus] = []
    connector = TargetConnector({})
    env = open_exploration(connector)

    def look_at_the_first_child() -> None:
        known = env.store.find_target(env.ref, "a")
        assert known is not None
        statuses.append(known.status)

    connector.targets = {
        "root": [FoundTarget("a"), FoundTarget("b"), FoundTarget("c")],
        # "a" が確定待ちになった後の対象で時間がたつ。
        "b": [lambda: env.clock.advance(seconds=6)],
        "c": [look_at_the_first_child],
    }

    drain_exploration(env)

    assert statuses == [TargetStatus.DONE]


# --- メモリの上限 ---


def test_the_queue_is_bounded_and_drops_the_oldest_targets_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    limit = 2
    monkeypatch.setattr(exploration_module, "_MAX_QUEUED_TARGETS", limit)
    children = ["a", "b", "c", "d", "e", "f"]
    connector = TargetConnector({}, order=ExplorationOrder.NEWEST_FIRST)
    env = open_exploration(connector, settings=CrawlSettings(crawl_state_target_page_size=limit))
    queue_sizes: list[int] = []
    connector.targets = {"root": [FoundTarget(child) for child in children]} | {
        child: [lambda: queue_sizes.append(len(env.exploration._queue))] for child in children
    }

    drain_exploration(env)

    assert max(queue_sizes) < limit
    # 捨てたものは後で読み直し、後に見つけたものから、全部を 1 回ずつ調べる。
    assert connector.explored_keys == ["root", *reversed(children)]


def linked_pages() -> dict[str, list[object]]:
    """どのページも、同じ共通のリンクを持つ。"""
    pages = ["a", "b", "c", "d"]
    common = [FoundTarget("nav"), FoundTarget("help")]
    return {"root": [*common, *(FoundTarget(page) for page in pages)]} | {
        page: list(common) for page in pages
    }


def explore_and_record_the_added_keys(connector: TargetConnector) -> list[str]:
    env = open_exploration(connector, settings=CrawlSettings(crawl_state_write_batch_size=1))
    added_keys: list[str] = []
    add_targets = env.store.add_targets

    def record(ref: object, targets: Sequence[object]) -> object:
        added_keys.extend(target.key for target in targets)  # type: ignore[attr-defined]
        return add_targets(ref, targets)  # type: ignore[arg-type]

    env.store.add_targets = record  # type: ignore[assignment,method-assign]
    drain_exploration(env)
    assert len(env.exploration._written_keys._digests) <= exploration_module._MAX_REMEMBERED_KEYS
    return added_keys


def test_a_link_repeated_on_many_pages_is_written_once() -> None:
    added_keys = explore_and_record_the_added_keys(TargetConnector(linked_pages()))

    assert sorted(added_keys) == ["a", "b", "c", "d", "help", "nav"]


def test_forgetting_written_keys_does_not_change_what_is_explored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(exploration_module, "_MAX_REMEMBERED_KEYS", 2)
    connector = TargetConnector(linked_pages())

    added_keys = explore_and_record_the_added_keys(connector)

    assert added_keys.count("nav") > 1  # 忘れたキーは書き直すが、ストアが無視する。
    assert connector.explored_keys == ["root", "nav", "help", "a", "b", "c", "d"]
