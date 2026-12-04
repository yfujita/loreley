import { describe, expect, it } from 'vitest'

import { describeError } from '@/admin/api'
import type { ApiError } from '@/shared/api/apiError'

import { existingJob } from '../../../../tests/support/admin/fixtures/jobs'
import { lockReleaseFailure, nothingToReleaseNotice } from './refusal'

function release(error: ApiError) {
  return lockReleaseFailure(describeError(error, { operation: 'releaseLock' }), {
    sourceId: 'demo-handbook',
  })
}
const inUse = (details: Record<string, unknown>): ApiError => ({
  kind: 'api',
  status: 409,
  code: 'lock_in_use',
  retryable: false,
  outcomeUnknown: false,
  details,
})

describe('lockReleaseFailure(DLG-5 の解放できない理由。sources 1.5)', () => {
  it('リース期限内の実行中: 取消を案内し、ジョブ詳細へ導く', () => {
    const failure = release(inUse({ lock_state: 'held_crawl', existing_job: existingJob() }))

    expect(failure).toMatchObject({
      title: expect.stringContaining('ジョブが実行中です'),
      actions: [{ kind: 'job', label: 'ジョブを表示' }],
      canRetry: false,
    })
    expect(failure.paragraphs[0]?.text).toContain('取消を使ってください')
  })

  it('リース期限内の削除ジョブ: 完了を待つ', () => {
    const failure = release(
      inUse({
        lock_state: 'held_delete',
        existing_job: existingJob({ job_type: 'source_delete' }),
      }),
    )

    expect(failure.title).toContain('削除ジョブが実行中です')
    expect(failure.paragraphs[0]?.text).toContain('完了を待ってください')
  })

  it('取得直後: しばらくしてからやり直す。ジョブ記録がない既存ジョブへのリンクは出さない', () => {
    const failure = release(
      inUse({
        lock_state: 'just_acquired',
        existing_job: { ...existingJob(), status: null, job_type: null },
      }),
    )

    expect(failure.title).toContain('ロックを取得した直後です')
    expect(failure.actions).toEqual([])
  })

  it('lock_state が unknown: 理由を断定せず「状態を確認できないため解放しませんでした」', () => {
    const failure = release(inUse({ lock_state: 'unknown', existing_job: null }))

    expect(failure.paragraphs[0]?.text).toContain('状態を確認できないため解放しませんでした')
  })

  it('結果不明(通信断・Nginx の HTML)は lock_in_use と取り違えず、状態を確認する導線', () => {
    expect(release({ kind: 'network' } as ApiError)).toMatchObject({
      title: '操作が実行されたか確認できません',
      canRetry: false,
    })
  })

  it('released=false: 成功の文言にしない。info のアラートで、状態を確認する導線', () => {
    expect(nothingToReleaseNotice('demo-handbook')).toMatchObject({
      variant: 'info',
      title: '解放するロックがありませんでした',
      canRetry: false,
      actions: [{ kind: 'source', sourceId: 'demo-handbook' }],
    })
  })
})
