// J2 の見出しの操作の出し分けの表(DS 4.13・jobs 2.3・E 6.7・F 3.9)。状態 → 操作を 1 つの関数にまとめ、画面に分岐を散らさない。
//
// 判断は API が返す導出値(`cancellable`・`rerunnable`・`rerun_blocked_reason`・`stalled`・`latest_for_source`)に従い、画面で再計算しない。
// - `status=null`・種別が読めないジョブには、操作そのものを出さない
// - `stalled`・`rerunnable`・`latest_for_source` が `null`(取得失敗)のときは、取消・再実行を出さず、理由を補足(`notes`)に出す
// - クロールの再実行は `rerun_blocked_reason` で分ける: `superseded`・`stalled` は無効+理由、`not_failed`・`not_crawl` は出さない、
//   `source_deleting`・`source_missing`(設定がない=削除済み。AAPI-P-41)は出さず補足だけ(「削除中」とは表示しない)
// - ロック解放は `stalled=true`(保存上は実行中のままリース切れ)のとき
// - ソース削除ジョブの「削除を再実行」は、失敗で、かつ現在のデータソース(EP-02)がこのジョブの削除の失敗で止まっているときだけ
//   (`DeleteRerunCheck`。削除が完了して同じ ID で再登録されたデータソースを、古いジョブから削除させない)
import type { JobDetailResponse } from '@/admin/api'
import type { ActionSpec } from '@/admin/lib/actions'
import {
  RERUN_STALLED_REASON,
  RERUN_SUPERSEDED_REASON,
  rerunBlockedText,
} from '@/admin/lib/rerunBlockedReason'

export const JOB_ACTION_ID = {
  refresh: 'refresh',
  cancel: 'cancel',
  rerun: 'rerun',
  releaseLock: 'release-lock',
  deleteRerun: 'delete-rerun',
} as const

export type JobActionId = (typeof JOB_ACTION_ID)[keyof typeof JOB_ACTION_ID]

/**
 * ソース削除ジョブ(失敗)の「削除を再実行」を出してよいかの確認結果(現在のデータソース(EP-02)から導く)。
 * - `checking`: 取得中(まだ出さない。補足も出さない)
 * - `allowed`: 削除中で、削除ジョブがこのジョブかつ失敗
 * - `not-current`: 削除中でない(再登録された・状態が読めない)、または別の削除ジョブ
 * - `source-missing`: データソースがない(404。削除済み)
 * - `unavailable`: 取得できなかった(確認できない)
 */
export type DeleteRerunCheck =
  'checking' | 'allowed' | 'not-current' | 'source-missing' | 'unavailable'

/** 操作の出し分けに使う、EP-10 の項目と、EP-02 から導いた「削除を再実行」の確認結果。 */
export type JobActionState = Pick<
  JobDetailResponse,
  | 'status'
  | 'job_type'
  | 'stalled'
  | 'cancellable'
  | 'rerunnable'
  | 'rerun_blocked_reason'
  | 'latest_for_source'
> & { deleteRerun: DeleteRerunCheck }

export type JobActionsView = {
  actions: ActionSpec[]
  /** 操作を出さない・無効にする理由など、見出しの下に出す補足 */
  notes: string[]
  /** 主操作(画面の主操作は 1 つ。なければ null) */
  primaryActionId: JobActionId | null
}

const SOURCE_DELETE_NOTE = 'ソース削除ジョブは取消できません。完了を待ってください。'

function action(
  id: JobActionId,
  label: string,
  level: ActionSpec['level'],
  options: { visible: boolean; disabledReason?: string },
): ActionSpec {
  return {
    id,
    label,
    level,
    visible: options.visible,
    disabledReason: options.disabledReason ?? null,
  }
}

type LeaseState = Pick<JobActionState, 'status' | 'stalled'>

/** 保存上の状態が実行待ち・実行中(リース切れを含む。状態が変わりうる)。 */
export function isActiveJob(state: Pick<JobActionState, 'status'>): boolean {
  return state.status === 'queued' || state.status === 'running'
}

/** リース切れ(保存上は実行中のまま、期限を過ぎてロックが残っている)。ロック解放の対象。 */
export function isLeaseExpired(state: LeaseState): boolean {
  return state.stalled === true && state.status === 'running'
}

/** 実行待ち・実行中でリース期限内(自動更新の対象。手動の「更新」を出す)。 */
export function isLiveJob(state: LeaseState): boolean {
  return isActiveJob(state) && state.stalled !== true
}

/** 取得できなかった(`null`)導出値の補足。取消・再実行を出さない理由。 */
function unavailableNotes(state: JobActionState): string[] {
  const notes: string[] = []
  if (state.stalled === null && (isActiveJob(state) || state.status === 'failed')) {
    notes.push('リース切れかどうかを確認できないため、取消・再実行を表示しません。')
  }
  if (state.status === 'failed') {
    if (state.latest_for_source === null) {
      notes.push('データソースの最新のジョブかどうかを確認できないため、再実行を表示しません。')
    } else if (state.rerunnable === null && state.stalled !== null) {
      notes.push('再実行できるかどうかを確認できないため、再実行を表示しません。')
    }
  }
  return notes
}

