// 操作ダイアログの失敗・拒否の表示モデルと、ダイアログどうしで共通の組み立て(admin-view 7.7・sources 1.5・E 6.3・6.5)。
// `describeError` の結果(`ErrorDescription`)を、ダイアログ内アラートに出す文面・既存ジョブ・次の行動にする純関数。
// ダイアログごとの違い(動詞・指定の扱い)は、各ダイアログの `refusal.ts` が引数で渡す。
import type { ErrorDescription, ExistingJobDetail } from '@/admin/api'
import { canLinkToJob } from '@/admin/lib/existingJob'
import { formatLeaseExpiry } from '@/admin/lib/leaseExpiry'
import { findStatusEntry } from '@/shared/ui/statusMaps'

export type FailureAction =
  // 「ジョブを表示」など(J2)
  | { kind: 'job'; jobId: string; label: string }
  // 「ロック状態を確認」など(S2 のロック状態カード)
  | { kind: 'source'; sourceId: string; label: string }
  // 「ジョブ一覧で確認」(J1 をデータソースで絞り込んだ URL)
  | { kind: 'jobs-of-source'; sourceId: string; label: string }
  // 「一覧を更新」(呼び出し元の画面が再取得する)
  | { kind: 'reload'; label: string }
  // 「ユーザー一覧で確認」(U1)
  | { kind: 'users'; label: string }

export type ExistingJobSummary = {
  jobId: string
  /** 「クロール・実行中」 */
  label: string
  /** `formatLeaseExpiry` を通した文言(番兵・null も整形済み) */
  leaseExpiry: string
  /** 「ジョブを表示」(J2)へ導けるか。`status`・`job_type` が null・未知の値なら導かない(FARC-P-35) */
  linkable: boolean
}

export type FailureParagraph = {
  /** 太字の前置き(「指定した強制削除モードは反映されていません。」) */
  strong: string | null
  text: string
}

export type OperationFailure = {
  variant: 'error' | 'warning' | 'info'
  title: string
  paragraphs: readonly FailureParagraph[]
  existingJob: ExistingJobSummary | null
  actions: readonly FailureAction[]
  /** 想定外のとき、`code: … / HTTP …`(`message`・入力値・パスは出さない。E 6.1) */
  diagnostic: string | null
  /** 実行ボタンを「再試行」として残すか。false なら実行ボタンを外し「閉じる」だけにする(状況が変わってから開き直す) */
  canRetry: boolean
}

/** Crawler を呼ぶ操作(EP-05〜08)すべてに共通の、文面の差。 */
export type CallFailureContext = {
  sourceId: string
  /** 失敗の見出しの前半(「起動できませんでした」「削除を受け付けられませんでした」「解放できませんでした」) */
  headline: string
  /** 結果不明の説明の対象(「クロールの起動」「データソースの削除」「ロックの解放」) */
  noun: string
}

/** ダイアログごとの文面の差(EP-05・06 の拒否まで含む)。 */
export type FailureContext = CallFailureContext & {
  /** 「…してから、もう一度{再実行}してください」の動詞 */
  retryVerb: string
  /** メンテナンス中の説明 */
  maintenanceText: string
  /** 指定が反映されなかったことの注記(クロール起動で指定したとき) */
  ignoredOptions?: readonly string[]
}

const JOB_TYPE_LABELS: Readonly<Record<string, string>> = {
  crawl: 'クロール',
  source_delete: 'ソース削除',
}

function existingJobSummary(
  job: ExistingJobDetail,
  options: { expired: boolean },
): ExistingJobSummary {
  // 未知の値(Crawler の文字列をそのまま通すため、ありうる)は、生の文字列を出さず中立の表示にする。
  const typeLabel =
    job.jobType !== null && Object.hasOwn(JOB_TYPE_LABELS, job.jobType)
      ? (JOB_TYPE_LABELS[job.jobType] ?? '種別を確認できません')
      : '種別を確認できません'
  const statusLabel =
    (job.status === null ? undefined : findStatusEntry('job', job.status)?.label) ??
    '状態を確認できません'
  return {
    jobId: job.jobId,
    label: `${typeLabel}・${statusLabel}`,
    // 実行待ち以外のジョブで期限が読めないときは「期限なし(実行待ち)」にしない。
    leaseExpiry: formatLeaseExpiry(job.leaseExpiresAt, {
      expired: options.expired,
      queued: job.status === 'queued',
    }).text,
    linkable: canLinkToJob({ job_id: job.jobId, status: job.status, job_type: job.jobType }),
  }
}

