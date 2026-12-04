// J2 の操作の出し分けの表(jobs 2.3・E 6.7)。状態の組合せごとに、出す操作・無効の理由・補足・主操作を固定する。
import { describe, expect, it } from 'vitest'

import { jobDetails } from '../../../../tests/support/admin/fixtures/jobs'
import { RERUN_STALLED_REASON, RERUN_SUPERSEDED_REASON } from '@/admin/lib/rerunBlockedReason'

import {
  isActiveJob,
  isLeaseExpired,
  isLiveJob,
  isRerunOffered,
  JOB_ACTION_ID,
  jobActions,
  type JobActionState,
} from './jobActions'

function state(overrides: Partial<JobActionState> = {}): JobActionState {
  const {
    status,
    job_type,
    stalled,
    cancellable,
    rerunnable,
    rerun_blocked_reason,
    latest_for_source,
  } = jobDetails.succeeded()
  return {
    status,
    job_type,
    stalled,
    cancellable,
    rerunnable,
    rerun_blocked_reason,
    latest_for_source,
    deleteRerun: 'allowed',
    ...overrides,
  }
}

/** 出す操作の `id: 無効の理由 | ''`。 */
function shown(view: ReturnType<typeof jobActions>): Record<string, string> {
  return Object.fromEntries(
    view.actions.filter((a) => a.visible).map((a) => [a.id, a.disabledReason ?? '']),
  )
}

