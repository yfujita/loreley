"""ソース削除は、そのソースのクロール状態も削除する(crawl-state の 8章。順 3 の後)。"""

from loreley_crawler.common.errors import StoreUnavailableError
from loreley_crawler.crawl_state import NewDocument, RunRef
from tests.jobs.support import SOURCE_ID
from tests.source_delete.support import OTHER_SOURCE_ID, SourceDeleteEnv, source_delete_env

NUM_DOCUMENTS = 5


def seed_state(env: SourceDeleteEnv, source_id: str) -> None:
    env.crawl_state.add_documents(
        RunRef(source_id, "job-old"),
        [
            NewDocument(f"id-{i}", f"name-{i}", f"name-{i}", None, None, i)
            for i in range(NUM_DOCUMENTS)
        ],
    )


def sources_with_state(env: SourceDeleteEnv) -> set[str]:
    return {ref.source_id for ref, _ in env.crawl_state.data.documents}


def test_the_crawl_state_of_the_source_is_deleted_in_small_steps() -> None:
    with source_delete_env() as env:
        seed_state(env, SOURCE_ID)
        seed_state(env, OTHER_SOURCE_ID)

        job = env.run()

    assert job["status"] == "succeeded"
    assert sources_with_state(env) == {OTHER_SOURCE_ID}
    # 5 件を 2 件ずつ消し、最後に 0 件を確かめる。
    assert len(env.crawl_state.behavior.calls_of("delete_source")) == 4


def test_a_lost_lock_stops_before_the_next_step_of_the_state_deletion() -> None:
    with source_delete_env() as env:
        seed_state(env, SOURCE_ID)
        env.crawl_state.behavior.before(
            "delete_source", lambda: env.heartbeat.record_loss("lock_taken_over")
        )

        job = env.run()

    assert (job["status"], job["failure_reason"]) == ("failed", "lock_lost")
    assert len(env.crawl_state.behavior.calls_of("delete_source")) == 1
    assert sources_with_state(env) == {SOURCE_ID}


def test_a_store_failure_fails_the_job_and_keeps_the_later_steps() -> None:
    with source_delete_env() as env:
        env.crawl_state.behavior.inject("delete_source", StoreUnavailableError("down"), times=None)

        job = env.run()

    assert (job["status"], job["failure_reason"]) == ("failed", "store_unavailable")
    assert env.source_body() is not None
    assert env.indexer_calls()[-1] == "delete_documents"
