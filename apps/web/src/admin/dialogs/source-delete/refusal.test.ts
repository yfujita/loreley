import { describe, expect, it } from 'vitest'

import { describeError } from '@/admin/api'

import { deleteRerunFailure, sourceDeleteFailure } from './refusal'

describe('sourceDeleteFailure(DLG-2・削除の再実行の拒否)', () => {
  it('見出しの動詞は「削除を受け付けられませんでした」。メンテナンス中の説明は削除の文言', () => {
    const description = describeError(
      {
        kind: 'api',
        status: 409,
        code: 'maintenance_enabled',
        retryable: false,
        outcomeUnknown: false,
      },
      { operation: 'startSourceDelete' },
    )

    const failure = sourceDeleteFailure(description, { sourceId: 'demo-old-share' })

    expect(failure.title).toContain('メンテナンス中です')
    expect(failure.paragraphs[0]?.text).toContain('削除を受け付けられません')
  })

  it('結果不明は「データソースの削除」が受け付けられたか分からない旨(再試行を出さない)', () => {
    const description = describeError({ kind: 'timeout' }, { operation: 'startSourceDelete' })

    const failure = sourceDeleteFailure(description, { sourceId: 'demo-old-share' })

    expect(failure.canRetry).toBe(false)
    expect(failure.paragraphs[0]?.text).toContain('データソースの削除')
  })
})

describe('deleteRerunFailure(削除の再実行)', () => {
  const describeWrite = (status: number, code: string, retryable = false) =>
    describeError(
      { kind: 'api', status, code, retryable, outcomeUnknown: false },
      { operation: 'startSourceDelete' },
    )

  it('409 delete_rerun_not_allowed: 状態が変わった旨・削除は実行されていない旨・再読み込みだけ。再試行を出さない', () => {
    const failure = deleteRerunFailure(describeWrite(409, 'delete_rerun_not_allowed'), {
      sourceId: 'demo-old-share',
    })

    expect(failure.variant).toBe('error')
    expect(failure.title).toBe('削除を受け付けられませんでした: 状態が変わっています')
    expect(failure.paragraphs.map((paragraph) => paragraph.text)).toEqual([
      'データソースの状態が変わったため、この削除ジョブは再実行できません。再読み込みして、最新の状態を確認してください。',
      '削除は実行されていません。',
    ])
    expect(failure.actions).toEqual([{ kind: 'reload', label: '再読み込み' }])
    expect(failure.canRetry).toBe(false)
    expect(failure.diagnostic).toBeNull()
  })

  it('DLG-2 と同じ失敗(メンテナンス中・503 unavailable)は、sourceDeleteFailure と同じ表示', () => {
    for (const description of [
      describeWrite(409, 'maintenance_enabled'),
      describeWrite(503, 'unavailable', true),
    ]) {
      expect(deleteRerunFailure(description, { sourceId: 'demo-old-share' })).toEqual(
        sourceDeleteFailure(description, { sourceId: 'demo-old-share' }),
      )
    }
  })

  it('DLG-2(sourceDeleteFailure)は delete_rerun_not_allowed を特別扱いしない(rerun_of を送らないので起きない)', () => {
    const failure = sourceDeleteFailure(describeWrite(409, 'delete_rerun_not_allowed'), {
      sourceId: 'demo-old-share',
    })

    expect(failure.title).not.toContain('状態が変わっています')
  })
})
