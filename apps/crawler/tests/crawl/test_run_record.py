"""クロール状態の実行の記録(crawl-state の 6章・9a)。"""

import pytest

from loreley_crawler.connectors.interface import DocumentRef
from loreley_crawler.crawl_state import RunState, RunStatus, StoredRun
from loreley_crawler.infrastructure.indexer_client import FailureType
from tests.crawl.support import CrawlEnv, crawl_env, document_id_of, run_full
from tests.fakes.fake_connector import NEXT, fetched_document
from tests.fakes.session_stream import Completed
from tests.jobs.support import JOB_ID, SOURCE_ID


def stored_run(env: CrawlEnv) -> RunState | None:
    stored = env.crawl_state.load_run(SOURCE_ID)
    if stored is None:
        return None
    assert isinstance(stored, StoredRun)
    return stored.state


def test_the_run_is_removed_after_the_finish_notice_is_accepted() -> None:
    with crawl_env(files={"a": b"x"}) as env:
        assert run_full(env)["status"] == "succeeded"

        assert stored_run(env) is None


def test_the_run_stays_resumable_when_the_crawl_fails() -> None:
    items = [DocumentRef("a", "a"), RuntimeError("boom")]
    with crawl_env(items=items) as env:
        assert run_full(env)["status"] == "failed"

        state = stored_run(env)
        assert state is not None
        assert (state.ref.run_id, state.job_id, state.attempt) == (JOB_ID, JOB_ID, 1)
        assert (state.status, state.unresumable_reason) == (RunStatus.ACTIVE, None)
        assert state.expected_enumerated_count == 1


def test_a_failure_that_would_repeat_makes_the_run_unresumable() -> None:
    items = [DocumentRef("a\\b", "1"), DocumentRef("a/b", "2"), Completed()]
    with crawl_env(items=items) as env:
        assert run_full(env)["failure_reason"] == "external_id_collision"

        state = stored_run(env)
        assert state is not None
        assert state.status is RunStatus.UNRESUMABLE
        assert state.unresumable_reason == "external_id_collision"


def test_a_missing_document_record_makes_the_run_unresumable() -> None:
    with crawl_env(files={"a": b"x"}) as env:
        # 取得の前に、保存した文書の記録が失われる。
        env.connector.behavior.before("fetch", env.crawl_state.data.documents.clear)

        body = run_full(env)

        assert body["failure_reason"] == "internal_error"
        state = stored_run(env)
        assert state is not None
        assert state.unresumable_reason == "state_count_mismatch"


def test_a_crawl_that_cannot_start_keeps_the_previous_run() -> None:
    items = [DocumentRef("a", "a"), RuntimeError("boom")]
    with crawl_env(items=items) as env:
        run_full(env)
        previous = env.crawl_state.load_run(SOURCE_ID)

    with crawl_env(files={"a": b"x"}) as second:
        second.crawl_state.data.runs.update(env.crawl_state.data.runs)
        second.indexer.behavior.inject("start_crawl", RuntimeError("indexer is down"), times=None)

        assert run_full(second)["status"] == "failed"

        assert second.crawl_state.load_run(SOURCE_ID) == previous


def test_a_new_crawl_replaces_the_previous_run() -> None:
    with crawl_env(items=[RuntimeError("boom")]) as env:
        run_full(env)

    with crawl_env(files={"a": b"x"}) as second:
        second.crawl_state.data.runs.update(env.crawl_state.data.runs)
        states: list[RunState | None] = []
        second.connector.behavior.before(NEXT, lambda: states.append(stored_run(second)))

        run_full(second)

        [state] = states
        assert state is not None
        assert state.expected_enumerated_count == 0
        assert stored_run(second) is None


@pytest.mark.parametrize("failure", [FailureType.DOCUMENT_REJECTED, FailureType.OVERSIZE])
def test_documents_that_were_not_registered_are_not_taken_again(failure: FailureType) -> None:
    documents = {name: fetched_document(name.encode()) for name in ("a", "b")}
    items = [DocumentRef("a", "a"), DocumentRef("b", "b"), Completed()]
    with crawl_env(items=items, documents=documents) as env:
        env.indexer.registration_failures["a"] = failure

        body = run_full(env)

        assert body["status"] == "succeeded"
        assert body["registration"]["created_count"] == 1
        assert [ref.locator for ref, _ in env.connector.fetch_calls].count("b") == 1
        assert document_id_of("a") not in env.skip_record_ids()
