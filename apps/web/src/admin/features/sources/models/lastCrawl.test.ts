import { describe, expect, it } from 'vitest'

import { jobBrief } from '../../../../../tests/support/admin/fixtures/jobs'
import type { CellState } from '@/admin/lib/unavailable'
import type { JobBrief } from '@/admin/api'

import { lastCrawlView } from './lastCrawl'

const value = (job: JobBrief): CellState<JobBrief> => ({ kind: 'value', value: job })

describe('lastCrawlView(最終クロール。admin-view 7.3)', () => {
  it('取得できない・未実行は区別する(source-a の未実行と source-b の読み取り失敗)', () => {
    expect(lastCrawlView({ kind: 'none' })).toEqual({ kind: 'never' })
    expect(lastCrawlView({ kind: 'unavailable', reason: 'store_unavailable' })).toEqual({
      kind: 'unavailable',
    })
  })

  it('ジョブ記録の status が読めない(null)ときは、タグを出さない', () => {
    expect(lastCrawlView(value(jobBrief({ status: null })))).toEqual({ kind: 'unreadable' })
  })

  it('終了済みは終了日時。実行待ちは日時なし。実行中は「開始」+開始日時', () => {
    const succeeded = lastCrawlView(value(jobBrief({ status: 'succeeded' })))
    const queued = lastCrawlView(
      value(jobBrief({ status: 'queued', started_at: null, finished_at: null })),
    )
    const running = lastCrawlView(
      value(
        jobBrief({ status: 'running', started_at: '2026-11-22T01:00:05.000Z', finished_at: null }),
      ),
    )

    expect(succeeded).toMatchObject({
      tag: 'succeeded',
      time: { prefix: null, iso: '2026-11-22T01:05:00.000Z' },
    })
    expect(queued).toMatchObject({ tag: 'queued', time: null })
    expect(running).toMatchObject({
      tag: 'running',
      time: { prefix: '開始', iso: '2026-11-22T01:00:05.000Z' },
    })
  })

  it('stalled=true の実行中は「失敗(リース切れ)」+「ロック未解放」。stalled=null(取得失敗)は通常の実行中', () => {
    expect(
      lastCrawlView(value(jobBrief({ status: 'running', stalled: true, finished_at: null }))),
    ).toMatchObject({ tag: 'failed_lease_expired', note: 'ロック未解放' })
    expect(
      lastCrawlView(value(jobBrief({ status: 'running', stalled: null, finished_at: null }))),
    ).toMatchObject({ tag: 'running', note: null })
    // 終了済みのジョブの stalled は見ない(リース切れは保存上 running のジョブだけ)
    expect(lastCrawlView(value(jobBrief({ status: 'succeeded', stalled: true })))).toMatchObject({
      tag: 'succeeded',
    })
  })

  it('failure_reason=lock_released の失敗は「失敗(ロック解放済み)」。それ以外の失敗は「失敗」', () => {
    expect(
      lastCrawlView(value(jobBrief({ status: 'failed', failure_reason: 'lock_released' }))),
    ).toMatchObject({ tag: 'failed_lock_released' })
    expect(
      lastCrawlView(value(jobBrief({ status: 'failed', failure_reason: 'internal_error' }))),
    ).toMatchObject({ tag: 'failed' })
  })
})