describe('jobActions: クロール', () => {
  it('実行待ち・実行中(リース期限内): 「更新」「取消」。主操作なし。自動更新の対象', () => {
    for (const status of ['queued', 'running'] as const) {
      const job = state({ status, cancellable: true, rerun_blocked_reason: 'not_failed' })
      const view = jobActions(job)

      expect(shown(view)).toEqual({ refresh: '', cancel: '' })
      expect(view.primaryActionId).toBeNull()
      expect(view.notes).toEqual([])
      expect(isLiveJob(job)).toBe(true)
    }
  })

  it('失敗(最新のジョブ・再実行できる): 「再実行」が主操作', () => {
    const view = jobActions(
      state({ status: 'failed', rerunnable: true, rerun_blocked_reason: null }),
    )

    expect(shown(view)).toEqual({ rerun: '' })
    expect(view.primaryActionId).toBe(JOB_ACTION_ID.rerun)
  })

  it('失敗(より新しいジョブがある): 「再実行」を無効にして理由を出す。主操作なし', () => {
    const view = jobActions(
      state({ status: 'failed', latest_for_source: false, rerun_blocked_reason: 'superseded' }),
    )

    expect(shown(view)).toEqual({ rerun: RERUN_SUPERSEDED_REASON })
    expect(view.primaryActionId).toBeNull()
  })

  it('リース切れ(ロック未解放): 「ロックを解放…」が主操作。「再実行」は無効+理由。取消は出さない。自動更新の対象ではない', () => {
    const job = state({
      status: 'running',
      stalled: true,
      cancellable: false,
      rerun_blocked_reason: 'stalled',
    })
    const view = jobActions(job)

    expect(shown(view)).toEqual({ rerun: RERUN_STALLED_REASON, 'release-lock': '' })
    expect(view.primaryActionId).toBe(JOB_ACTION_ID.releaseLock)
    expect(isLiveJob(job)).toBe(false)
  })

  it('ロック解放済み(失敗・再実行できる): 「再実行」', () => {
    const view = jobActions(
      state({ status: 'failed', rerunnable: true, rerun_blocked_reason: null }),
    )

    expect(shown(view)).toEqual({ rerun: '' })
  })

  it('成功・一部成功・取消: 操作なし(起動はデータソースから)', () => {
    for (const status of ['succeeded', 'partially_succeeded', 'cancelled'] as const) {
      const view = jobActions(state({ status, rerun_blocked_reason: 'not_failed' }))

      expect(shown(view)).toEqual({})
      expect(view.notes).toEqual([])
      expect(view.primaryActionId).toBeNull()
    }
  })

  it('再実行の理由が source_deleting・source_missing: 「再実行」を出さず、補足だけ(「削除中」とは表示しない)', () => {
    const deleting = jobActions(
      state({ status: 'failed', rerun_blocked_reason: 'source_deleting' }),
    )
    const missing = jobActions(state({ status: 'failed', rerun_blocked_reason: 'source_missing' }))

    expect(shown(deleting)).toEqual({})
    expect(deleting.notes).toEqual(['データソースは削除中のため、再実行できません。'])
    expect(shown(missing)).toEqual({})
    expect(missing.notes).toEqual(['データソースが登録されていないため、再実行できません。'])
  })

  it('再実行の補足(source_deleting・source_missing)は失敗のときだけ。成功・取消・実行中では出さない', () => {
    for (const status of ['succeeded', 'partially_succeeded', 'cancelled', 'running'] as const) {
      for (const reason of ['source_deleting', 'source_missing'] as const) {
        const view = jobActions(state({ status, rerun_blocked_reason: reason }))

        expect(view.notes).toEqual([])
        expect(shown(view)).not.toHaveProperty('rerun')
      }
    }
  })

  it('not_crawl・not_failed の失敗でない状態では、再実行を出さず補足も出さない', () => {
    const view = jobActions(state({ status: 'succeeded', rerun_blocked_reason: 'not_failed' }))

    expect(shown(view)).toEqual({})
    expect(view.notes).toEqual([])
  })

  describe('取得できなかった導出値(null)があるとき、取消・再実行を出さず、理由を補足に出す', () => {
    it('stalled=null(実行中): 取消を出さない(cancellable が true でも)。更新は出す', () => {
      const view = jobActions(
        state({ status: 'running', stalled: null, cancellable: true, rerunnable: null }),
      )

      expect(shown(view)).toEqual({ refresh: '' })
      expect(view.notes).toEqual([
        'リース切れかどうかを確認できないため、取消・再実行を表示しません。',
      ])
    })

    it('失敗で stalled・rerunnable・latest_for_source がすべて null: 再実行を出さない(rerunnable が true でも)', () => {
      const view = jobActions({ ...jobDetails.flagsUnavailable(), deleteRerun: 'allowed' })

      expect(shown(view)).toEqual({})
      expect(view.notes).toEqual([
        'リース切れかどうかを確認できないため、取消・再実行を表示しません。',
        'データソースの最新のジョブかどうかを確認できないため、再実行を表示しません。',
      ])
      const inconsistent = jobActions(
        state({ status: 'failed', stalled: null, rerunnable: true, latest_for_source: null }),
      )
      expect(shown(inconsistent)).toEqual({})
    })

    it('失敗で rerunnable だけ null(データソースの設定の読み取り失敗を含む): 再実行を出さない', () => {
      const view = jobActions(
        state({ status: 'failed', rerunnable: null, rerun_blocked_reason: null }),
      )

      expect(shown(view)).toEqual({})
      expect(view.notes).toEqual(['再実行できるかどうかを確認できないため、再実行を表示しません。'])
    })

    it('latest_for_source だけ null: 再実行を出さず、理由を補足に出す', () => {
      const view = jobActions(
        state({
          status: 'failed',
          rerunnable: true,
          rerun_blocked_reason: null,
          latest_for_source: null,
        }),
      )

      expect(shown(view)).toEqual({})
      expect(view.notes).toEqual([
        'データソースの最新のジョブかどうかを確認できないため、再実行を表示しません。',
      ])
    })

    it('成功のジョブでは、導出値が null でも補足を出さない', () => {
      const view = jobActions(
        state({ status: 'succeeded', latest_for_source: null, rerunnable: null }),
      )

      expect(view.notes).toEqual([])
    })
  })
})

