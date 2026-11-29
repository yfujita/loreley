import { describe, expect, it } from 'vitest'

import { executeLabelFor, isRefusedFailure, type OperationFailure } from './operationFailure'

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
