"""登録結果の集計(`RegistrationTally`。architecture 7.7。テスト観点 #20)と連続スキップの計数。"""

import pytest

from loreley_crawler.crawl import ConsecutiveSkipCounter, CrawlSettings, RegistrationTally
from loreley_crawler.crawl_state import RunTotals
from loreley_crawler.infrastructure.indexer_client import Change, DocumentRegistered
from loreley_crawler.jobs import SkipStage


def registered(
    document_id: str, change: Change = Change.CREATED, *, extract_failed: bool = False
) -> DocumentRegistered:
    return DocumentRegistered(f"{document_id}.txt", document_id, change, extract_failed)


def test_a_new_tally_is_zero_and_partial() -> None:
    assert RegistrationTally().to_record(enumerated_count=0) == {
        "enumerated_count": 0,
        "created_count": 0,
        "updated_count": 0,
        "unchanged_count": 0,
        "skipped_count": 0,
        "oversize_count": 0,
        "error_count": 0,
        "invalid_id_count": 0,
        "partial": True,
    }


def test_the_record_contains_only_json_types() -> None:
    tally = RegistrationTally()
    tally.record_registered(registered("a"))
    tally.record_skipped()
    tally.record_oversize()
    tally.record_invalid_id()

    record = tally.to_record(enumerated_count=4)

    assert all(type(value) in (int, bool) for value in record.values())
    assert record["skipped_count"] == 1
    assert record["oversize_count"] == 1
    assert record["invalid_id_count"] == 1


def test_registered_documents_are_counted_by_their_change() -> None:
    tally = RegistrationTally()

    tally.record_registered(registered("a"))
    tally.record_registered(registered("b", Change.UPDATED, extract_failed=True))
    tally.record_registered(registered("c", Change.UNCHANGED))

    record = tally.to_record(enumerated_count=3)
    assert (record["created_count"], record["updated_count"], record["unchanged_count"]) == (
        1,
        1,
        1,
    )
    assert record["error_count"] == 1
    assert tally.registered_count == 3


def test_the_counts_start_from_the_saved_state() -> None:
    totals = RunTotals(
        pending_retry_targets=0,
        pending_targets=0,
        counted_targets=0,
        secret_url_excluded_count=0,
        pending_documents=1,
        created=2,
        updated=3,
        unchanged=4,
        extract_failed=5,
        skipped=6,
        oversize=7,
        invalid=8,
        max_seq=40,
    )
    tally = RegistrationTally()

    tally.carry_over(totals)

    assert tally.to_record(enumerated_count=23) == {
        "enumerated_count": 23,
        "created_count": 2,
        "updated_count": 3,
        "unchanged_count": 4,
        "skipped_count": 6,
        "oversize_count": 7,
        "error_count": 5,
        "invalid_id_count": 8,
        "partial": True,
    }


def test_finalize_makes_partial_false() -> None:
    tally = RegistrationTally()
    assert tally.partial is True

    tally.finalize()

    assert tally.partial is False
    assert tally.to_record(enumerated_count=0)["partial"] is False


# --- ConsecutiveSkipCounter ---


def test_the_limit_is_reached_after_that_many_consecutive_skips_of_a_stage() -> None:
    counter = ConsecutiveSkipCounter(3)

    assert [counter.record_skip(SkipStage.FETCH) for _ in range(3)] == [False, False, True]


def test_a_success_resets_only_its_own_stage() -> None:
    counter = ConsecutiveSkipCounter(3)
    counter.record_skip(SkipStage.FETCH)
    counter.record_skip(SkipStage.FETCH)
    counter.record_skip(SkipStage.INDEX)
    counter.record_skip(SkipStage.INDEX)

    counter.record_success(SkipStage.FETCH)

    assert counter.record_skip(SkipStage.FETCH) is False  # 取得段階は 1 に戻った
    assert counter.record_skip(SkipStage.INDEX) is True  # 登録段階は 3 件目(リセットされていない)


def test_the_stages_are_counted_separately() -> None:
    counter = ConsecutiveSkipCounter(3)

    assert counter.record_skip(SkipStage.FETCH) is False
    assert counter.record_skip(SkipStage.INDEX) is False
    assert counter.record_skip(SkipStage.FETCH) is False
    assert counter.record_skip(SkipStage.INDEX) is False


def test_the_counter_rejects_a_non_positive_limit() -> None:
    with pytest.raises(ValueError, match="limit"):
        ConsecutiveSkipCounter(0)


@pytest.mark.parametrize(
    "name",
    [
        "chunk_size",
        "last_seen_max_ids",
        "batch_max_documents",
        "batch_max_raw_bytes",
        "consecutive_skip_limit",
        "invalid_id_example_limit",
    ],
)
def test_settings_must_be_positive(name: str) -> None:
    with pytest.raises(ValueError, match=name):
        CrawlSettings(**{name: 0})


def test_default_settings_are_the_provisional_values_of_architecture_11() -> None:
    settings = CrawlSettings()

    assert settings.chunk_size == 500
    assert settings.last_seen_max_ids == 500
    assert settings.batch_max_documents == 20
    assert settings.batch_max_raw_bytes == 32 * 1024 * 1024
    assert settings.consecutive_skip_limit == 20
    assert settings.invalid_id_example_limit == 20


def test_retry_skips_neither_count_nor_reset_the_consecutive_skips() -> None:
    counter = ConsecutiveSkipCounter(3)
    counter.record_skip(SkipStage.FETCH)
    counter.record_skip(SkipStage.FETCH)

    for _ in range(5):
        counter.record_retry_skip()

    assert counter.record_skip(SkipStage.FETCH) is True


def test_a_source_check_is_due_after_that_many_retry_skips_without_a_success() -> None:
    counter = ConsecutiveSkipCounter(3)

    def due_after_each_of(num_skips: int) -> list[bool]:
        due = []
        for _ in range(num_skips):
            counter.record_retry_skip()
            due.append(counter.is_source_check_due)
        return due

    assert due_after_each_of(3) == [False, False, True]
    counter.record_source_available()
    assert due_after_each_of(2) == [False, False]
    counter.record_success(SkipStage.INDEX)
    assert due_after_each_of(3) == [False, False, True]
