// データソースの状態 → 操作の表(DS 4.13・sources 1.8・admin-view 7.3・7.4。F 3.9)。S1 の行と S2 の見出しが共有する。
//
// - 削除中(`status=deleting`)は、起動・編集・削除を出さない(拒否されるため)。削除ジョブが失敗しているときだけ「削除を再実行」
// - **`status=null`(保存値が読めない)の行は、「削除中」の判定も操作も出さない**(状態が読めないため。詳細への遷移は操作ではないので残る)
// - 「ロックを解放…」の入口はロック状態カード(`lockStateView`)で、ここには置かない。可否はロック状態だけで決まり、`status` に依存しない(`canReleaseLock`)
import type { ActionSpec } from '@/admin/lib/actions'
import type { LockStateView } from '@/admin/lib/lockStateView'

export const SOURCE_ACTION_ID = {
  crawlStart: 'crawl-start',
  edit: 'edit',
  delete: 'delete',
  deleteRerun: 'delete-rerun',
} as const

export type SourceActionId = (typeof SOURCE_ACTION_ID)[keyof typeof SOURCE_ACTION_ID]

export type SourceActionState = {
  /** `active`・`deleting`。それ以外(null・未知の値)は読めない状態として、操作を出さない */
  status: string | null
  /** 削除ジョブが失敗しているか(`delete_job.status=failed`) */
  deleteJobFailed: boolean
}

/** 並びは S2 の見出し(編集 → クロール起動)に合わせる。行(`RowActions`)は主操作を別に取り出し、残りを `⋮` のメニューにする。 */
export function sourceActions(state: SourceActionState): ActionSpec[] {
  const active = state.status === 'active'
  const deleting = state.status === 'deleting'
  return [
    {
      id: SOURCE_ACTION_ID.edit,
      label: '編集',
      visible: active,
      disabledReason: null,
      level: 'normal',
    },
    {
      id: SOURCE_ACTION_ID.crawlStart,
      label: 'クロール起動',
      visible: active,
      disabledReason: null,
      level: 'confirm',
    },
    {
      id: SOURCE_ACTION_ID.delete,
      label: '削除…',
      visible: active,
      disabledReason: null,
      level: 'confirm-typed',
    },
    {
      id: SOURCE_ACTION_ID.deleteRerun,
      label: '削除を再実行',
      visible: deleting && state.deleteJobFailed,
      disabledReason: null,
      level: 'confirm',
    },
  ]
}

/** 行の主操作(S1)。クロール起動、削除中で削除ジョブが失敗しているときは「削除を再実行」。 */
export function rowPrimaryActionId(state: SourceActionState): SourceActionId | null {
  const visible = new Set(
    sourceActions(state)
      .filter((a) => a.visible)
      .map((a) => a.id),
  )
  if (visible.has(SOURCE_ACTION_ID.crawlStart)) return SOURCE_ACTION_ID.crawlStart
  if (visible.has(SOURCE_ACTION_ID.deleteRerun)) return SOURCE_ACTION_ID.deleteRerun
  return null
}

/** S2 の主操作は「クロール起動」だけ(削除中は主操作なし。「削除を再実行」は副次の見た目)。 */
export const DETAIL_PRIMARY_ACTION_ID = SOURCE_ACTION_ID.crawlStart

/**
 * ロック状態カードの「ロックを解放…」を出すか。解放できるロック状態のときだけ。
 * データソースの `status` には依存しない(`status=null`・削除中でも、止まったロックの復旧口を残す。EP-08 は設定がなくても解放できる)。
 */
export function canReleaseLock(view: LockStateView): boolean {
  return view.actions.includes('release-lock')
}