function failure(
  partial: Pick<OperationFailure, 'variant' | 'title'> & Partial<OperationFailure>,
): OperationFailure {
  return {
    paragraphs: [],
    existingJob: null,
    actions: [],
    diagnostic: null,
    canRetry: false,
    ...partial,
  }
}

/** 実行ボタンの文言。再試行できる失敗(`canRetry`)のあとは「再試行」にする(E 6.1・6.3)。初回・拒否では通常の文言。 */
export function executeLabelFor(failure: OperationFailure | null, defaultLabel: string): string {
  return failure?.canRetry === true ? '再試行' : defaultLabel
}

/**
 * 拒否(再試行できない失敗)か。拒否の後は、実行ボタンを「閉じる」に置き換え、入力を変えられないようにする(再試行は開き直してから)。
 * 結果不明・拒否・解放するものがなかった(info)が該当し、一時的な障害(`canRetry`)は該当しない。
 */
export function isRefusedFailure(failure: OperationFailure | null): boolean {
  return failure !== null && !failure.canRetry
}

const plain = (text: string): FailureParagraph => ({ strong: null, text })

/** サーバーが拒否した(再試行しても変わらない)ときの、文面と次の行動だけを決める表示。実行ボタンを外して「閉じる」だけにする。 */
export function refusalFailure(content: {
  title: string
  paragraphs: readonly string[]
  actions?: readonly FailureAction[]
}): OperationFailure {
  return failure({
    variant: 'error',
    title: content.title,
    paragraphs: content.paragraphs.map(plain),
    actions: content.actions ?? [],
    canRetry: false,
  })
}

/**
 * 実行直前の再確認(最新の状態の取得)で、状態が画面と変わっていて**送らなかった**ときの表示。
 * 開き直す前の状態では実行できないので、実行ボタンを外して「閉じる」だけにする(画面は最新の状態に追従済み)。
 */
export function stateChangedFailure(
  context: { headline: string; reason: string },
  actions: readonly FailureAction[] = [],
): OperationFailure {
  return failure({
    variant: 'error',
    title: `${context.headline}: 状態が変わっています`,
    paragraphs: [
      plain(context.reason),
      plain('実行前に最新の状態を確認したため、何も送っていません。'),
    ],
    actions,
    canRetry: false,
  })
}

/** 実行直前の再確認(最新の状態の取得)に失敗したときの表示。**送っていない**ので、もう一度試せる。 */
export function stateUnverifiedFailure(context: { headline: string }): OperationFailure {
  return failure({
    variant: 'error',
    title: `${context.headline}: 最新の状態を確認できません`,
    paragraphs: [
      plain('実行前の状態の確認に失敗したため、何も送っていません。'),
      plain('しばらくしてから、もう一度お試しください。'),
    ],
    canRetry: true,
  })
}

function diagnosticText(description: ErrorDescription): string {
  const { code, status } = description.diagnostic
  return `code: ${code ?? '—'} / HTTP ${status ?? '—'}`
}

/** 結果不明(E 6.5): 実行されたか分からない。再試行を出さず、状態を確認する導線を出す。 */
function outcomeUnknownFailure(context: CallFailureContext): OperationFailure {
  return failure({
    variant: 'warning',
    title: '操作が実行されたか確認できません',
    paragraphs: [
      plain(`通信が途中で切れたため、${context.noun}が受け付けられたかどうか分かりません。`),
      plain('同じ操作をやり直す前に、次の画面で状態を確認してください。'),
    ],
    actions: [
      { kind: 'jobs-of-source', sourceId: context.sourceId, label: 'ジョブ一覧で確認' },
      { kind: 'source', sourceId: context.sourceId, label: 'データソースの詳細で確認' },
    ],
    canRetry: false,
  })
}

function unexpectedFailure(
  description: ErrorDescription,
  context: Pick<CallFailureContext, 'headline'>,
): OperationFailure {
  return failure({
    variant: 'error',
    title: context.headline,
    paragraphs: [
      plain('想定外のエラーが発生しました。しばらくしてから、もう一度お試しください。'),
      plain('解消しない場合は、管理者に連絡してください。'),
    ],
    diagnostic: diagnosticText(description),
    // 再送できるのは、API が一時的な障害(`retryable`)と示したときだけ。
    canRetry: description.retryable,
  })
}