describe('jobActions: ソース削除', () => {
  it('実行待ち・実行中: 「更新」だけ。取消できない旨を補足に出す', () => {
    for (const status of ['queued', 'running'] as const) {
      const view = jobActions(state({ job_type: 'source_delete', status, cancellable: false }))

      expect(shown(view)).toEqual({ refresh: '' })
      expect(view.notes).toEqual(['ソース削除ジョブは取消できません。完了を待ってください。'])
    }
  })

  it('stalled=null(リース切れかどうか不明): 実行待ち・実行中は取消できない旨だけ。ロック解放は出さない', () => {
    for (const status of ['queued', 'running'] as const) {
      const view = jobActions(
        state({ job_type: 'source_delete', status, stalled: null, cancellable: false }),
      )

      expect(shown(view)).toEqual({ refresh: '' })
      expect(view.primaryActionId).toBeNull()
      expect(view.notes).toEqual(['ソース削除ジョブは取消できません。完了を待ってください。'])
    }
  })

  it('失敗で、現在のデータソースがこのジョブの削除の失敗で止まっている(allowed): 「削除を再実行」が主操作。補足なし', () => {
    const view = jobActions(
      state({ job_type: 'source_delete', status: 'failed', deleteRerun: 'allowed' }),
    )

    expect(shown(view)).toEqual({ 'delete-rerun': '' })
    expect(view.primaryActionId).toBe(JOB_ACTION_ID.deleteRerun)
    expect(view.notes).toEqual([])
  })

  describe('失敗でも、現在のデータソースを確認できていないときは「削除を再実行」を出さない', () => {
    it.each([
      ['checking', []],
      ['unavailable', ['データソースの状態を確認できないため、削除の再実行を表示できません。']],
      ['source-missing', ['データソースは既に削除されています。']],
      [
        'not-current',
        ['現在のデータソースの状態では再実行できません。データソースの詳細で確認してください。'],
      ],
    ] as const)('%s', (deleteRerun, notes) => {
      const view = jobActions(state({ job_type: 'source_delete', status: 'failed', deleteRerun }))

      expect(shown(view)).toEqual({})
      expect(view.primaryActionId).toBeNull()
      expect(view.notes).toEqual(notes)
    })

    it('失敗でないジョブでは、確認結果によらず補足を出さない(成功・実行中)', () => {
      for (const status of ['succeeded', 'running'] as const) {
        const view = jobActions(
          state({ job_type: 'source_delete', status, deleteRerun: 'not-current' }),
        )

        expect(shown(view)).not.toHaveProperty('delete-rerun')
        expect(view.notes.join('')).not.toContain('データソース')
      }
    })
  })

  it('成功: 操作なし', () => {
    const view = jobActions(state({ job_type: 'source_delete', status: 'succeeded' }))

    expect(shown(view)).toEqual({})
    expect(view.notes).toEqual([])
  })

  it('リース切れ: 「ロックを解放…」が主操作。取消の補足は出さない', () => {
    const view = jobActions(state({ job_type: 'source_delete', status: 'running', stalled: true }))

    expect(shown(view)).toEqual({ 'release-lock': '' })
    expect(view.primaryActionId).toBe(JOB_ACTION_ID.releaseLock)
    expect(view.notes).toEqual([])
  })
})

describe('jobActions: 状態・種別が読めないジョブには操作そのものを出さない', () => {
  it('status=null', () => {
    const view = jobActions({ ...jobDetails.statusNull(), deleteRerun: 'allowed' })

    expect(view.actions).toEqual([])
    expect(view.primaryActionId).toBeNull()
    expect(view.notes).toHaveLength(1)
  })

  it('job_type=null(status は読める)', () => {
    const view = jobActions(state({ status: 'failed', job_type: null, rerunnable: true }))

    expect(view.actions).toEqual([])
  })
})

