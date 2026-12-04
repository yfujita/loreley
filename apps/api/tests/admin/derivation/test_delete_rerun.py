"""削除の再実行(EP-05 の `rerun_of`)が成り立つ削除ジョブの判定(B 3.5)。"""

import pytest

from loreley_api.admin.base.codes import JobStatus
from loreley_api.admin.derivation.delete_rerun import is_rerunnable_delete_job

RERUN_OF = "job-20261201T000000Z-aaaaaaaa"
OTHER_JOB = "job-20261202T000000Z-bbbbbbbb"


@pytest.mark.parametrize(
    ("latest_delete_job_id", "latest_delete_status", "expected"),
    [
        # 最新の削除ジョブが指定と一致し、保存上 `failed` のときだけ成り立つ。
        (RERUN_OF, JobStatus.FAILED, True),
        # 一致しても `failed` 以外は成り立たない(リース切れの `running` を含む)。
        (RERUN_OF, JobStatus.QUEUED, False),
        (RERUN_OF, JobStatus.RUNNING, False),
        (RERUN_OF, JobStatus.SUCCEEDED, False),
        (RERUN_OF, JobStatus.PARTIALLY_SUCCEEDED, False),
        (RERUN_OF, JobStatus.CANCELLED, False),
        # 読めない状態(`None`)は、確かめられないので成り立たない。
        (RERUN_OF, None, False),
        # 最新の削除ジョブが別のもの(古い ID を指定した)。`failed` でも成り立たない。
        (OTHER_JOB, JobStatus.FAILED, False),
        (OTHER_JOB, JobStatus.RUNNING, False),
        (OTHER_JOB, None, False),
        # 削除ジョブがない。
        (None, None, False),
        (None, JobStatus.FAILED, False),
    ],
)
def test_only_the_failed_latest_delete_job_that_is_specified_can_be_rerun(
    latest_delete_job_id: str | None, latest_delete_status: JobStatus | None, expected: bool
) -> None:
    assert (
        is_rerunnable_delete_job(
            rerun_of=RERUN_OF,
            latest_delete_job_id=latest_delete_job_id,
            latest_delete_status=latest_delete_status,
        )
        is expected
    )


def test_the_job_id_is_compared_exactly() -> None:
    """大文字小文字・前後の空白・前方一致を同じとみなさない。"""
    for similar in (
        RERUN_OF.upper(),
        f" {RERUN_OF}",
        f"{RERUN_OF} ",
        RERUN_OF[:-1],
        RERUN_OF + "x",
    ):
        assert not is_rerunnable_delete_job(
            rerun_of=RERUN_OF, latest_delete_job_id=similar, latest_delete_status=JobStatus.FAILED
        )
