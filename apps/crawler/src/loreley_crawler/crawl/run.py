"""`CrawlRun`: 1 つのクロールジョブの実行状態と、実行開始の後の段階(module 4.5)。

実行開始(`prepare_crawl`)が整えたものを受けて、次の段階を進める。段階の順は architecture 4.5:
- 手順 8 の後半: `decide_resume`(再開するかの判定と、ジョブ記録の `resume`)
- 手順 9: `send_start_notice`(開始通知)
- 手順 9a・10: `process_chunks`(新規なら実行の記録を書き、再開なら保存した状態を引き継いでから、
  探索(`Exploration`)を進めながら、チャンク処理(`last-seen` -> 取得 -> バッチ登録を、取得と登録を
  交互に)を行う。列挙中のスキップは集計して続け、連続が上限に達したら打ち切る。最後に、未処理が
  残っていないことを確かめる)
- 手順 11: `finalize_registration`(識別子エラーと 0 件列挙の警告、登録結果の `partial=false` での
  確定)、`purge_document_records`(スキップ記録・原本サイズ超過記録の整理)、`send_finish_notice`
  (終了通知の固定・送信。202 は受理の確認ではない。受理されたら実行の記録を消す)
- 手順 12: `poll_deletion_status`(削除結果のポーリングと、確認結果の区分)
- 手順 13: 最終状態の記録は呼び出し側(`CrawlExecutor`)。`final_changes` が記録の内容を作る

状態: 登録結果の件数(`tally`)、探索(`enumeration`)、識別子エラーの例(`invalid_id_examples`)、
列挙中のスキップの集計、警告(`warnings`)、設定スナップショット(`snapshot`)、開始通知の成否
(`start_notice_sent`)、`enumeration_completed` の送信の開始(`finish_send_started`)。
文書の一覧はメモリに持たず、クロール状態のストアから読む。
`connector_config` は持たない(`prepare_crawl` の局所変数。R11)。

各段階は、失敗を `CrawlFailure`(ジョブを `failed` にすべき失敗)で、中断を `JobInterrupted` で、
Store 層の異常を `StoreUnavailableError` などで送出する。どう終えるか(最終状態・終了通知 `failed`・
`cancelled`)は呼び出し側(`CrawlExecutor`)が決める。リソース(列挙・Connector)は `close` で閉じる。
"""

import logging
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from functools import partial
from typing import Any

from loreley_crawler.common.display_text import format_display_text
from loreley_crawler.common.log_context import ContextLogger, log_context
from loreley_crawler.connectors.interface import (
    ConnectorError,
    EnumerationSkip,
    ErrorCategory,
)
from loreley_crawler.crawl import resume
from loreley_crawler.crawl.batch_registration import (
    BatchBuilder,
    BatchRegistrar,
    PendingDocument,
)
from loreley_crawler.crawl.constants import LOCAL_CHECKS, NO_CHECKS
from loreley_crawler.crawl.dependencies import CrawlDependencies
from loreley_crawler.crawl.enumeration_skips import EnumerationSkipLog
from loreley_crawler.crawl.exploration import Exploration
from loreley_crawler.crawl.failure import CrawlFailure
from loreley_crawler.crawl.fetch_stage import FetchStage
from loreley_crawler.crawl.finish_notice import FinishNotice, fixed_instant
from loreley_crawler.crawl.indexer_calls import IndexerCaller
from loreley_crawler.crawl.outcomes import DocumentOutcomeRecorder
from loreley_crawler.crawl.resume import NewRun, ResumableRun
from loreley_crawler.crawl.run_record import RunRecord, call_store
from loreley_crawler.crawl.skip_counter import ConsecutiveSkipCounter
from loreley_crawler.crawl.snapshot import SettingsSnapshot
from loreley_crawler.crawl.start import PreparedCrawl
from loreley_crawler.crawl.status_polling import (
    PollingResult,
    StatusPoller,
    deletion_summary_record,
)
from loreley_crawler.crawl.tally import RegistrationTally
from loreley_crawler.crawl.warning_log import (
    ENUMERATED_ZERO_AFTER_NONZERO,
    ENUMERATION_ERRORS_SKIPPED,
    FINISH_ID_LIST_OVER_THRESHOLD,
    INVALID_EXTERNAL_ID,
    PAGE_LIMIT_REACHED,
    SECRET_URLS_EXCLUDED,
    WarningLog,
)
from loreley_crawler.crawl_state import (
    STATE_FORMAT_VERSION,
    Compatibility,
    DocumentStatus,
    InvalidDocument,
    RunRef,
    RunTotals,
)
from loreley_crawler.documents import DocumentFetcher, EnumeratedDocument
from loreley_crawler.infrastructure.indexer_client import FinishOutcome
from loreley_crawler.jobs import (
    FAILURE_DETAIL_MAX_CHARS,
    Check,
    DocumentRecordType,
    FailureReason,
    JobContext,
    loggable_id,
)

