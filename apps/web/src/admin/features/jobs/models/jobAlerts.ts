// J2 の見出しの下のアラート(jobs 2.3・2.5・2.6・2.9)。ジョブの状態から、1 つだけ(または 0 個)を決める純関数。
// - リース切れ(`stalled=true`): warning「このジョブは止まっています(リース切れ)」。種別(クロール・ソース削除)で結果の文が違う
// - ロック解放済み(失敗の理由が `lock_released`): info「ロックを解放しました」。失敗の error アラートは出さない
// - 失敗(クロール): error。理由の見出し・詳細(`failure_detail`)・次の行動(`catalogs/failureReasons`)
// - 失敗(ソース削除): error「削除を完了できませんでした」
// 次の行動の文(「再実行」「削除を再実行」の案内)は、画面に出ている操作と食い違わせない。種別が読めないジョブ(`job_type=null`)や、
// 新しいジョブがある・ロックが残っている・データソースがない・状態を確認できない、などで操作が出ないときは、再実行を案内しない
// (`rerunOffered`。`jobActions` の結果から導く)。失敗の理由の見出し・詳細・設定へのリンクは、操作の有無によらず出す。
// 途中から再開できる失敗(クロール)で再実行できるときは、再開の方法も案内し、ほかに導線がなければデータソースの詳細(S2)へ導く。
// 終了通知の後の取消(`cancel_after_finish_notice`)は別のアラート(`cancelAfterFinishNoticeAlert`)。
import type { JobDetailResponse } from '@/admin/api'
import { formatLeaseExpiry } from '@/admin/lib/leaseExpiry'
import { formatDateTime } from '@/shared/lib/datetime'

import {
  describeFailure,
  RESUME_ADVICE,
  type FailureAdvice,
} from '@/admin/features/jobs/catalogs/failureReasons'
import { isLeaseExpired } from '@/admin/features/jobs/jobActions'

export type JobAlertView = {
  type: 'error' | 'warning' | 'info'
  title: string
  paragraphs: string[]
  /** 次の行動の導線(設定の確認=S4、文書の確認=X1、再開の指定=S2) */
  link: { kind: 'source-edit' | 'documents' | 'source-detail'; label: string } | null
  /** `data-testid` の末尾 */
  testid: string
}

type AlertInput = Pick<
  JobDetailResponse,
  | 'status'
  | 'job_type'
  | 'stalled'
  | 'failure_reason'
  | 'failure_detail'
  | 'lease_expires_at'
  | 'finished_at'
>

/** アラートの次の行動を、画面の操作に合わせるための入力。 */
export type AlertOptions = {
  /** 「再実行」(クロール)・「削除を再実行」(ソース削除)が押せる形で出ているか(`isRerunOffered`) */
  rerunOffered: boolean
}

const SOURCE_DETAIL_LINK = { kind: 'source-detail', label: 'データソースの詳細を確認' } as const

/**
 * リース切れで、期限を過ぎても終了していないことの後に続く文(ロックが何を止めていて、解放すると何が起きるか)。
 * 解放した後に再実行できるかは、解放後の状態で決まる(ここでは約束しない。解放後の案内はロック解放済みのアラートが出す)。
 */
function staleConsequence(jobType: AlertInput['job_type']): string {
  switch (jobType) {
    case 'crawl':
      return 'ロックが残っているため、このデータソースのクロールを起動できません。ロックを解放すると、ジョブは「失敗(ロック解放済み)」になります。'
    case 'source_delete':
      return 'ロックが残っているため、このデータソースの削除は進みません。ロックを解放すると、ジョブは「失敗(ロック解放済み)」になります。'
    default:
      return 'ジョブの種別を読み取れないため、操作を表示していません。'
  }
}

function staleAlert(job: AlertInput): JobAlertView {
  const expiry = formatLeaseExpiry(job.lease_expires_at, { expired: true, queued: false })
  const deadline = expiry.kind === 'datetime' ? `リース期限(${expiry.text})を` : 'リース期限を'
  return {
    type: 'warning',
    title: 'このジョブは止まっています(リース切れ)',
    paragraphs: [`${deadline}過ぎても終了していません。${staleConsequence(job.job_type)}`],
    link: null,
    testid: 'j2-alert-stalled',
  }
}

