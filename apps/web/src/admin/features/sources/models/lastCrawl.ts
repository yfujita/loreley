// 「最終クロール」の表示モデル(S1 の列・S2 の見出しと「直近のジョブ」。admin-view 7.3・sources 1.2・1.6)。
// 入力は、行(`rowCell`)または詳細(`topCell`)で引いた `last_crawl` のセル。
import type { JobBrief } from '@/admin/api'
import type { CellState } from '@/admin/lib/unavailable'

/** `StatusTag kind="job"` の値。リース切れ・ロック解放済みは、保存上の状態ではなく画面が導く表示用の値。 */
export type JobTagValue = string

export type LastCrawlTime = {
  /** 日時の前に添える語(実行中は「開始」)。終了済みは付けない */
  prefix: string | null
  iso: string
}

export type LastCrawlView =
  // 直近のジョブがない(未実行)
  | { kind: 'never' }
  // 取得できなかった(`unavailable` にキーがある)
  | { kind: 'unavailable' }
  // ジョブ記録の `status` が読めない(「—」+読み取れません。タグ・操作を出さない。FARC-P-36)
  | { kind: 'unreadable' }
  | {
      kind: 'job'
      job: JobBrief
      tag: JobTagValue
      time: LastCrawlTime | null
      note: string | null
    }

const LOCK_NOT_RELEASED_NOTE = 'ロック未解放'

export function lastCrawlView(cell: CellState<JobBrief>): LastCrawlView {
  switch (cell.kind) {
    case 'unavailable':
      return { kind: 'unavailable' }
    case 'unreadable':
      return { kind: 'unreadable' }
    case 'none':
      return { kind: 'never' }
    case 'value':
      return jobView(cell.value)
  }
}

function jobView(job: JobBrief): LastCrawlView {
  if (job.status === null) return { kind: 'unreadable' }

  // リース切れの判定は API の `stalled` に従い、画面で再計算しない。
  if (job.status === 'running' && job.stalled === true) {
    const iso = job.started_at ?? job.queued_at
    return {
      kind: 'job',
      job,
      tag: 'failed_lease_expired',
      time: iso === null ? null : { prefix: null, iso },
      note: LOCK_NOT_RELEASED_NOTE,
    }
  }
  if (job.status === 'failed' && job.failure_reason === 'lock_released') {
    return { kind: 'job', job, tag: 'failed_lock_released', time: finishedTime(job), note: null }
  }
  if (job.status === 'running') {
    const time = job.started_at === null ? null : { prefix: '開始', iso: job.started_at }
    return { kind: 'job', job, tag: job.status, time, note: null }
  }
  // 実行待ちは日時の定義がない(開始も終了もまだ)。終了済みは終了日時。
  const time = job.status === 'queued' ? null : finishedTime(job)
  return { kind: 'job', job, tag: job.status, time, note: null }
}

function finishedTime(job: JobBrief): LastCrawlTime | null {
  return job.finished_at === null ? null : { prefix: null, iso: job.finished_at }
}
