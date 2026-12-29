"""データソースの登録・更新・削除(EP-03・04・05。C 4章。D 5.1・5.4)。

Admin API が検証するのは自身の責務の範囲だけ(B 2.4)。`connector_config` の中身・`schedule_cron` の
書式・`connector_type` の値は検証せず、Crawler に任せる(複製しない。AAPI-K-5)。検証に違反があれば、
Crawler に送らずに 400 `invalid_request`(違反はすべて返す。値は載せない)。通れば、TTL(日 → 秒)と
しきい値(% → 0〜1)を十進数で換算して Crawler に中継し、返ってきた保存内容を応答の単位に戻す。
"""

import math
from dataclasses import dataclass
from functools import partial

from loreley_api.admin.base.codes import Reason
from loreley_api.admin.base.constants import DESCRIPTION_MAX_CHARS
from loreley_api.admin.base.errors import (
    FieldViolation,
    crawler_error,
    delete_rerun_not_allowed,
    invalid_request,
    source_config_not_found,
    unavailable,
)
from loreley_api.admin.crawler_mapping import CrawlerOperation, TtlField
from loreley_api.admin.derivation.delete_rerun import is_rerunnable_delete_job
from loreley_api.admin.derivation.job_view import read_job_brief
from loreley_api.admin.derivation.rerun import SourceCondition, source_condition_of
from loreley_api.admin.derivation.units import (
    InvalidValue,
    percent_to_ratio,
    ttl_days_to_seconds,
    validate_min_delete_count,
    validate_ttl_seconds,
)
from loreley_api.admin.schemas.common import JobAccepted, SourceSettings
from loreley_api.admin.schemas.sources import RegisterSourceBody, UpdateSourceBody
from loreley_api.admin.services.crawler_relay import CrawlerRelay, WithStatus
from loreley_api.admin.services.crawler_responses import to_job_accepted, to_source_settings
from loreley_api.common.concurrency import CATEGORY_AUTH, CATEGORY_OPENSEARCH, BlockingRunner
from loreley_api.common.results import Failed
from loreley_api.identity import StoreUnavailableError, UserAdminService
from loreley_api.infrastructure.crawler_client import CrawlerClient, CrawlerSourceSettings
from loreley_api.infrastructure.opensearch import JobsReader, SourcesReader


@dataclass(frozen=True)
class _ValidSettings:
    settings: CrawlerSourceSettings
    # リクエストが TTL を指定した項目。Crawler の `ttl` の違反の写し先になる。
    ttl_field: TtlField


class SourceCommandService:
    def __init__(
        self,
        *,
        crawler: CrawlerClient,
        relay: CrawlerRelay,
        sources: SourcesReader,
        jobs: JobsReader,
        users: UserAdminService,
        runner: BlockingRunner,
    ) -> None:
        self._crawler = crawler
        self._relay = relay
        self._sources = sources
        self._jobs = jobs
        self._users = users
        self._runner = runner

    async def register(self, body: RegisterSourceBody) -> WithStatus[SourceSettings]:
        """EP-03。201(新規)または 200(同じ内容がすでに登録されていた)。"""
        valid = _validate_settings(body)
        await self._revoke_permissions_left_on_new_registration(body.source_id)
        succeeded = await self._relay.send(
            CrawlerOperation.REGISTER_SOURCE,
            partial(
                self._crawler.register_source, body.source_id, body.connector_type, valid.settings
            ),
            ttl_field=valid.ttl_field,
        )
        return WithStatus(succeeded.status, _source_settings_of(succeeded.body))

    async def update(self, source_id: str, body: UpdateSourceBody) -> WithStatus[SourceSettings]:
        """EP-04。変更できる項目の全置換。"""
        valid = _validate_settings(body)
        succeeded = await self._relay.send(
            CrawlerOperation.UPDATE_SOURCE,
            partial(self._crawler.update_source, source_id, valid.settings),
            ttl_field=valid.ttl_field,
        )
        return WithStatus(succeeded.status, _source_settings_of(succeeded.body))

    async def start_delete(self, source_id: str, rerun_of: str | None = None) -> JobAccepted:
        """EP-05。ソース削除ジョブの起動(取り消せない削除。確認は画面)。

        `rerun_of`(削除の再実行)を指定したときだけ、Crawler に送る前に状態を検証する(B 3.5)。
        """
        if rerun_of is not None:
            await self._verify_delete_rerun(source_id, rerun_of)
        succeeded = await self._relay.send(
            CrawlerOperation.START_DELETE_JOB,
            partial(self._crawler.start_delete_job, source_id),
            lock_source_id=source_id,
        )
        accepted = to_job_accepted(succeeded.body, has_options=False)
        if accepted is None:
            raise crawler_error()  # 受け付けたかもしれない(B 10.2)
        return accepted

    async def _revoke_permissions_left_on_new_registration(self, source_id: str) -> None:
        """未登録か削除中の `source_id` を登録する前に、利用者の閲覧範囲からその ID を取り除く。

        同じ ID の再登録で、削除前の閲覧権限が生き返るのを防ぐ。削除中も取り除くのは、この読み取りの
        直後に削除が終わると、中継した登録が新規になるため。失敗したら 503 にして、Crawler には
        中継しない。
        """
        found = await self._runner.run(
            CATEGORY_OPENSEARCH, self._sources.get, source_id, ["status"]
        )
        if isinstance(found, Failed):
            raise unavailable()
        document = found.value
        if document is not None and source_condition_of(document.source) is SourceCondition.ACTIVE:
            return
        try:
            await self._runner.run(
                CATEGORY_AUTH, self._users.remove_source_from_all_users, source_id
            )
        except StoreUnavailableError:
            raise unavailable() from None

    async def _verify_delete_rerun(self, source_id: str, rerun_of: str) -> None:
        """データソースが `deleting` で、最新の削除ジョブが `rerun_of` かつ `failed` であること。

        古い削除ジョブから再実行して、再登録された同じ `source_id` のデータソースを消さないため
        (Issue #38)。満たさなければ 409、読み取りの失敗は 503(どちらも Crawler に送らない)。
        設定は `mget`(実時間)で読むので、再登録は確実に検出できる。最新の削除ジョブは検索で、
        反映が最大約 1 秒遅れる。その隙間は Crawler のロック(409 `lock_held`)に任せる(B 3.5)。
        """
        found = await self._runner.run(
            CATEGORY_OPENSEARCH, self._sources.get, source_id, ["status"]
        )
        if isinstance(found, Failed):
            raise unavailable()
        if found.value is None:
            raise source_config_not_found()
        if source_condition_of(found.value.source) is not SourceCondition.DELETING:
            raise delete_rerun_not_allowed()

        summaries = await self._runner.run(
            CATEGORY_OPENSEARCH, self._jobs.latest_by_source, [source_id]
        )
        if isinstance(summaries, Failed):
            raise unavailable()
        summary = summaries.value.get(source_id)
        latest_delete = summary.latest_source_delete if summary is not None else None
        if latest_delete is None:
            raise delete_rerun_not_allowed()
        latest_delete_job = read_job_brief(latest_delete.record_id, latest_delete.source)
        if not is_rerunnable_delete_job(
            rerun_of=rerun_of,
            latest_delete_job_id=latest_delete_job.job_id,
            latest_delete_status=latest_delete_job.status,
        ):
            raise delete_rerun_not_allowed()