describe('jobActions: 操作の水準(DS 4.13・admin-view 6 章)', () => {
  it('取消・再実行・削除を再実行は要確認・標準、ロック解放は要確認・警告つき。「⋮」に入る要入力確認はない', () => {
    const crawl = jobActions(
      state({ status: 'running', stalled: true, rerun_blocked_reason: 'stalled' }),
    )
    const cancellable = jobActions(state({ status: 'running', cancellable: true }))
    const del = jobActions(state({ job_type: 'source_delete', status: 'failed' }))

    const level = (view: ReturnType<typeof jobActions>, id: string) =>
      view.actions.find((a) => a.id === id)?.level
    expect(level(cancellable, 'cancel')).toBe('confirm')
    expect(level(crawl, 'rerun')).toBe('confirm')
    expect(level(crawl, 'release-lock')).toBe('confirm-warning')
    expect(level(del, 'delete-rerun')).toBe('confirm')
    expect(level(cancellable, 'refresh')).toBe('normal')
  })
})

describe('isRerunOffered(失敗アラートの案内と、出ている操作を合わせる)', () => {
  it('「再実行」が有効に出ている(クロール)・「削除を再実行」が出ている(ソース削除): true', () => {
    expect(
      isRerunOffered(
        jobActions(state({ status: 'failed', rerunnable: true, rerun_blocked_reason: null })),
      ),
    ).toBe(true)
    expect(isRerunOffered(jobActions(state({ job_type: 'source_delete', status: 'failed' })))).toBe(
      true,
    )
  })

  it('「再実行」が無効(より新しいジョブ・ロックが残っている): false', () => {
    expect(
      isRerunOffered(
        jobActions(
          state({ status: 'failed', latest_for_source: false, rerun_blocked_reason: 'superseded' }),
        ),
      ),
    ).toBe(false)
    expect(
      isRerunOffered(
        jobActions(state({ status: 'running', stalled: true, rerun_blocked_reason: 'stalled' })),
      ),
    ).toBe(false)
  })

  it('操作が出ない(設定がない・削除中・導出値が null・種別が読めない・削除の再実行が確認できない): false', () => {
    for (const view of [
      jobActions(state({ status: 'failed', rerun_blocked_reason: 'source_missing' })),
      jobActions(state({ status: 'failed', rerun_blocked_reason: 'source_deleting' })),
      jobActions(state({ status: 'failed', rerunnable: null })),
      jobActions(state({ status: 'failed', job_type: null, rerunnable: true })),
      jobActions(state({ job_type: 'source_delete', status: 'failed', deleteRerun: 'checking' })),
      jobActions(
        state({ job_type: 'source_delete', status: 'failed', deleteRerun: 'not-current' }),
      ),
    ]) {
      expect(isRerunOffered(view)).toBe(false)
    }
  })
})

describe('状態の判定(重複させず 1 か所で持つ)', () => {
  it('isLeaseExpired: 実行中で stalled=true のときだけ(実行待ち・stalled=false・null は違う)', () => {
    expect(isLeaseExpired({ status: 'running', stalled: true })).toBe(true)
    expect(isLeaseExpired({ status: 'running', stalled: false })).toBe(false)
    expect(isLeaseExpired({ status: 'running', stalled: null })).toBe(false)
    expect(isLeaseExpired({ status: 'queued', stalled: true })).toBe(false)
    expect(isLeaseExpired({ status: 'failed', stalled: true })).toBe(false)
  })

  it('isActiveJob: 保存上の状態が実行待ち・実行中(リース切れを含む)', () => {
    expect(isActiveJob({ status: 'queued' })).toBe(true)
    expect(isActiveJob({ status: 'running' })).toBe(true)
    for (const status of [
      'succeeded',
      'partially_succeeded',
      'failed',
      'cancelled',
      null,
    ] as const) {
      expect(isActiveJob({ status })).toBe(false)
    }
  })

  it('isLiveJob: 実行待ち・実行中でリース期限内(stalled=true は対象外。null は対象)', () => {
    expect(isLiveJob({ status: 'running', stalled: false })).toBe(true)
    expect(isLiveJob({ status: 'running', stalled: null })).toBe(true)
    expect(isLiveJob({ status: 'running', stalled: true })).toBe(false)
    expect(isLiveJob({ status: 'failed', stalled: false })).toBe(false)
  })
})