logger = ContextLogger(logging.getLogger(__name__))

COUNT_CHECK_FAILED_DETAIL = (
    "列挙した文書の数が、登録・スキップ・原本サイズ超過の合計と一致しない(終了通知を送らない)"
)
INCOMPLETE_EXPLORATION_DETAIL = "列挙と文書処理が完了していない(終了通知を送らない)"


class CrawlRun:
    def __init__(
        self, *, prepared: PreparedCrawl, context: JobContext, dependencies: CrawlDependencies
    ) -> None:
        self._prepared = prepared
        self._context = context
        self._dependencies = dependencies
        self._settings = dependencies.settings
        self._tally = RegistrationTally()
        skip_counter = ConsecutiveSkipCounter(self._settings.consecutive_skip_limit)
        self._skip_counter = skip_counter
        self._clock = dependencies.clock
        self._store = dependencies.crawl_state_store
        self._run_record = RunRecord(
            context=context,
            store=self._store,
            clock=self._clock,
            # ソースの実行は、最初のジョブの ID で区別する。
            ref=RunRef(prepared.source_id, context.job_id),
            enumerated_count=lambda: self._exploration.enumerated_count,
        )
        self._outcomes = DocumentOutcomeRecorder(
            context=context,
            source_id=prepared.source_id,
            document_records=dependencies.document_records,
            tally=self._tally,
            skip_counter=skip_counter,
            store=self._store,
            run_record=self._run_record,
            clock=self._clock,
            settle_documents_limit=self._settings.crawl_state_settle_documents,
        )
        self._indexer = IndexerCaller(
            context=context,
            client=dependencies.indexer_client,
            source_id=prepared.source_id,
            lock=prepared.lock,
            snapshot=prepared.snapshot,
            last_seen_max_ids=self._settings.last_seen_max_ids,
        )
        self._fetch_stage = FetchStage(
            context=context,
            fetcher=DocumentFetcher(prepared.connector, settings=dependencies.documents_settings),
            outcomes=self._outcomes,
            skip_counter=skip_counter,
        )
        self._registrar = BatchRegistrar(
            indexer=self._indexer, outcomes=self._outcomes, skip_counter=skip_counter
        )
        self._exploration = Exploration(
            context=context,
            connector=prepared.connector,
            store=self._store,
            run_record=self._run_record,
            tally=self._tally,
            settings=self._settings,
            documents_settings=dependencies.documents_settings,
            clock=self._clock,
        )
        self._warnings = WarningLog(self._settings.warnings_max_entries)
        self._poller = StatusPoller(
            context=context,
            indexer=self._indexer,
            settings=self._settings,
            clock=self._clock,
            warnings=self._warnings,
        )
        self._start_notice_sent = False
        self._finish_send_started = False
        self._is_closed = False
        self._resume_decision: NewRun | ResumableRun | None = None
        # ジョブ記録の `resume`(architecture 3.3.1)。判定の後に作る。
        self._resume_record: dict[str, Any] = {}
        # 探索と文書処理を終えた時点の、保存した状態の件数。
        self._totals: RunTotals | None = None
        self._confirmed_registration: dict[str, Any] | None = None
        self._invalid_id_examples: list[InvalidDocument] = []
        self._enumeration_skips = EnumerationSkipLog()
        self._flushed_registration: dict[str, Any] | None = None
        self._flushed_warnings: list[dict[str, Any]] | None = None

    # --- 状態(6b も使う) ---

    @property
    def source_id(self) -> str:
        return self._prepared.source_id

    @property
    def snapshot(self) -> SettingsSnapshot:
        return self._prepared.snapshot

    @property
    def start_notice_sent(self) -> bool:
        """開始通知が成功した後か。終了通知 `failed` を送ってよい条件の 1 つ(architecture 4.8)。"""
        return self._start_notice_sent

    @property
    def finish_send_started(self) -> bool:
        """`enumeration_completed` の初回の送信を始めた後か(`send_started_at` を記録した後。4.7)。

        始めた後は、取り消しても削除を止められず、終了通知 `failed`・`cancelled` を送らない。
        """
        return self._finish_send_started

    @property
    def warnings(self) -> WarningLog:
        return self._warnings

    @property
    def tally(self) -> RegistrationTally:
        return self._tally

    @property
    def enumeration(self) -> Exploration:
        """探索。`enumerated_count` はここに問い合わせる。"""
        return self._exploration

    @property
    def invalid_id_examples(self) -> tuple[InvalidDocument, ...]:
        """識別子エラーの例(`warnings` 用。上限つき)。件数は `tally.invalid_id_count`。"""
        return tuple(self._invalid_id_examples)

    def registration_record(self) -> dict[str, Any]:
        """ジョブ記録の `registration`(いまの集計。列挙前は 0 件・`partial=true`)。

        確定の後は、保存した状態の件数。
        """
        if self._confirmed_registration is not None:
            return dict(self._confirmed_registration)
        return self._tally.to_record(enumerated_count=self._exploration.enumerated_count)

    # --- 段階 ---

    def decide_resume(self) -> None:
        """再開するか新規にするかを決めて、ジョブ記録に書く(crawl-state の 5.2・5.3)。

        状態はまだ変えない(開始通知を送れないクロールが、中断した実行を消さないため)。
        """
        decision = resume.decide_resume(
            requested=self._prepared.resume_if_available,
            load_run=lambda: call_store(
                self._context, lambda: self._store.load_run(self.source_id)
            ),
            compatibility=self._compatibility(),
            now=self._clock.now(),
            max_age=timedelta(seconds=self._settings.crawl_resume_max_age_seconds),
            has_job_succeeded=lambda job_id: self._dependencies.job_history.has_succeeded(
                job_id, retrier=self._context.retrier(LOCAL_CHECKS)
            ),
            count_enumerated=lambda ref: (
                call_store(self._context, lambda: self._store.summarize(ref)).enumerated
            ),
        )
        self._resume_decision = decision
        self._resume_record = _resume_record_of(decision, job_id=self._context.job_id)
        self._context.update({"resume": self._resume_record})
        _log_crawl_mode(self._resume_record)

    def send_start_notice(self) -> None:
        """開始通知(手順 9)。失敗は `CrawlFailure`(`indexer_unavailable`・`indexer_rejected`)。"""
        self._indexer.start_crawl()
        self._start_notice_sent = True

    def process_chunks(self) -> None:
        """探索が終わり、すべての応答を確認し終えるまで、チャンクを処理する(手順 9a・10)。

        `decide_resume` の後に呼ぶ。実行の記録は、開始通知が成功した後に書く(Indexer が止まって
        いて始められないクロールが、前の実行の状態を消さないため)。列挙の失敗は、以降のチャンクを
        処理せず `CrawlFailure` にする。それまでに登録した文書はそのまま残る(architecture 4.6)。
        """
        if self._resume_decision is None:
            raise RuntimeError("decide_resume has not been called")
        try:
            match self._resume_decision:
                case NewRun():
                    self._start_new()
                case ResumableRun() as resumable:
                    self._start_resumed(resumable)
            self._explore_and_process()
        except ConnectorError as error:
            raise _enumeration_failure(error) from None
        self._confirm_completion()

    def finalize_registration(self) -> None:
        """警告を残し、登録結果を `partial=false` で確定する(手順 11。確定の後は戻さない)。

        0 件列挙の警告は、確定の前に判定する(architecture 7.7。CA-P-52)。警告は観測だけで、
        ジョブの status・終了通知・削除の挙動は変えない。最後に、次のジョブが欠落を見つけられる
        ように、列挙数を実行の記録に書く(crawl-state の 6.4)。
        """
        totals = self._require_totals()
        self._warn_about_invalid_ids(totals.invalid)
        self._warn_about_zero_enumeration(totals.enumerated)
        confirmed = RegistrationTally()
        confirmed.carry_over(totals)
        confirmed.finalize()
        self._tally.finalize()
        self._confirmed_registration = confirmed.to_record(enumerated_count=totals.enumerated)
        self._flush_registration()
        self._flush_warnings()
        self._run_record.save_expected_count()

    def purge_document_records(self) -> None:
        """スキップ記録・原本サイズ超過記録を整理する(手順 11。architecture 6.4)。

        探索が終わり、すべての応答を確認し終えた後にだけ呼ぶ(失敗したクロールで消すと、残すべき
        記録を失う)。記録の種類ごとに、今回もその種類の結果になった文書の記録だけを残す
        (`skip` は今回スキップした文書、`oversize` は今回サイズ超過だった文書)。それ以外
        (今回登録できた・別の種類の結果になった・列挙されなかった文書)の記録は消す。
        """
        retrier = self._context.retrier(LOCAL_CHECKS)
        for record_type in DocumentRecordType:
            self._dependencies.document_records.purge(
                source_id=self.source_id,
                record_type=record_type,
                select_deletable=partial(self._select_deletable_records, record_type),
                retrier=retrier,
            )

    def send_finish_notice(self) -> None:
        """終了通知(`enumeration_completed`)を固定して送る(手順 11。architecture 7.5)。

        次の順に行う。(1)ID 一覧の警告閾値を確認する。(2)内容を組み立てて `finish_notice` に
        保存して固定する(送信前。再送は同じ内容)。(3)取り消し・所有権・メンテナンスを確認する
        (削除の判断のきっかけになる通知なので、喪失・メンテナンス中は送らない)。(4)送信の開始を
        `send_started_at` に記録する(取り消しが有効かの境界。4.7)。(5)送る。
        送信の確認点は取り消しだけ(終了通知は所有確認の対象外。5.7)で、取り消されたらリトライをやめる。
        202 は受理の確認ではない(確認はポーリング)。失敗は `finish_notice_failed`(尽きた・409)か
        `indexer_rejected`。202 を受けたら、再開の対象にしないように実行の記録を消す。
        """
        totals = self._require_totals()
        self.check_the_counts_add_up()
        skipped_ids = self._read_document_ids(DocumentStatus.SKIPPED)
        oversize_ids = self._read_document_ids(DocumentStatus.OVERSIZE)
        id_count = len(skipped_ids) + len(oversize_ids)
        if id_count > self._settings.finish_id_list_warning_threshold:
            # 超えると Indexer が削除の判定を `validation_failed`(`id_limit_exceeded`)にする(7.5)。
            self._warnings.add(
                FINISH_ID_LIST_OVER_THRESHOLD,
                count=id_count,
                threshold=self._settings.finish_id_list_warning_threshold,
            )
            self._flush_warnings()
        notice = FinishNotice.enumeration_completed(
            now=self._clock.now(),
            enumerated_count=totals.enumerated,
            skipped_document_ids=skipped_ids,
            oversize_document_ids=oversize_ids,
        )
        self._save_finish_notice(notice, send_started_at=None)
        self._context.check(Check.ALL)
        self._save_finish_notice(notice, send_started_at=fixed_instant(self._clock.now()))
        self._finish_send_started = True
        self._indexer.finish_crawl(notice, checks=Check.CANCELLATION)
        self._run_record.remove()

    def check_the_counts_add_up(self) -> None:
        """ジョブが数えた件数が、保存した状態の件数と一致しなければならない(crawl-state の 6.4)。

        件数照合(Indexer は `enumerated_count == N_seen + E_missing` のときだけ削除を判断する。
        architecture 7.5)の、Crawler 側の局所的な不変条件。保存した状態の中だけで数えると常に一致
        するので、別に数えた値と比べて、記録の欠落を見つける。成り立たなければ、`CrawlFailure`
        (`internal_error`。値は載せない)にする。壊れた集計をもとに、記録の整理も削除の判断の
        きっかけになる通知も行わないよう、**整理の前**(登録結果の確定の直後)に呼ぶ。
        `send_finish_notice` も、送信の前に確認する(二重防御。安価な足し算)。
        """
        totals = self._require_totals()
        is_consistent = (
            totals.enumerated == self._exploration.enumerated_count
            and totals.created + totals.updated + totals.unchanged == self._tally.registered_count
            and totals.skipped == self._tally.skipped_count
            and totals.oversize == self._tally.oversize_count
        )
        if not is_consistent:
            raise _count_check_failure()

    def record_abnormal_end(self, unresumable_reason: str | None) -> None:
        """失敗・取り消しで終えることを、実行の記録に残す(crawl-state の 6.3)。"""
        self._run_record.record_abnormal_end(unresumable_reason)

    def poll_deletion_status(self) -> PollingResult:
        """削除結果が終端状態になるまでポーリングする(手順 12。確認結果の区分を返す)。"""
        return self._poller.poll()

    def notify_outcome(self, outcome: FinishOutcome) -> None:
        """終了通知 `failed`・`cancelled` を、可能なら送る(届かなくてよい。architecture 4.7・4.8)。

        開始通知が成功した後で、`enumeration_completed` の初回の送信を始める前に限る。
        送信を始めた後は、受理の有無が不明で、別の内容は Indexer が 409
        `finish_content_mismatch` で拒否し、元の `failure_reason` を `finish_notice_failed` に
        上書きしかねないので送らない。内容は `outcome`・`source_id`・`finished_at` だけで、
        送る前に `finish_notice` に固定する(固定済みの `enumeration_completed` は、まだ届いて
        いないので置き換える)。確認点は通さない(所有・取り消し・メンテナンスの確認の対象外)。
        失敗は握りつぶして記録する(呼び出し側の最終状態の記録を妨げない)。
        """
        if not self._start_notice_sent or self._finish_send_started:
            return
        try:
            notice = FinishNotice.without_counts(outcome, now=self._clock.now())
            self._save_finish_notice(notice, send_started_at=None)
            self._indexer.finish_crawl(notice, checks=NO_CHECKS)
        except Exception as error:
            logger.warning(
                "could not send the %s finish notice: error=%s", outcome.value, type(error).__name__
            )

    def abort_polling_on_cancel(self) -> PollingResult | None:
        """ポーリング中に取り消されたとき、確認を打ち切る(`unconfirmed`。警告を残す)。

        ポーリングに入っていなければ None(確認結果の区分は書かない)。
        """
        return self._poller.abort_on_cancel()

    def final_changes(self, polling: PollingResult | None) -> dict[str, Any]:
        """最終状態と一緒に記録する項目(JSON の型): 登録結果・警告・確認結果の区分・削除結果の要約。

        登録結果は、確定前なら `partial=true` のまま(確定後は `false`。CA-K-15)。
        `polling` が None なら、確認結果の区分は書かない(確認に入っていない・終えられなかった)。
        """
        # 列挙を終える前の失敗・取り消しでも、それまでのスキップを残す(architecture 3.3.1)。
        self._warn_about_enumeration_skips()
        changes: dict[str, Any] = {"registration": self.registration_record()}
        if polling is not None:
            changes["confirmation"] = polling.confirmation.value
            summary = deletion_summary_record(polling)
            if summary is not None:
                changes["deletion_summary"] = summary
        warnings = self._warnings.to_record()
        if warnings:
            changes["warnings"] = warnings
        return changes

    def close(self) -> None:
        """列挙と Connector を閉じる(正常・異常・取り消しのいずれでも)。何度呼んでもよい。"""
        if self._is_closed:
            return
        self._is_closed = True
        _close_quietly(self._exploration.close, "enumeration")
        _close_quietly(self._prepared.connector.close, "connector")

    def _require_totals(self) -> RunTotals:
        if self._totals is None:
            raise RuntimeError("the exploration has not completed")
        return self._totals

    def _save_finish_notice(
        self, notice: FinishNotice, *, send_started_at: datetime | None
    ) -> None:
        self._context.update(
            {"finish_notice": notice.to_record(self.source_id, send_started_at=send_started_at)}
        )

    def _warn_about_invalid_ids(self, count: int) -> None:
        if count == 0:
            return
        limit = self._settings.invalid_id_example_limit
        self._invalid_id_examples = call_store(
            self._context,
            lambda: self._store.list_invalid_documents(self._run_record.ref, limit=limit),
        )
        self._warnings.add(
            INVALID_EXTERNAL_ID,
            count=count,
            examples=[
                {"reason": example.error_message, "external_id": example.display_external_id}
                for example in self._invalid_id_examples
            ],
        )

    def _warn_about_enumeration_skips(self) -> None:
        details = self._enumeration_skips.to_warning_details()
        if details is not None:
            self._warnings.add(ENUMERATION_ERRORS_SKIPPED, **details)

    def _warn_about_page_limit(self) -> None:
        """探索が処理量の上限で打ち切られていれば、上限の値を警告に残す。"""
        max_pages = self._exploration.truncated_at
        if max_pages is not None:
            self._warnings.add(PAGE_LIMIT_REACHED, max_pages=max_pages)

    def _warn_about_secret_urls(self) -> None:
        """認証値を含みうるため範囲外にした URL があれば、件数だけを警告に残す(URL は載せない)。"""
        count = self._exploration.summarize().secret_url_excluded_count
        if count > 0:
            self._warnings.add(SECRET_URLS_EXCLUDED, count=count)

    def _warn_about_zero_enumeration(self, enumerated_count: int) -> None:
        """今回 0 件で、直前に完了したクロールが 1 件以上なら警告する(マウント外れの手がかり)。"""
        if enumerated_count != 0:
            return
        previous = self._dependencies.job_history.find_previous_completed_crawl(
            source_id=self.source_id,
            excluding_job_id=self._context.job_id,
            max_jobs=self._settings.previous_crawl_lookup_jobs,
            retrier=self._context.retrier(LOCAL_CHECKS),
        )
        if previous is not None and previous.enumerated_count >= 1:
            self._warnings.add(
                ENUMERATED_ZERO_AFTER_NONZERO,
                previous_job_id=previous.job_id,
                previous_enumerated_count=previous.enumerated_count,
            )

    def _flush_warnings(self) -> None:
        warnings = self._warnings.to_record()
        if not warnings or warnings == self._flushed_warnings:
            return
        self._context.update({"warnings": warnings})
        self._flushed_warnings = warnings

    # --- 探索とチャンク処理 ---

    def _compatibility(self) -> Compatibility:
        return Compatibility(
            format_version=STATE_FORMAT_VERSION,
            connector_type=self._prepared.connector_type,
            connector_config_digest=self._prepared.connector_config_digest,
            force_delete=self.snapshot.force_delete,
            rewrite_mode=self.snapshot.rewrite_mode,
            max_raw_bytes=self._dependencies.documents_settings.max_raw_bytes,
        )

    def _start_new(self) -> None:
        self._run_record.start_new(
            compatibility=self._compatibility(), started_at=self.snapshot.crawl_started_at
        )
        self._exploration.open(resumed=False)
        self._exploration.prepare()

    def _start_resumed(self, resumable: ResumableRun) -> None:
        """保存した状態を引き継ぐ(crawl-state の 5.5 の R0〜R4)。"""
        # 列挙を開けない(マウント外れなど)ときに、状態を何も変えないよう、最初に行う。
        self._exploration.open(resumed=True)
        self._run_record.resume(resumable.stored, enumerated_count=resumable.enumerated_count)
        resume.return_skipped(self._context, self._store, self._run_record.ref)
        resume.resend_last_seen(
            context=self._context,
            store=self._store,
            ref=self._run_record.ref,
            report_last_seen=self._indexer.report_last_seen,
        )
        totals = self._exploration.prepare()
        self._record_inherited_counts(totals)
        # 手順の間に文書は増えないので、違えば記録が欠けた。
        if totals.enumerated != resumable.enumerated_count:
            raise _count_check_failure()

    def _record_inherited_counts(self, totals: RunTotals) -> None:
        inherited = {
            "inherited_registered_count": totals.created + totals.updated + totals.unchanged,
            "inherited_pending_document_count": totals.pending_documents,
            "inherited_pending_target_count": totals.pending_targets,
        }
        self._resume_record = {**self._resume_record, **inherited}
        self._context.update({"resume": self._resume_record})
        logger.info(
            "inherited from the interrupted crawl: registered=%d pending_documents=%d "
            "pending_targets=%d",
            *inherited.values(),
        )

    def _explore_and_process(self) -> None:
        for event in self._exploration.explore():
            match event:
                case EnumerationSkip():
                    self._record_enumeration_skip(event)
                case list():
                    self._process_chunk(event)
            self._check_source_if_due()
        # 対処を要するものほど画面で先に並ぶように、その順に足す。
        self._warn_about_enumeration_skips()
        self._warn_about_page_limit()
        self._warn_about_secret_urls()
        for chunk in self._exploration.remaining_chunks():
            self._process_chunk(chunk)
        self._check_source_after_resumed_skips()
        self._reject_forced_deletion_after_resumed_skips()

    def _check_source_if_due(self) -> None:
        """再試行の失敗が続いたら、データソースに届くことを確かめる(crawl-state の 5.6)。"""
        if self._skip_counter.is_source_check_due:
            self._exploration.ensure_source_available()
            self._skip_counter.record_source_available()

    def _check_source_after_resumed_skips(self) -> None:
        """再開したクロールでスキップがあれば、終了通知の前に、データソースに届くことを確かめる。

        起点は確定済みで調べ直さないので、サイト全体が止まっても、残りが少ないと完了してしまう
        (列挙できなかった先の文書は、除外されずに期限削除の対象になる)。
        """
        is_resumed = isinstance(self._resume_decision, ResumableRun)
        num_skips = self._tally.skipped_count + self._enumeration_skips.count
        if is_resumed and num_skips > 0:
            self._exploration.ensure_source_available()

    def _reject_forced_deletion_after_resumed_skips(self) -> None:
        """強制削除の再開で、調べられない対象が残っていれば、完了にしない(crawl-state の 5.6)。

        対象の先の未発見の文書は削除から除外できない。再試行のスキップは連続の上限に数えないので、
        大きな停止でもここに到達し、`force_delete` は Indexer の割合・件数のしきい値も通り抜ける。
        """
        is_resumed = isinstance(self._resume_decision, ResumableRun)
        if not is_resumed or not self.snapshot.force_delete:
            return
        # 打ち切りで調べ直せなかった対象も残りに数える。今回のスキップには現れない。
        num_unchecked = (
            self._enumeration_skips.count + self._exploration.summarize().pending_retry_targets
        )
        if num_unchecked > 0:
            raise CrawlFailure(
                FailureReason.ENUMERATION_FAILED,
                f"{ErrorCategory.ENUMERATION_INCOMPLETE.value}: "
                f"強制削除を指定して再開したが、調べられない対象が {num_unchecked} 件残った。"
                "取得元を確認して再開し直すか、再開せずに起動する",
            )

    def _confirm_completion(self) -> None:
        """未処理の対象・文書が残っていないことを確かめる(crawl-state の 6.1)。

        探索の終わりの条件を満たした後なので、成り立たないのは不具合だけ。実行の記録は再開できる
        まま残る。
        """
        totals = self._exploration.summarize()
        is_explored = totals.pending_targets == 0 or self._exploration.truncated_at is not None
        if not is_explored or totals.pending_documents > 0:
            raise CrawlFailure(FailureReason.INTERNAL_ERROR, INCOMPLETE_EXPLORATION_DETAIL)
        self._totals = totals

    def _record_enumeration_skip(self, skip: EnumerationSkip) -> None:
        """集計と WARN。連続が上限に達したら `CrawlFailure`(architecture 4.5・6.3)。

        取得・登録の連続スキップとは別に数える。件数は Connector が持つ(文書にならない正常な
        判定は `crawl` から見えないため)。
        """
        self._enumeration_skips.record(skip)
        with log_context(stage="enumerate"):
            logger.warning(
                "skipped an enumeration target: reason=%s consecutive=%d target=%s detail=%s",
                skip.reason.value,
                skip.consecutive_count,
                _log_text(skip.display_name),
                _log_text(skip.message),
            )
        if skip.is_retry:
            self._skip_counter.record_retry_skip()
        limit = self._settings.consecutive_skip_limit
        if skip.consecutive_count >= limit:
            self._exploration.save_before_skip_limit_failure()
            # スキップ記録を持たないので、`skip_limit_exceeded`(文書の確認へ導く)にしない。
            raise CrawlFailure(
                FailureReason.ENUMERATION_FAILED,
                f"{ErrorCategory.ENUMERATION_INCOMPLETE.value}: "
                f"列挙中のエラーが {limit} 件続いた(直近: {skip.message})",
            )

    def _process_chunk(self, chunk: list[EnumeratedDocument]) -> None:
        """`last-seen` -> 取得 -> バッチ登録の順に処理する(`last-seen` は取得より前。4.6)。

        取得と登録は交互に進め、保持する原本はバッチ 1 つ分まで。
        """
        self._indexer.report_last_seen([document.document_id for document in chunk])
        batch = BatchBuilder(
            max_documents=self._settings.batch_max_documents,
            max_raw_bytes=self._settings.batch_max_raw_bytes,
        )
        for document in chunk:
            prepared = self._fetch_stage.fetch(document)
            if prepared is None:
                self._check_source_if_due()
                continue
            pending = PendingDocument.of(document, prepared)
            if batch.would_exceed_bytes(pending):
                self._register(batch.drain())
            batch.add(pending)
            if batch.is_full:
                self._register(batch.drain())
        if len(batch) > 0:
            self._register(batch.drain())
        self._outcomes.flush()
        self._flush_registration()

    def _register(self, pending: list[PendingDocument]) -> None:
        self._registrar.register(pending)
        self._flush_registration()
        self._check_source_if_due()

    def _flush_registration(self) -> None:
        """集計をジョブ記録に反映する(バッチの応答ごと・チャンクの終わり。変わったときだけ)。"""
        registration = self.registration_record()
        if registration == self._flushed_registration:
            return
        self._context.update({"registration": registration})
        self._flushed_registration = registration

    def _select_deletable_records(
        self, record_type: DocumentRecordType, document_ids: Sequence[str]
    ) -> list[str]:
        # 再試行は、呼び出し側(記録の走査全体)が行う。
        statuses = self._store.find_document_statuses(self._run_record.ref, document_ids)
        kept_status = (
            DocumentStatus.SKIPPED
            if record_type is DocumentRecordType.SKIP
            else DocumentStatus.OVERSIZE
        )
        return [
            document_id
            for document_id in document_ids
            if statuses.get(document_id) is not kept_status
        ]

    def _read_document_ids(self, status: DocumentStatus) -> tuple[str, ...]:
        def read() -> tuple[str, ...]:
            pages = self._store.iterate_document_ids(self._run_record.ref, status)
            return tuple(document_id for page in pages for document_id in page)

        return call_store(self._context, read)


