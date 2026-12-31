import { describe, expect, it } from 'vitest'

import { describeError } from '@/admin/api'
import type { ApiError } from '@/shared/api/apiError'

import {
  existingJob,
  SENTINEL_LEASE_EXPIRES_AT,
} from '../../../../tests/support/admin/fixtures/jobs'
import { jobRerunFailure } from './refusal'

function rerun(
  error: ApiError,
  options = { resumeIfAvailable: false, forceDelete: true, rewriteMode: false },
) {
  return jobRerunFailure(describeError(error, { operation: 'startCrawl' }), {
    sourceId: 'demo-handbook',
    options,
  })
}
const api = (status: number, code: string, details?: Record<string, unknown>): ApiError => ({
  kind: 'api',
  status,
  code,
  retryable: false,
  outcomeUnknown: false,
  ...(details !== undefined && { details }),
})

describe('jobRerunFailure(DLG-4 の拒否・失敗。DLG-1 と同じ EP-06 の組み立て)', () => {
  it('409 lock_held(実行中のジョブ): 別のジョブが実行中。引き継ぐ指定が反映されていない旨', () => {
    const failure = rerun(
      api(409, 'lock_held', { lock_state: 'held_crawl', existing_job: { ...existingJob() } }),
    )

    expect(failure.title).toBe('再実行できませんでした: 別のジョブが実行中です')
    expect(failure.paragraphs.map((paragraph) => paragraph.strong)).toContain(
      '指定した強制削除モードは反映されていません。',
    )
    expect(failure.actions).toEqual([
      { kind: 'job', jobId: existingJob().job_id, label: 'ジョブを表示' },
    ])
    expect(failure.canRetry).toBe(false)
  })

  it('引き継ぐ指定がなければ、指定が反映されていない旨は書かない', () => {
    const failure = rerun(
      api(409, 'lock_held', { lock_state: 'held_crawl', existing_job: existingJob() }),
      {
        resumeIfAvailable: false,
        forceDelete: false,
        rewriteMode: false,
      },
    )

    expect(failure.paragraphs.every((paragraph) => paragraph.strong === null)).toBe(true)
  })

  it('リース切れ(期限が番兵): 期限切れとして扱い、ロックを解放してから再実行するよう案内する', () => {
    const failure = rerun(
      api(409, 'lock_held', {
        lock_state: 'lease_expired',
        existing_job: { ...existingJob(), lease_expires_at: SENTINEL_LEASE_EXPIRES_AT },
      }),
    )

    expect(failure.title).toContain('止まったジョブのロックが残っています')
    expect(failure.paragraphs[0]?.text).toContain(
      'ロックを解放してから、もう一度再実行してください',
    )
    expect(failure.existingJob?.leaseExpiry).toBe('期限切れ')
  })

  it('結果不明(通信断): 再試行を出さず、状態を確認する導線を出す。再実行の文言', () => {
    const failure = rerun({ kind: 'network' })

    expect(failure.title).toBe('操作が実行されたか確認できません')
    expect(failure.canRetry).toBe(false)
    expect(failure.paragraphs[0]?.text).toContain('クロールの再実行')
    expect(failure.actions.map((action) => action.label)).toEqual([
      'ジョブ一覧で確認',
      'データソースの詳細で確認',
    ])
  })

  it('メンテナンス中: 解除後にもう一度再実行する旨', () => {
    const failure = rerun(api(409, 'maintenance_enabled'))

    expect(failure.title).toBe('再実行できませんでした: メンテナンス中です')
    expect(failure.paragraphs[0]?.text).toContain('もう一度再実行してください')
  })
})