function rerunNote(state: JobActionState): string | null {
  switch (state.rerun_blocked_reason) {
    case 'source_deleting':
    case 'source_missing':
      return rerunBlockedText(state.rerun_blocked_reason)
    default:
      return null
  }
}

/** 「削除を再実行」を出さない理由(失敗のソース削除ジョブ)。取得中は出さない。 */
function deleteRerunNote(check: DeleteRerunCheck): string | null {
  switch (check) {
    case 'unavailable':
      return 'データソースの状態を確認できないため、削除の再実行を表示できません。'
    case 'source-missing':
      return 'データソースは既に削除されています。'
    case 'not-current':
      return '現在のデータソースの状態では再実行できません。データソースの詳細で確認してください。'
    case 'checking':
    case 'allowed':
      return null
  }
}

function crawlActions(state: JobActionState): JobActionsView {
  // 取得できなかった導出値(`null`)があるときは、取消・再実行を出さない(補足に理由を出す)。
  const flagsKnown = state.stalled !== null && state.latest_for_source !== null
  const canCancel = state.stalled !== null && state.cancellable
  const rerunnable = flagsKnown && state.rerunnable === true
  const canReleaseLock = isLeaseExpired(state)

  // 無効にして理由を出すのは、状況が変われば実行できる場合だけ(新しいジョブがある・ロックが残っている)。
  let rerunDisabledReason: string | undefined
  if (!rerunnable && flagsKnown && state.rerun_blocked_reason === 'superseded') {
    rerunDisabledReason = RERUN_SUPERSEDED_REASON
  } else if (!rerunnable && flagsKnown && state.rerun_blocked_reason === 'stalled') {
    rerunDisabledReason = RERUN_STALLED_REASON
  }

  const notes = unavailableNotes(state)
  const note = state.status === 'failed' ? rerunNote(state) : null
  if (note !== null) notes.push(note)

  return {
    actions: [
      action(JOB_ACTION_ID.refresh, '更新', 'normal', { visible: isLiveJob(state) }),
      action(JOB_ACTION_ID.cancel, '取消', 'confirm', { visible: canCancel }),
      action(JOB_ACTION_ID.rerun, '再実行', 'confirm', {
        visible: rerunnable || rerunDisabledReason !== undefined,
        ...(rerunDisabledReason !== undefined && { disabledReason: rerunDisabledReason }),
      }),
      action(JOB_ACTION_ID.releaseLock, 'ロックを解放…', 'confirm-warning', {
        visible: canReleaseLock,
      }),
    ],
    notes,
    primaryActionId: canReleaseLock
      ? JOB_ACTION_ID.releaseLock
      : rerunnable
        ? JOB_ACTION_ID.rerun
        : null,
  }
}

function sourceDeleteActions(state: JobActionState): JobActionsView {
  const failed = state.status === 'failed'
  const canDeleteRerun = failed && state.deleteRerun === 'allowed'
  const canReleaseLock = isLeaseExpired(state)
  const deleteRerunReason = failed ? deleteRerunNote(state.deleteRerun) : null
  const notes = [
    ...(isActiveJob(state) && !canReleaseLock ? [SOURCE_DELETE_NOTE] : []),
    ...(deleteRerunReason === null ? [] : [deleteRerunReason]),
  ]
  return {
    actions: [
      action(JOB_ACTION_ID.refresh, '更新', 'normal', { visible: isLiveJob(state) }),
      action(JOB_ACTION_ID.releaseLock, 'ロックを解放…', 'confirm-warning', {
        visible: canReleaseLock,
      }),
      action(JOB_ACTION_ID.deleteRerun, '削除を再実行', 'confirm', { visible: canDeleteRerun }),
    ],
    notes,
    primaryActionId: canReleaseLock
      ? JOB_ACTION_ID.releaseLock
      : canDeleteRerun
        ? JOB_ACTION_ID.deleteRerun
        : null,
  }
}

/**
 * 「再実行」(クロール)・「削除を再実行」(ソース削除)が、実際に押せる形で出ているか。
 * 失敗アラートの次の行動(再実行の案内)を、画面に出ている操作と食い違わせないために使う。
 */
export function isRerunOffered(view: JobActionsView): boolean {
  return view.actions.some(
    (a) =>
      (a.id === JOB_ACTION_ID.rerun || a.id === JOB_ACTION_ID.deleteRerun) &&
      a.visible &&
      a.disabledReason === null,
  )
}

export function jobActions(state: JobActionState): JobActionsView {
  // 状態・種別が読めないジョブには、操作そのものを出さない(出し分けの根拠がない。E 5.9)。
  if (state.status === null || state.job_type === null) {
    return {
      actions: [],
      notes: ['ジョブの状態または種別を読み取れないため、操作を表示しません。'],
      primaryActionId: null,
    }
  }
  return state.job_type === 'crawl' ? crawlActions(state) : sourceDeleteActions(state)
}
