import { describe, expect, it } from 'vitest'

import { jobList, jobListItem } from '../../../../../tests/support/admin/fixtures/jobs'
import { CANCEL_BLOCKED_WHILE_REFRESHING, JOB_ROW_ACTION_ID, toJobRow } from './jobRow'

const ENABLED = { cancelBlockedReason: null }

const cancel = (row: ReturnType<typeof toJobRow>) =>
  row.actions.find((action) => action.id === JOB_ROW_ACTION_ID.cancel)

describe('toJobRow(J1 の行モデル。jobs 1.3・1.4)', () => {
  it('取消は API の cancellable に従う(実行待ち・実行中の取消できる行だけ)', () => {
    const [running, failed] = jobList.normal().items
    const row = toJobRow(running!, ENABLED)

    expect(cancel(row)).toMatchObject({
      visible: true,
      disabledReason: null,
      label: '取消',
      level: 'confirm',
    })
    expect(cancel(toJobRow(failed!, ENABLED))?.visible).toBe(false)
  })

  it('前回データの表示中(cancelBlockedReason あり)は、取消を無効にして理由を出す', () => {
    const [running] = jobList.normal().items
    const row = toJobRow(running!, { cancelBlockedReason: CANCEL_BLOCKED_WHILE_REFRESHING })

    expect(cancel(row)).toMatchObject({
      visible: true,
      disabledReason: CANCEL_BLOCKED_WHILE_REFRESHING,
    })
  })

  it('status=null: タグを出さず、取消も出さない(cancellable が true でも)。読み上げ用の補足を持つ', () => {
    const [unreadable] = jobList.statusNull().items
    const row = toJobRow({ ...unreadable!, cancellable: true }, ENABLED)

    expect(row.statusView).toEqual({ kind: 'unreadable' })
    expect(cancel(row)?.visible).toBe(false)
    expect(row.typeLabel).toBeNull()
    expect(row.triggerLabel).toBeNull()
    expect(row.noActionNote).toBe('状態を読み取れないため操作できません')
  })

  it('リース切れ: 「失敗(リース切れ)」+取消なし。操作はジョブ詳細にある旨', () => {
    const [stalled] = jobList.stalled().items
    const row = toJobRow(stalled!, ENABLED)

    expect(row.statusView).toMatchObject({ tag: 'failed_lease_expired', note: 'ロック未解放' })
    expect(cancel(row)?.visible).toBe(false)
    expect(row.noActionNote).toBe('操作はジョブ詳細にあります')
  })

  it('その行だけ stalled を取得できない(unavailable): 取消を出さず、補足を出す。他の行には影響しない', () => {
    const [unknownLease, ok] = jobList.oneRowStalledUnavailable().items
    const row = toJobRow(unknownLease!, ENABLED)

    expect(row.stalledUnavailable).toBe(true)
    expect(cancel(row)?.visible).toBe(false)
    expect(row.noActionNote).toContain('リース切れかどうかを確認できない')
    expect(toJobRow(ok!, ENABLED).stalledUnavailable).toBe(false)
    expect(cancel(toJobRow(ok!, ENABLED))?.visible).toBe(true)
  })

  it('ソース削除ジョブ(実行中): 取消を出さず、取消できない旨を読み上げる', () => {
    const row = toJobRow(
      jobListItem({ job_type: 'source_delete', status: 'running', cancellable: false }),
      ENABLED,
    )

    expect(row.typeLabel).toBe('ソース削除')
    expect(cancel(row)?.visible).toBe(false)
    expect(row.noActionNote).toBe('ソース削除ジョブは取消できません')
  })

  it('起動時の指定は「あり」のときだけ(null・false は出さない)。種別・起動の日本語表記', () => {
    const on = toJobRow(
      jobListItem({ force_delete: true, rewrite_mode: true, trigger: 'schedule' }),
      ENABLED,
    )
    const off = toJobRow(jobListItem({ force_delete: false, rewrite_mode: false }), ENABLED)
    const nullFlags = toJobRow(jobList.nullFlags().items[0]!, ENABLED)

    expect(on).toMatchObject({
      forceDelete: true,
      rewriteMode: true,
      typeLabel: 'クロール',
      triggerLabel: '定期',
    })
    expect(off).toMatchObject({ forceDelete: false, rewriteMode: false, triggerLabel: '手動' })
    expect(nullFlags).toMatchObject({ forceDelete: false, rewriteMode: false })
  })

  it('未知の種別・起動は null(「—」)。プロトタイプのキーも拾わない', () => {
    const row = toJobRow(
      jobListItem({ job_type: 'constructor' as never, trigger: 'toString' as never }),
      ENABLED,
    )

    expect(row.typeLabel).toBeNull()
    expect(row.triggerLabel).toBeNull()
  })

  it('取消できない通常の行は「操作なし」', () => {
    expect(toJobRow(jobListItem({ status: 'succeeded' }), ENABLED).noActionNote).toBe('操作なし')
  })
})
