import { describe, expect, it } from 'vitest'

import { describeError } from '@/admin/api'

import { sourceDeleteFailure } from './refusal'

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

    expect(failure.title).toBe('削除を受け付けられませんでした: メンテナンス中です')
    expect(failure.paragraphs[0]?.text).toContain('削除を受け付けられません')
  })

  it('結果不明は「データソースの削除」が受け付けられたか分からない旨(再試行を出さない)', () => {
    const description = describeError({ kind: 'timeout' }, { operation: 'startSourceDelete' })

    const failure = sourceDeleteFailure(description, { sourceId: 'demo-old-share' })

    expect(failure.canRetry).toBe(false)
    expect(failure.paragraphs[0]?.text).toContain('データソースの削除')
  })
})