/** 409 `lock_held`(EP-05・06)。`lock_state` ごとの variant と次の行動(FARC-P-35)。 */
function lockHeldFailure(description: ErrorDescription, context: FailureContext): OperationFailure {
  const { sourceId, headline } = context
  const lockState = description.lockState
  const job =
    description.existingJob === null
      ? null
      : existingJobSummary(description.existingJob, { expired: lockState === 'lease_expired' })
  const ignored = context.ignoredOptions ?? []
  const isHeld = lockState === 'held_crawl' || lockState === 'held_delete'
  // 拒否されたので、指定はどのジョブにも反映されていない(admin-view 7.7・AF-6)。
  const ignoredNotice: FailureParagraph[] =
    ignored.length === 0
      ? []
      : [
          {
            strong: `指定した${ignored.join('・')}は反映されていません。`,
            text: isHeld
              ? '起動していないため、実行中のジョブにも反映されません。'
              : '起動していないため、もう一度起動するときに指定し直してください。',
          },
        ]
  const showJob: FailureAction[] =
    job?.linkable === true ? [{ kind: 'job', jobId: job.jobId, label: 'ジョブを表示' }] : []
  const checkLock: FailureAction = { kind: 'source', sourceId, label: 'ロック状態を確認' }

  switch (lockState) {
    case 'held_crawl':
    case 'held_delete':
      return failure({
        variant: description.variant,
        title: `${headline}: 別のジョブが実行中です`,
        paragraphs: [
          plain('データソースのジョブは同時に 1 つだけ実行できます。'),
          ...ignoredNotice,
        ],
        existingJob: job,
        actions: showJob.length > 0 ? showJob : [checkLock],
      })
    case 'lease_expired':
      return failure({
        variant: description.variant,
        title: `${headline}: 止まったジョブのロックが残っています`,
        paragraphs: [
          plain(
            `リース期限を過ぎて止まっているジョブがあります。成功扱いにはなっていません。ロックを解放してから、もう一度${context.retryVerb}してください。`,
          ),
          ...ignoredNotice,
        ],
        existingJob: job,
        // 解放の入口は J2 と S2。ジョブ詳細へ導けないときは S2 のロック状態カードへ導く。
        actions:
          job?.linkable === true
            ? [{ kind: 'job', jobId: job.jobId, label: 'ジョブ詳細でロックを解放' }]
            : [checkLock],
      })
    case 'orphan':
      return failure({
        variant: description.variant,
        title: `${headline}: 動いているジョブのないロックが残っています`,
        paragraphs: [
          plain(
            '対応するジョブ記録がない、またはジョブが終了済みです。ロック状態を確認して、解放してください。',
          ),
          ...ignoredNotice,
        ],
        actions: [checkLock],
      })
    case 'just_acquired':
      return failure({
        variant: description.variant,
        title: `${headline}: ロックを取得した直後です`,
        paragraphs: [
          plain('受付の途中の可能性があります。しばらくしてから、状態を確認してください。'),
          ...ignoredNotice,
        ],
        actions: [{ kind: 'source', sourceId, label: 'データソースの詳細を確認' }],
      })
    default:
      // `unknown`・値がない・未知の値。理由を断定しない。
      return failure({
        variant: description.variant,
        title: `${headline}: ロックの状態を確認できません`,
        paragraphs: [
          plain('ロックを保持しているジョブを特定できませんでした。ロック状態を確認してください。'),
          ...ignoredNotice,
        ],
        existingJob: job,
        actions: [checkLock],
      })
  }
}

/** 入口の検査の拒否(権限がない・URL が違う・初期設定が未完了)。何も実行されていない。 */
function rejectedAtEntranceFailure(
  { title, message }: NonNullable<ErrorDescription['entranceFailure']>,
  { variant, retryable }: ErrorDescription,
): OperationFailure {
  return failure({ variant, title, paragraphs: [plain(message)], canRetry: retryable })
}

/** Crawler を呼ばない操作のどれにも起きうる失敗(入口の拒否・想定外)。 */
export function apiCallFailure(description: ErrorDescription, headline: string): OperationFailure {
  return description.entranceFailure === undefined
    ? unexpectedFailure(description, { headline })
    : rejectedAtEntranceFailure(description.entranceFailure, description)
}

