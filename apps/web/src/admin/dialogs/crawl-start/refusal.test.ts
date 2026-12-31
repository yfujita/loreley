import { describe, expect, it } from 'vitest'

import { describeError, type ErrorDescription } from '@/admin/api'
import type { ApiError } from '@/shared/api/apiError'

import { existingJob } from '../../../../tests/support/admin/fixtures/jobs'
import { crawlStartFailure } from './refusal'

function api(
  code: string,
  options: { status?: number; retryable?: boolean; details?: Record<string, unknown> } = {},
): ApiError {
  return {
    kind: 'api',
    status: options.status ?? 409,
    code,
    retryable: options.retryable ?? false,
    outcomeUnknown: options.details?.outcome_unknown === true,
    ...(options.details !== undefined && { details: options.details }),
  }
}

function describeStart(error: unknown): ErrorDescription {
  return describeError(error, { operation: 'startCrawl' })
}

const FORCE = { resumeIfAvailable: false, forceDelete: true, rewriteMode: false }
const NO_OPTIONS = { resumeIfAvailable: false, forceDelete: false, rewriteMode: false }
const context = (options = NO_OPTIONS) => ({ sourceId: 'demo-handbook', options })

describe('crawlStartFailure(DLG-1 の拒否。admin-view 7.7・E 6.3)', () => {
  describe('409 lock_held', () => {
    it('別のジョブが実行中(held_crawl): error。既存ジョブ・リース期限・「ジョブを表示」。指定は反映されていないと太字で明示', () => {
      const failure = crawlStartFailure(
        describeStart(
          api('lock_held', {
            details: {
              lock_state: 'held_crawl',
              existing_job: existingJob(),
              requested: { force_delete: true, rewrite_mode: false },
            },
          }),
        ),
        context(FORCE),
      )

      expect(failure).toMatchObject({
        variant: 'error',
        title: expect.stringContaining('別のジョブが実行中です'),
        canRetry: false,
        existingJob: {
          jobId: 'job-20261122T010000Z-bbbb0002',
          label: 'クロール・実行中',
          linkable: true,
        },
        actions: [{ kind: 'job', jobId: 'job-20261122T010000Z-bbbb0002', label: 'ジョブを表示' }],
      })
      expect(failure.paragraphs).toContainEqual({
        strong: '指定した強制削除モードは反映されていません。',
        text: '起動していないため、実行中のジョブにも反映されません。',
      })
    })

    it('指定なしで起動したときは、「反映されていません」を出さない', () => {
      const failure = crawlStartFailure(
        describeStart(
          api('lock_held', { details: { lock_state: 'held_crawl', existing_job: existingJob() } }),
        ),
        context(),
      )

      expect(failure.paragraphs.every((p) => p.strong === null)).toBe(true)
    })

    it('リース切れ(lease_expired): warning。「ジョブ詳細でロックを解放」(J2)。成功扱いにはなっていない', () => {
      const failure = crawlStartFailure(
        describeStart(
          api('lock_held', {
            details: {
              lock_state: 'lease_expired',
              existing_job: existingJob({ lease_expires_at: '2026-11-22T01:03:00.000Z' }),
            },
          }),
        ),
        context(),
      )

      expect(failure).toMatchObject({
        variant: 'warning',
        title: expect.stringContaining('止まったジョブのロックが残っています'),
        actions: [{ kind: 'job', label: 'ジョブ詳細でロックを解放' }],
      })
      expect(failure.paragraphs[0]?.text).toContain('成功扱いにはなっていません')
      expect(failure.existingJob?.leaseExpiry).toBe('2026-11-22 10:03')
    })

    it('リース期限が番兵(読めない)なら「期限切れ」。日時として整形しない', () => {
      const failure = crawlStartFailure(
        describeStart(
          api('lock_held', {
            details: {
              lock_state: 'lease_expired',
              existing_job: existingJob({ lease_expires_at: '0001-01-01T00:00:00.000Z' }),
            },
          }),
        ),
        context(),
      )

      expect(failure.existingJob?.leaseExpiry).toBe('期限切れ')
    })

    it.each([
      ['status が null', { status: null }],
      ['status が未知の値', { status: 'paused' }],
      ['job_type が null', { job_type: null }],
    ])(
      '既存ジョブの %s のときは「ジョブを表示」を出さず、S2 のロック状態へ導く(EP-10 が 404 になりうる。FARC-P-35)',
      (_name, override) => {
        const failure = crawlStartFailure(
          describeStart(
            api('lock_held', {
              details: {
                lock_state: 'held_crawl',
                existing_job: { ...existingJob(), ...override },
              },
            }),
          ),
          context(),
        )

        expect(failure.existingJob?.linkable).toBe(false)
        expect(failure.actions).toEqual([
          { kind: 'source', sourceId: 'demo-handbook', label: 'ロック状態を確認' },
        ])
      },
    )

    it('既存ジョブの表示: 実行中で期限が読めないときは「期限を確認できません」。未知の status は生の文字列を出さない', () => {
      const failure = crawlStartFailure(
        describeStart(
          api('lock_held', {
            details: {
              lock_state: 'held_crawl',
              existing_job: { ...existingJob({ lease_expires_at: null }), status: 'paused' },
            },
          }),
        ),
        context(),
      )

      expect(failure.existingJob?.leaseExpiry).toBe('期限を確認できません')
      expect(failure.existingJob?.label).toBe('クロール・状態を確認できません')
      const queued = crawlStartFailure(
        describeStart(
          api('lock_held', {
            details: {
              lock_state: 'held_crawl',
              existing_job: existingJob({ status: 'queued', lease_expires_at: null }),
            },
          }),
        ),
        context(),
      )
      expect(queued.existingJob?.leaseExpiry).toBe('期限なし(実行待ち)')
    })

    it('孤児ロック(orphan): warning。S2 のロック状態カードへ(解放の入口は S2 だけ)', () => {
      const failure = crawlStartFailure(
        describeStart(
          api('lock_held', {
            details: {
              lock_state: 'orphan',
              existing_job: { ...existingJob(), status: null, job_type: null },
            },
          }),
        ),
        context(),
      )

      expect(failure).toMatchObject({
        variant: 'warning',
        actions: [{ kind: 'source', label: 'ロック状態を確認' }],
      })
    })

    it('取得直後(just_acquired)は「ジョブを表示」を出さず、待って確認するよう案内する', () => {
      const failure = crawlStartFailure(
        describeStart(
          api('lock_held', { details: { lock_state: 'just_acquired', existing_job: null } }),
        ),
        context(),
      )

      expect(failure.title).toContain('ロックを取得した直後です')
      expect(failure.actions.map((a) => a.kind)).toEqual(['source'])
    })

    it('lock_state が unknown・読めないときは、理由を断定しない', () => {
      for (const details of [{ lock_state: 'unknown' }, {}]) {
        const failure = crawlStartFailure(
          describeStart(api('lock_held', { details })),
          context(FORCE),
        )
        expect(failure.title).toContain('ロックの状態を確認できません')
      }
    })
  })

  it('メンテナンス中: error。次の行動なし(閉じるだけ)', () => {
    const failure = crawlStartFailure(describeStart(api('maintenance_enabled')), context())

    expect(failure).toMatchObject({
      variant: 'error',
      title: expect.stringContaining('メンテナンス中です'),
      actions: [],
      canRetry: false,
    })
    expect(failure.paragraphs[0]?.text).toContain('メンテナンスの解除は運用者が行います')
  })

  it('削除中: error。次の行動なし', () => {
    const failure = crawlStartFailure(describeStart(api('source_deleting')), context())

    expect(failure).toMatchObject({
      title: expect.stringContaining('このデータソースは削除中です'),
      actions: [],
    })
  })

  it('データソースがない: 一覧を更新する導線', () => {
    const failure = crawlStartFailure(
      describeStart(api('source_config_not_found', { status: 404 })),
      context(),
    )

    expect(failure).toMatchObject({
      title: expect.stringContaining('データソースが見つかりません'),
      actions: [{ kind: 'reload', label: '一覧を更新' }],
    })
  })

  it.each(['crawler_unavailable', 'crawler_unreachable'])(
    '%s(503・retryable): 実行ボタンを再試行として残す',
    (code) => {
      const failure = crawlStartFailure(
        describeStart(api(code, { status: 503, retryable: true })),
        context(),
      )

      expect(failure.canRetry).toBe(true)
    },
  )

  describe('結果不明(E 6.5): 再試行を出さず、状態を確認する導線', () => {
    it.each([
      [
        '504 crawler_response_lost',
        api('crawler_response_lost', { status: 504, details: { outcome_unknown: true } }),
      ],
      ['通信断', { kind: 'network' } as ApiError],
      ['タイムアウト', { kind: 'timeout' } as ApiError],
      ['Nginx の HTML の 502', { kind: 'invalid_response', status: 502 } as ApiError],
      ['Nginx の HTML の 504', { kind: 'invalid_response', status: 504 } as ApiError],
    ])('%s', (_name, error) => {
      const failure = crawlStartFailure(describeStart(error), context(FORCE))

      expect(failure).toMatchObject({
        variant: 'warning',
        title: '操作が実行されたか確認できません',
        canRetry: false,
        actions: [
          { kind: 'jobs-of-source', sourceId: 'demo-handbook' },
          { kind: 'source', sourceId: 'demo-handbook' },
        ],
      })
    })
  })

  it('想定外のエラー(crawler_error 502 など): 一般的な文言+診断(code と HTTP ステータス)。再試行を出さない。message は出さない', () => {
    const failure = crawlStartFailure(
      describeStart(api('crawler_error', { status: 502 })),
      context(),
    )

    expect(failure).toMatchObject({
      variant: 'error',
      diagnostic: 'code: crawler_error / HTTP 502',
      canRetry: false,
    })
    expect(JSON.stringify(failure)).not.toContain('fixed message')
  })
})
