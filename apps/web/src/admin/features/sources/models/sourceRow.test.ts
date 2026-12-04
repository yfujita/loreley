import { describe, expect, it } from 'vitest'

import { jobBrief } from '../../../../../tests/support/admin/fixtures/jobs'
import { sourceList, sourceListItem } from '../../../../../tests/support/admin/fixtures/sources'

import { toSourceRow } from './sourceRow'

describe('toSourceRow(S1 の行。F 3.9)', () => {
  it('通常の行: 登録文書数・最終クロール・操作(クロール起動が主操作)', () => {
    const row = toSourceRow(sourceListItem())

    expect(row).toMatchObject({
      sourceId: 'demo-handbook',
      documentCount: 1284,
      documentCountCell: { kind: 'value', value: 1284 },
      isDeleting: false,
      deletion: null,
      statusUnreadable: false,
      primaryActionId: 'crawl-start',
    })
    expect(row.lastCrawl).toMatchObject({ kind: 'job', tag: 'succeeded' })
  })

  it('登録文書数が取得できない行は unavailable。他の行には影響しない(1 行だけの失敗)', () => {
    const [a, b] = sourceList.oneRowUnavailable().items.map(toSourceRow)

    expect(a?.documentCountCell.kind).toBe('value')
    expect(b?.documentCountCell).toMatchObject({ kind: 'unavailable', reason: 'timeout' })
  })

  it('未実行(キーなし)と読み取り失敗(キーあり)を区別する', () => {
    const [neverCrawled, failed] = sourceList.neverCrawledAndFailedMixed().items.map(toSourceRow)

    expect(neverCrawled?.lastCrawl).toEqual({ kind: 'never' })
    expect(failed?.lastCrawl).toEqual({ kind: 'unavailable' })
  })

  it('削除中: 削除ジョブが実行中なら操作なし・補足は「完了を待ってください」。失敗なら「削除を再実行」だけ', () => {
    const [running, failed] = sourceList.deleting().items.map(toSourceRow)

    expect(running).toMatchObject({
      isDeleting: true,
      deletion: { note: '削除ジョブの完了を待ってください', hasActions: false },
      primaryActionId: null,
    })
    expect(failed).toMatchObject({
      deletion: { note: '削除ジョブが失敗しました', hasActions: true },
      primaryActionId: 'delete-rerun',
    })
  })

  it('deleteJobId: 削除ジョブがあれば job_id(「削除を再実行」が rerun_of で送る)。ない・取得できない行は null', () => {
    const [running, failed] = sourceList.deleting().items.map(toSourceRow)
    const unavailable = toSourceRow(
      sourceListItem({
        status: 'deleting',
        delete_job: null,
        unavailable: { delete_job: 'store_unavailable' },
      }),
    )

    expect(running?.deleteJobId).toBe('job-del-1')
    expect(failed?.deleteJobId).toBe('job-del-2')
    expect(unavailable.deleteJobId).toBeNull()
    expect(toSourceRow(sourceListItem()).deleteJobId).toBeNull()
  })

  it('削除ジョブの状態を取得できない削除中の行は、再実行を出さず、取得できない旨を補足にする', () => {
    const row = toSourceRow(
      sourceListItem({
        status: 'deleting',
        delete_job: null,
        unavailable: { delete_job: 'store_unavailable' },
      }),
    )

    expect(row.deletion).toEqual({ note: '削除ジョブの状態を取得できません', hasActions: false })
  })

  it('status=null の行は「削除中」と判定せず、状態は読めない値にして、操作を出さない', () => {
    const row = toSourceRow(sourceList.statusNull().items[0]!)

    expect(row).toMatchObject({
      isDeleting: false,
      deletion: null,
      statusUnreadable: true,
      primaryActionId: null,
    })
    expect(row.actions.filter((action) => action.visible)).toEqual([])
  })

  it('削除ジョブが delete_job にあっても、status が active なら削除中にしない(過去の記録)', () => {
    const row = toSourceRow(
      sourceListItem({ delete_job: jobBrief({ job_type: 'source_delete', status: 'failed' }) }),
    )

    expect(row.isDeleting).toBe(false)
    expect(row.primaryActionId).toBe('crawl-start')
  })
})
