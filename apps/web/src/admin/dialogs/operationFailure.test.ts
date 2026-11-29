import { describe, expect, it } from 'vitest'

import {
  executeLabelFor,
  isRefusedFailure,
  stateChangedFailure,
  stateUnverifiedFailure,
  type OperationFailure,
} from './operationFailure'

function failureOf(canRetry: boolean): OperationFailure {
  return {
    variant: 'error',
    title: '失敗',
    paragraphs: [],
    existingJob: null,
    actions: [],
    diagnostic: null,
    canRetry,
  }
}

describe('isRefusedFailure(拒否 = 再試行できない失敗)', () => {
  it('失敗がないときは拒否ではない', () => {
    expect(isRefusedFailure(null)).toBe(false)
  })

  it('再試行できる失敗(一時的な障害)は拒否ではない。再試行できない失敗は拒否', () => {
    expect(isRefusedFailure(failureOf(true))).toBe(false)
    expect(isRefusedFailure(failureOf(false))).toBe(true)
  })
})

describe('executeLabelFor', () => {
  it('再試行できる失敗のときだけ「再試行」。初回・拒否では通常の文言', () => {
    expect(executeLabelFor(null, '取消を要求')).toBe('取消を要求')
    expect(executeLabelFor(failureOf(false), '取消を要求')).toBe('取消を要求')
    expect(executeLabelFor(failureOf(true), '取消を要求')).toBe('再試行')
  })
})

describe('実行直前の再確認の表示(送らなかったことを伝える)', () => {
  it('状態が変わっていた: 理由と「何も送っていない」旨。再試行できない(閉じるだけ)。次の行動を付けられる', () => {
    const failure = stateChangedFailure(
      { headline: '再実行できませんでした', reason: '新しいジョブがあります。' },
      [{ kind: 'source', sourceId: 'demo', label: 'データソースの詳細で確認' }],
    )

    expect(failure.title).toBe('再実行できませんでした: 状態が変わっています')
    expect(failure.paragraphs.map((p) => p.text)).toEqual([
      '新しいジョブがあります。',
      '実行前に最新の状態を確認したため、何も送っていません。',
    ])
    expect(failure.actions).toHaveLength(1)
    expect(isRefusedFailure(failure)).toBe(true)
  })

  it('状態を確認できなかった: 何も送っていない旨。再試行できる(「再試行」)', () => {
    const failure = stateUnverifiedFailure({ headline: '再実行できませんでした' })

    expect(failure.title).toBe('再実行できませんでした: 最新の状態を確認できません')
    expect(failure.paragraphs[0]?.text).toContain('何も送っていません')
    expect(isRefusedFailure(failure)).toBe(false)
    expect(executeLabelFor(failure, '同じ指定で再実行')).toBe('再試行')
  })
})
