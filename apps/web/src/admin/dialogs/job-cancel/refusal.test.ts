import { describe, expect, it } from 'vitest'

import { describeError } from '@/admin/api'
import type { ApiError } from '@/shared/api/apiError'

import { alreadyFinishedNotice, jobCancelFailure } from './refusal'

function cancel(error: ApiError) {
  return jobCancelFailure(describeError(error, { operation: 'cancelJob' }), {
    sourceId: 'demo-handbook',
  })
}
const api = (status: number, code: string, retryable = false): ApiError => ({
  kind: 'api',
  status,
  code,
  retryable,
  outcomeUnknown: false,
})

describe('alreadyFinishedNotice(409 job_already_finished を成功として伝える。AF-P-2)', () => {
  it('終端の状態(日本語)を添える', () => {
    expect(alreadyFinishedNotice('succeeded')).toBe('ジョブはすでに終了しています(状態: 成功)')
    expect(alreadyFinishedNotice('failed')).toBe('ジョブはすでに終了しています(状態: 失敗)')
    expect(alreadyFinishedNotice('cancelled')).toBe('ジョブはすでに終了しています(状態: 取消)')
  })

  it('状態が読めない・未知の値は、状態を書かない(生の文字列を出さない)', () => {
    expect(alreadyFinishedNotice(null)).toBe('ジョブはすでに終了しています')
    expect(alreadyFinishedNotice('paused')).toBe('ジョブはすでに終了しています')
    expect(alreadyFinishedNotice('constructor')).toBe('ジョブはすでに終了しています')
  })
})

describe('jobCancelFailure(DLG-3 の拒否・失敗)', () => {
  it('404 job_not_found: ジョブが見つからない。一覧を更新する導線。再試行は出さない', () => {
    const failure = cancel(api(404, 'job_not_found'))

    expect(failure).toMatchObject({
      variant: 'error',
      title: '取消を要求できませんでした: ジョブが見つかりません',
      actions: [{ kind: 'reload', label: '一覧を更新' }],
      canRetry: false,
    })
  })

  it('409 job_not_cancellable: 状態が変わった。一覧を更新する導線。再試行は出さない', () => {
    const failure = cancel(api(409, 'job_not_cancellable'))

    expect(failure).toMatchObject({
      title: '取消を要求できませんでした: 取消できない状態です',
      actions: [{ kind: 'reload', label: '一覧を更新' }],
      canRetry: false,
    })
  })

  it('結果不明(通信断): 再試行を出さず、状態を確認する導線。取消の文言', () => {
    const failure = cancel({ kind: 'timeout' })

    expect(failure.title).toBe('操作が実行されたか確認できません')
    expect(failure.canRetry).toBe(false)
    expect(failure.paragraphs[0]?.text).toContain('ジョブの取消')
    expect(failure.actions.map((action) => action.kind)).toEqual(['jobs-of-source', 'source'])
  })

  it('結果不明のとき、HTTP の code が job_not_found でも専用の文言にしない(実行されたか分からない)', () => {
    const failure = jobCancelFailure(
      {
        ...describeError(api(404, 'job_not_found'), { operation: 'cancelJob' }),
        outcomeUnknown: true,
      },
      { sourceId: 'demo-handbook' },
    )

    expect(failure.title).toBe('操作が実行されたか確認できません')
  })

  it('503 crawler_unavailable(retryable): 再試行できる', () => {
    const failure = cancel(api(503, 'crawler_unavailable', true))

    expect(failure.title).toContain('取消を要求できませんでした')
    expect(failure.canRetry).toBe(true)
  })

  it('メンテナンス中・想定外: 共通の組み立て(想定外は診断 code を添える)', () => {
    expect(cancel(api(409, 'maintenance_enabled')).title).toBe(
      '取消を要求できませんでした: メンテナンス中です',
    )
    expect(cancel(api(500, 'internal_error')).diagnostic).toBe('code: internal_error / HTTP 500')
  })
})
