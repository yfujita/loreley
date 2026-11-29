// J1 の行モデル(jobs 1.3・1.4。E 5.7 の J1 の行)。EP-09 の 1 行(`JobListItem`)を、表が描く値にする。
// 取消の出し分けは API の `cancellable`(クロールの実行待ち・実行中でリース期限内。`stalled` が読めない行は false)に従い、画面で再計算しない。
import type { JobListItem, JobStatus } from '@/admin/api'
import type { ActionSpec } from '@/admin/lib/actions'
import { rowCell, UNAVAILABLE_PATH } from '@/admin/lib/unavailable'

import { isActiveJob } from '@/admin/features/jobs/jobActions'

import { jobTypeLabel, triggerLabel } from './jobLabels'
import { jobStatusView, type JobStatusView } from './jobStatus'

export const JOB_ROW_ACTION_ID = { cancel: 'cancel' } as const

/** 一覧の取得中(前回データを表示している間)は取消を無効にする理由(E 5.6)。 */
export const CANCEL_BLOCKED_WHILE_REFRESHING =
  '最新の一覧を取得しています。取得が終わると取消できます。'

export type JobRow = {
  jobId: string
  sourceId: string
  /** 「クロール」「ソース削除」。読めない・未知の種別は null */
  typeLabel: string | null
  /** 「手動」「定期」。読めない・未知の起動は null */
  triggerLabel: string | null
  /** 起動時の指定が「あり」のもの(「あり」のときだけ小さなタグを出す。null(記録なし)は出さない) */
  forceDelete: boolean
  rewriteMode: boolean
  status: JobStatus | null
  statusView: JobStatusView
  /** リース切れかどうかを取得できなかった(`unavailable.stalled`) */
  stalledUnavailable: boolean
  queuedAt: string | null
  startedAt: string | null
  finishedAt: string | null
  actions: ActionSpec[]
  /** 操作がない行の、読み上げ用の補足文(操作がある行では使わない) */
  noActionNote: string
}

export type JobRowOptions = {
  /** 取消を無効にする理由(前回データの表示中)。有効にするなら null */
  cancelBlockedReason: string | null
}

function noActionNoteOf(item: JobListItem): string {
  if (item.status === null) return '状態を読み取れないため操作できません'
  if (item.job_type === 'source_delete' && isActiveJob(item)) {
    return 'ソース削除ジョブは取消できません'
  }
  if (item.stalled === true) return '操作はジョブ詳細にあります'
  if (item.stalled === null && item.status === 'running') {
    return 'リース切れかどうかを確認できないため、取消できません'
  }
  return '操作なし'
}

export function toJobRow(item: JobListItem, options: JobRowOptions): JobRow {
  const stalled = rowCell(item, UNAVAILABLE_PATH.jobRow.stalled, item.stalled, { expected: false })
  return {
    jobId: item.job_id,
    sourceId: item.source_id,
    typeLabel: jobTypeLabel(item.job_type),
    triggerLabel: triggerLabel(item.trigger),
    forceDelete: item.force_delete === true,
    rewriteMode: item.rewrite_mode === true,
    status: item.status,
    statusView: jobStatusView({
      status: item.status,
      stalled: item.stalled,
      failureReason: item.failure_reason,
    }),
    stalledUnavailable: stalled.kind === 'unavailable',
    queuedAt: item.queued_at,
    startedAt: item.started_at,
    finishedAt: item.finished_at,
    actions: [
      {
        id: JOB_ROW_ACTION_ID.cancel,
        label: '取消',
        visible: item.status !== null && item.cancellable,
        disabledReason: options.cancelBlockedReason,
        level: 'confirm',
      },
    ],
    noActionNote: noActionNoteOf(item),
  }
}
