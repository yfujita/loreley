// J2 の概要の「再開」の行の表示モデル(jobs 2.4・E 5.7)。入力はジョブ詳細だけ。
import type { JobDetailResponse } from '@/admin/api'
import { formatCount } from '@/shared/lib/number'

export type ResumeView = {
  headline: string
  /** 再開元のジョブ(J2 へのリンク)。なければ null */
  resumedFromJobId: string | null
  /** 最初から開始した理由、または引き継いだ件数。なければ null */
  detail: string | null
}

export type ResumeInput = Pick<
  JobDetailResponse,
  'job_type' | 'status' | 'resume_if_available' | 'resume'
>

type ResumeResult = NonNullable<JobDetailResponse['resume']>

const NEW_RUN_REASON_LABELS: Readonly<Record<string, string>> = {
  no_saved_state: '中断したクロールがありません',
  crawler_changed: 'Crawler の版または設定が変わりました',
  source_config_changed: 'データソースの設定が変わりました',
  options_changed: '強制削除・再書き込みの指定が前回と違います',
  expired: '中断から時間がたち、再開できる期間を過ぎました',
  previous_run_not_resumable: '前回のクロールの状態は、再開に使えません',
}

/** 行を出さないとき(クロール以外、項目のない古いジョブ)は null。 */
export function resumeView(job: ResumeInput): ResumeView | null {
  if (job.job_type !== 'crawl' || job.resume_if_available === null) return null
  if (!job.resume_if_available) return headlineOnly('指定なし(最初から開始)')

  const resume = job.resume
  if (resume === null) {
    const isUnfinished = job.status === 'queued' || job.status === 'running'
    return headlineOnly(
      isUnfinished
        ? '指定あり(再開できるかは、実行の開始時に決まります)'
        : '指定あり(判定の前に終了しました)',
    )
  }
  switch (resume.mode) {
    case 'resumed':
      return {
        headline: `途中から再開(${formatCount(resume.attempt)} 回目の実行)`,
        resumedFromJobId: resume.resumed_from_job_id,
        detail: inheritedSummary(resume),
      }
    case 'new':
      return {
        headline: '指定あり(最初から開始)',
        resumedFromJobId: null,
        detail: newRunReasonText(resume.new_run_reason),
      }
    default:
      // 知らない値は、コードのまま示す。
      return headlineOnly(resume.mode)
  }
}

function headlineOnly(headline: string): ResumeView {
  return { headline, resumedFromJobId: null, detail: null }
}

function newRunReasonText(reason: string | null): string | null {
  if (reason === null) return null
  const label = Object.hasOwn(NEW_RUN_REASON_LABELS, reason)
    ? NEW_RUN_REASON_LABELS[reason]
    : reason
  return `理由: ${label}`
}

/** 読めない(または準備が終わる前の)件数は省く。 */
function inheritedSummary(resume: ResumeResult): string | null {
  const counts = [
    ['登録済み', resume.inherited_registered_count],
    ['未処理の文書', resume.inherited_pending_document_count],
    ['未探索の対象', resume.inherited_pending_target_count],
  ] as const
  const parts = counts.flatMap(([label, count]) =>
    count === null ? [] : [`${label} ${formatCount(count)} 件`],
  )
  return parts.length === 0 ? null : `引き継ぎ: ${parts.join(' / ')}`
}