/**
 * Crawler を呼ぶ操作(EP-05〜08)のどれにも起きうる失敗: 結果不明・Crawler への接続・保存先の障害・想定外。
 * 操作ごとの拒否(409 など)は各ダイアログの `refusal.ts` が先に分け、残りをここに渡す。
 */
export function crawlerCallFailure(
  description: ErrorDescription,
  context: CallFailureContext,
): OperationFailure {
  if (description.outcomeUnknown) return outcomeUnknownFailure(context)
  if (description.entranceFailure !== undefined) {
    return rejectedAtEntranceFailure(description.entranceFailure, description)
  }

  switch (description.diagnostic.code) {
    case 'crawler_unreachable':
      return failure({
        variant: description.variant,
        title: `${context.headline}: Crawler に接続できません`,
        paragraphs: [
          plain(
            'Crawler の起動中や再起動中の可能性があります。しばらくしてから再試行してください。',
          ),
        ],
        canRetry: description.retryable,
      })
    case 'crawler_unavailable':
      return failure({
        variant: description.variant,
        title: `${context.headline}: Crawler の保存先で一時的な障害が起きています`,
        paragraphs: [plain('しばらくしてから再試行してください。')],
        canRetry: description.retryable,
      })
    default:
      return unexpectedFailure(description, context)
  }
}

/** EP-05・06(DLG-1・DLG-2・削除の再実行)に共通の拒否・失敗(admin-view 7.7)。 */
export function commonFailure(
  description: ErrorDescription,
  context: FailureContext,
): OperationFailure {
  if (description.outcomeUnknown) return outcomeUnknownFailure(context)

  switch (description.diagnostic.code) {
    case 'lock_held':
      return lockHeldFailure(description, context)
    case 'maintenance_enabled':
      return failure({
        variant: 'error',
        title: `${context.headline}: メンテナンス中です`,
        paragraphs: [plain(context.maintenanceText)],
      })
    case 'source_deleting':
      return failure({
        variant: 'error',
        title: `${context.headline}: このデータソースは削除中です`,
        paragraphs: [
          plain('削除が終わるまで、クロールの起動と設定の更新はできません。'),
          plain('削除が失敗した場合は、一覧の「削除を再実行」で再開してください。'),
        ],
      })
    case 'source_config_not_found':
      return failure({
        variant: 'error',
        title: `${context.headline}: データソースが見つかりません`,
        paragraphs: [
          plain('削除されたか、登録されていない可能性があります。一覧を更新して確認してください。'),
        ],
        actions: [{ kind: 'reload', label: '一覧を更新' }],
      })
    default:
      return crawlerCallFailure(description, context)
  }
}

/** 409 `lock_in_use`(EP-08)。解放できない理由と次の行動(sources 1.5)。 */
export function releaseInUseFailure(
  description: ErrorDescription,
  context: FailureContext,
): OperationFailure {
  const job =
    description.existingJob === null
      ? null
      : existingJobSummary(description.existingJob, { expired: false })
  const showJob: FailureAction[] =
    job?.linkable === true ? [{ kind: 'job', jobId: job.jobId, label: 'ジョブを表示' }] : []

  switch (description.lockState) {
    case 'held_crawl':
      return failure({
        variant: description.variant,
        title: `${context.headline}: ジョブが実行中です`,
        paragraphs: [
          plain('実行中のジョブのロックは解放できません。ジョブ詳細で取消を使ってください。'),
        ],
        existingJob: job,
        actions: showJob,
      })
    case 'held_delete':
      return failure({
        variant: description.variant,
        title: `${context.headline}: 削除ジョブが実行中です`,
        paragraphs: [
          plain('リース期限内の削除ジョブのロックは解放できません。完了を待ってください。'),
        ],
        existingJob: job,
        actions: showJob,
      })
    case 'just_acquired':
      return failure({
        variant: description.variant,
        title: `${context.headline}: ロックを取得した直後です`,
        paragraphs: [plain('受付の途中の可能性があります。しばらくしてからやり直してください。')],
      })
    default:
      return failure({
        variant: description.variant,
        title: `${context.headline}: ロックの状態を確認できません`,
        paragraphs: [
          plain('状態を確認できないため解放しませんでした。しばらくしてからやり直してください。'),
        ],
        existingJob: job,
        actions: showJob,
      })
  }
}