function lockReleasedRetry(jobType: AlertInput['job_type'], options: AlertOptions): string {
  if (!options.rerunOffered) return ''
  switch (jobType) {
    case 'crawl':
      return '「再実行」でクロールを起動し直してください。'
    case 'source_delete':
      return '「削除を再実行」で削除をやり直してください。'
    default:
      return ''
  }
}

function lockReleasedAlert(job: AlertInput, options: AlertOptions): JobAlertView {
  const at = job.finished_at === null ? null : formatDateTime(job.finished_at)
  const when = at === null ? '' : `(${at})`
  const retry = lockReleasedRetry(job.job_type, options)
  const offersResume = job.job_type === 'crawl' && options.rerunOffered
  return {
    type: 'info',
    title: `ロックを解放しました${when}`,
    paragraphs: [`ジョブは再起動されません。${retry}`, ...(offersResume ? [RESUME_ADVICE] : [])],
    link: offersResume ? SOURCE_DETAIL_LINK : null,
    testid: 'j2-alert-lock-released',
  }
}

function detailParagraph(detail: string | null): string[] {
  return detail === null || detail === '' ? [] : [`詳細: ${detail}`]
}

function sourceDeleteFailedAlert(job: AlertInput, options: AlertOptions): JobAlertView {
  const cancelNote = 'ソース削除ジョブは取消できません。'
  return {
    type: 'error',
    title: '削除を完了できませんでした',
    paragraphs: [
      ...detailParagraph(job.failure_detail),
      options.rerunOffered ? `「削除を再実行」で再開してください。${cancelNote}` : cancelNote,
    ],
    link: null,
    testid: 'j2-alert-failed',
  }
}

function crawlFailedAlert(job: AlertInput, options: AlertOptions): JobAlertView {
  const failure = describeFailure(job.failure_reason, job.failure_detail, options)
  // 種別が読めないジョブは操作を出さないので、次の行動(「再実行」など)は案内しない。
  const advice = job.job_type === null ? null : failure.advice
  const resumeAdvice = job.job_type === null ? null : failure.resumeAdvice
  return {
    type: 'error',
    title: failure.title,
    paragraphs: [
      ...detailParagraph(failure.detail),
      ...(advice === null ? [] : [advice.text]),
      ...(resumeAdvice === null ? [] : [resumeAdvice]),
    ],
    link: crawlFailedLink(advice, resumeAdvice),
    testid: 'j2-alert-failed',
  }
}

/** アラートの導線は 1 つ。原因を直す画面があればそれを優先する(データソースの詳細へは、見出しの下のリンクからも行ける)。 */
function crawlFailedLink(
  advice: FailureAdvice | null,
  resumeAdvice: string | null,
): JobAlertView['link'] {
  switch (advice?.link) {
    case 'source-edit':
      return { kind: 'source-edit', label: '設定を確認' }
    case 'documents':
      return { kind: 'documents', label: '文書の確認' }
    default:
      return resumeAdvice === null ? null : SOURCE_DETAIL_LINK
  }
}

export function jobAlertView(job: AlertInput, options: AlertOptions): JobAlertView | null {
  if (isLeaseExpired(job)) return staleAlert(job)
  if (job.status !== 'failed') return null
  if (job.failure_reason === 'lock_released') return lockReleasedAlert(job, options)
  return job.job_type === 'source_delete'
    ? sourceDeleteFailedAlert(job, options)
    : crawlFailedAlert(job, options)
}

/** 終了通知の後に取消が受け付けられたジョブ。取消は Indexer の削除を止めない(`CAPI-U-6`。承認済み(ゲート C。#9))。 */
export function cancelAfterFinishNoticeAlert(): JobAlertView {
  return {
    type: 'info',
    title: '取消は、削除を止めていません',
    paragraphs: [
      '取消は、列挙の完了を Indexer に通知した後に受け付けられました。Indexer の削除は止まらず、続いている可能性があります。結果は下の「削除結果」で確認してください。',
    ],
    link: null,
    testid: 'j2-alert-cancel-after-finish-notice',
  }
}