def _source_settings_of(crawler_body: dict[str, object]) -> SourceSettings:
    settings = to_source_settings(crawler_body)
    if settings is None:
        raise crawler_error()  # 保存したかもしれない(B 10.2)
    return settings


def _validate_settings(body: UpdateSourceBody) -> _ValidSettings:
    """範囲・桁・排他の検証と、単位の換算(B 2.4・2.8)。違反はすべて返す。"""
    violations: list[FieldViolation] = []
    ttl_seconds = _ttl_seconds_of(body, violations)
    ratio_threshold = _or_violation(
        percent_to_ratio(body.ratio_threshold_percent), "ratio_threshold_percent", violations
    )
    min_delete_count = _or_violation(
        validate_min_delete_count(body.min_delete_count), "min_delete_count", violations
    )
    description = _normalized_description(body.description, violations)
    if _contains_non_finite_number(body.connector_config):
        # JSON にできない値は Crawler に送れない(中身の検証ではなく、送信の前提)。
        violations.append(FieldViolation("connector_config", Reason.TYPE))
    if violations:
        raise invalid_request(violations)

    # 違反を足した検証は必ず `None` を返す。違反がなければ、換算の結果はすべて値がある。
    assert ttl_seconds is not None
    assert ratio_threshold is not None
    assert min_delete_count is not None
    return _ValidSettings(
        settings=CrawlerSourceSettings(
            connector_config=body.connector_config,
            ttl_seconds=ttl_seconds,
            ratio_threshold=ratio_threshold,
            min_delete_count=min_delete_count,
            schedule_cron=body.schedule_cron,
            description=description,
        ),
        ttl_field="ttl_days" if body.ttl_days is not None else "ttl_seconds",
    )


def _normalized_description(
    description: str | None, violations: list[FieldViolation]
) -> str | None:
    """前後の空白を除き、空なら `null`。除いたあとのコードポイント数が上限を超えたら `range`。

    孤立サロゲートはここでは弾かない(Crawler の 400 `format` を写像で返す。複製しない。AAPI-K-5)。
    """
    if description is None:
        return None
    normalized = description.strip()
    if normalized == "":
        return None
    if len(normalized) > DESCRIPTION_MAX_CHARS:
        violations.append(FieldViolation("description", Reason.RANGE))
        return None
    return normalized


def _ttl_seconds_of(body: UpdateSourceBody, violations: list[FieldViolation]) -> int | None:
    """TTL(秒)。`ttl_days` と `ttl_seconds` は、どちらか一方が必須(B 2.4)。

    排他・必須の違反は、どちらの場合も `ttl_days` に付ける(B 3.3 の例)。
    """
    if body.ttl_days is not None and body.ttl_seconds is not None:
        violations.append(FieldViolation("ttl_days", Reason.EXCLUSIVE))
        return None
    if body.ttl_days is not None:
        return _or_violation(ttl_days_to_seconds(body.ttl_days), "ttl_days", violations)
    if body.ttl_seconds is not None:
        return _or_violation(validate_ttl_seconds(body.ttl_seconds), "ttl_seconds", violations)
    violations.append(FieldViolation("ttl_days", Reason.REQUIRED))
    return None


def _or_violation[T](
    value: T | InvalidValue, field: str, violations: list[FieldViolation]
) -> T | None:
    """検証に通った値はそのまま返す。違反なら `violations` に足して `None`。"""
    if isinstance(value, InvalidValue):
        violations.append(FieldViolation(field, value.reason))
        return None
    return value


def _contains_non_finite_number(value: object) -> bool:
    """入れ子の値に、`NaN`・無限大(`1e999` は `inf` に読まれる)があるか。再帰しない。"""
    pending = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, float) and not math.isfinite(current):
            return True
        if isinstance(current, dict):
            pending.extend(current.values())
        elif isinstance(current, list):
            pending.extend(current)
    return False
