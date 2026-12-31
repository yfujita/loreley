"""再開の判定(crawl-state の 5.2。`decide_resume`)。表の全行と、順序。"""

from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from loreley_crawler.crawl.resume import NewRun, NewRunReason, ResumableRun, decide_resume
from loreley_crawler.crawl_state import (
    Compatibility,
    MalformedRun,
    RunRef,
    RunState,
    RunStatus,
    StoredRun,
)
from tests.fakes.clock import DEFAULT_NOW

MAX_AGE = timedelta(days=7)
CURRENT = Compatibility(
    format_version=1,
    connector_type="file_system",
    connector_config_digest="digest",
    force_delete=False,
    rewrite_mode=False,
    max_raw_bytes=100,
)
REF = RunRef("docs", "job-1")
STATE = RunState(
    ref=REF,
    job_id="job-2",
    attempt=2,
    status=RunStatus.ACTIVE,
    unresumable_reason=None,
    compatibility=CURRENT,
    started_at=DEFAULT_NOW,
    updated_at=DEFAULT_NOW,
    expected_enumerated_count=10,
)

OTHER_FORMAT = {"compatibility": replace(CURRENT, format_version=2)}
OTHER_SIZE_LIMIT = {"compatibility": replace(CURRENT, max_raw_bytes=99)}
TOO_OLD = {"updated_at": DEFAULT_NOW - MAX_AGE - timedelta(seconds=1)}
EXPIRED = {"status": RunStatus.UNRESUMABLE, "unresumable_reason": "expired"}
UNRESUMABLE = {"status": RunStatus.UNRESUMABLE, "unresumable_reason": "state_count_mismatch"}


def decide(
    stored: StoredRun | MalformedRun | None,
    *,
    requested: bool = True,
    succeeded_jobs: tuple[str, ...] = (),
    num_enumerated: int = 10,
) -> NewRun | ResumableRun:
    return decide_resume(
        requested=requested,
        load_run=lambda: stored,
        compatibility=CURRENT,
        now=DEFAULT_NOW,
        max_age=MAX_AGE,
        has_job_succeeded=lambda job_id: job_id in succeeded_jobs,
        count_enumerated=lambda _ref: num_enumerated,
    )


def stored_with(**changes: Any) -> StoredRun:
    return StoredRun(replace(STATE, **changes), version=1)


def test_nothing_is_read_when_resuming_is_not_requested() -> None:
    def fail(*_args: object) -> None:
        raise AssertionError("must not be read")

    decision = decide_resume(
        requested=False,
        load_run=fail,
        compatibility=CURRENT,
        now=DEFAULT_NOW,
        max_age=MAX_AGE,
        has_job_succeeded=fail,
        count_enumerated=fail,
    )

    assert decision == NewRun(None)


@pytest.mark.parametrize("num_enumerated", [10, 11])
def test_a_matching_run_is_resumed(num_enumerated: int) -> None:
    stored = stored_with()

    assert decide(stored, num_enumerated=num_enumerated) == ResumableRun(stored, num_enumerated)


def test_a_run_updated_just_within_the_period_is_resumed() -> None:
    stored = stored_with(updated_at=DEFAULT_NOW - MAX_AGE)

    assert isinstance(decide(stored), ResumableRun)


def test_no_record_is_no_saved_state() -> None:
    assert decide(None) == NewRun(NewRunReason.NO_SAVED_STATE)


def test_the_record_of_a_succeeded_job_is_no_saved_state_before_anything_else() -> None:
    stored = stored_with(**OTHER_FORMAT, **EXPIRED)

    decision = decide(stored, succeeded_jobs=("job-2",))

    assert decision == NewRun(NewRunReason.NO_SAVED_STATE)


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        (OTHER_FORMAT, NewRunReason.CRAWLER_CHANGED),
        (OTHER_SIZE_LIMIT, NewRunReason.CRAWLER_CHANGED),
        (TOO_OLD, NewRunReason.EXPIRED),
        (EXPIRED, NewRunReason.EXPIRED),
        (UNRESUMABLE, NewRunReason.PREVIOUS_RUN_NOT_RESUMABLE),
        (
            {"compatibility": replace(CURRENT, connector_type="web")},
            NewRunReason.SOURCE_CONFIG_CHANGED,
        ),
        (
            {"compatibility": replace(CURRENT, connector_config_digest="other")},
            NewRunReason.SOURCE_CONFIG_CHANGED,
        ),
        ({"compatibility": replace(CURRENT, force_delete=True)}, NewRunReason.OPTIONS_CHANGED),
        ({"compatibility": replace(CURRENT, rewrite_mode=True)}, NewRunReason.OPTIONS_CHANGED),
    ],
)
def test_each_row_of_the_table(changes: dict[str, Any], reason: NewRunReason) -> None:
    assert decide(stored_with(**changes)) == NewRun(reason)


def test_an_unreadable_record_is_crawler_changed() -> None:
    assert decide(MalformedRun(version=1)) == NewRun(NewRunReason.CRAWLER_CHANGED)


OTHER_CONFIG_AND_OPTIONS = replace(CURRENT, connector_config_digest="other", force_delete=True)


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        (
            {"compatibility": replace(CURRENT, format_version=2), **TOO_OLD},
            NewRunReason.CRAWLER_CHANGED,
        ),
        ({**TOO_OLD, **UNRESUMABLE}, NewRunReason.EXPIRED),
        (
            {**UNRESUMABLE, "compatibility": OTHER_CONFIG_AND_OPTIONS},
            NewRunReason.PREVIOUS_RUN_NOT_RESUMABLE,
        ),
        ({"compatibility": OTHER_CONFIG_AND_OPTIONS}, NewRunReason.SOURCE_CONFIG_CHANGED),
    ],
)
def test_the_earlier_row_wins(changes: dict[str, Any], reason: NewRunReason) -> None:
    assert decide(stored_with(**changes), num_enumerated=0) == NewRun(reason)


def test_missing_document_records_make_the_run_not_resumable() -> None:
    assert decide(stored_with(), num_enumerated=9) == NewRun(
        NewRunReason.PREVIOUS_RUN_NOT_RESUMABLE
    )
