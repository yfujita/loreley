import { describe, expect, it } from 'vitest'

import type { LockStateView } from '@/admin/lib/lockStateView'

import {
  canReleaseLock,
  rowPrimaryActionId,
  SOURCE_ACTION_ID,
  sourceActions,
  type SourceActionState,
} from './sourceActions'

const visibleIds = (state: SourceActionState) =>
  sourceActions(state)
    .filter((action) => action.visible)
    .map((action) => action.id)

describe('sourceActions(状態 → 操作。DS 4.13・sources 1.8)', () => {
  it.each<[string, SourceActionState, string[]]>([
    ['active', { status: 'active', deleteJobFailed: false }, ['edit', 'crawl-start', 'delete']],
    // active なら、削除ジョブの失敗(過去の記録)があっても「削除を再実行」は出さない
    [
      'active・削除ジョブ失敗',
      { status: 'active', deleteJobFailed: true },
      ['edit', 'crawl-start', 'delete'],
    ],
    // 削除中は起動・編集・削除を出さない(拒否されるため)。失敗しているときだけ「削除を再実行」
    ['deleting・削除ジョブ実行中', { status: 'deleting', deleteJobFailed: false }, []],
    ['deleting・削除ジョブ失敗', { status: 'deleting', deleteJobFailed: true }, ['delete-rerun']],
    // `status=null`(保存値が読めない)・未知の値は、「削除中」の判定も操作も出さない
    ['status=null', { status: null, deleteJobFailed: false }, []],
    ['status=null・削除ジョブ失敗', { status: null, deleteJobFailed: true }, []],
    ['未知の status', { status: 'archived', deleteJobFailed: true }, []],
  ])('%s', (_name, state, expected) => {
    expect(visibleIds(state)).toEqual(expected)
  })

  it('水準: 起動は要確認、削除は要入力確認(危険色の常設ボタンにしない)、編集は通常', () => {
    const levels = Object.fromEntries(
      sourceActions({ status: 'active', deleteJobFailed: false }).map((a) => [a.id, a.level]),
    )

    expect(levels).toEqual({
      edit: 'normal',
      'crawl-start': 'confirm',
      delete: 'confirm-typed',
      'delete-rerun': 'confirm',
    })
  })

  it('無効+理由の操作は持たない(状況が変わっても実行できるものがない)', () => {
    expect(
      sourceActions({ status: 'active', deleteJobFailed: false }).every(
        (a) => a.disabledReason === null,
      ),
    ).toBe(true)
  })
})

describe('rowPrimaryActionId(S1 の行の主操作)', () => {
  it.each<[SourceActionState, string | null]>([
    [{ status: 'active', deleteJobFailed: false }, SOURCE_ACTION_ID.crawlStart],
    [{ status: 'deleting', deleteJobFailed: true }, SOURCE_ACTION_ID.deleteRerun],
    [{ status: 'deleting', deleteJobFailed: false }, null],
    [{ status: null, deleteJobFailed: false }, null],
  ])('%j → %s', (state, expected) => {
    expect(rowPrimaryActionId(state)).toBe(expected)
  })
})

describe('canReleaseLock(ロック状態カードの「ロックを解放…」)', () => {
  const releasable: LockStateView = {
    kind: 'orphan',
    tag: null,
    warning: true,
    actions: ['release-lock'],
  }
  const notReleasable: LockStateView = { ...releasable, kind: 'none', actions: [] }

  it('解放できるロック状態のときだけ。削除中のデータソースでも出す(止まった削除ジョブのロックを解放できる)', () => {
    expect(canReleaseLock(releasable, 'active')).toBe(true)
    expect(canReleaseLock(releasable, 'deleting')).toBe(true)
    expect(canReleaseLock(notReleasable, 'active')).toBe(false)
  })

  it('status=null(状態が読めない)では出さない', () => {
    expect(canReleaseLock(releasable, null)).toBe(false)
  })
})