def _resume_record_of(decision: NewRun | ResumableRun, *, job_id: str) -> dict[str, Any]:
    """判定の結果。引き継いだ件数は、再開の準備の後に入れる。"""
    match decision:
        case NewRun(reason=reason):
            record = {
                "run_id": job_id,
                "mode": "new",
                "new_run_reason": None if reason is None else reason.value,
                "resumed_from_job_id": None,
                "attempt": 1,
            }
        case ResumableRun(stored=stored):
            record = {
                "run_id": stored.state.ref.run_id,
                "mode": "resumed",
                "new_run_reason": None,
                "resumed_from_job_id": stored.state.job_id,
                "attempt": stored.state.attempt + 1,
            }
    return {
        **record,
        "inherited_registered_count": None,
        "inherited_pending_document_count": None,
        "inherited_pending_target_count": None,
    }


def _log_crawl_mode(record: dict[str, Any]) -> None:
    if record["mode"] == "resumed":
        logger.info(
            "crawl mode: mode=resumed run_id=%s resumed_from=%s attempt=%d",
            loggable_id(record["run_id"]),
            loggable_id(record["resumed_from_job_id"]),
            record["attempt"],
        )
    else:
        logger.info(
            "crawl mode: mode=new run_id=%s reason=%s",
            loggable_id(record["run_id"]),
            record["new_run_reason"] or "-",
        )


def _count_check_failure() -> CrawlFailure:
    return CrawlFailure(
        FailureReason.INTERNAL_ERROR,
        COUNT_CHECK_FAILED_DETAIL,
        unresumable_reason="state_count_mismatch",
    )


def _enumeration_failure(error: ConnectorError) -> CrawlFailure:
    """列挙の失敗(`Failed`)をジョブの失敗にする。説明は分類名と、Connector の説明文。"""
    return CrawlFailure(
        FailureReason.ENUMERATION_FAILED, f"{error.category.value}: {error.message}"
    )


def _log_text(value: str) -> str:
    # Connector の整形漏れがあっても、ログの行を偽造されないように、もう一度通す。
    return format_display_text(value, max_chars=FAILURE_DETAIL_MAX_CHARS)


def _close_quietly(close: Callable[[], None], name: str) -> None:
    try:
        close()
    except Exception as error:
        # 閉じるのに失敗しても、元の結果(最終状態の記録)を妨げない。例外の種類だけを出す(R11)。
        logger.warning("failed to close %s: error=%s", name, type(error).__name__)
