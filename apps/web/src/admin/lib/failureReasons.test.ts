import { describe, expect, it } from 'vitest'

import { failureReasonHeadline } from './failureReasons'

describe('failureReasonHeadline(jobs 2.5)', () => {
  it('既知のコードは日本語の見出し', () => {
    expect(failureReasonHeadline('enumeration_failed')).toBe('取得元の文書を列挙できませんでした')
    expect(failureReasonHeadline('lock_released')).toContain('ロックの解放')
  })

  it('未知のコードは「失敗しました(コード)」。プロトタイプのキーも未知として扱う', () => {
    expect(failureReasonHeadline('brand_new_reason')).toBe('失敗しました(brand_new_reason)')
    expect(failureReasonHeadline('constructor')).toBe('失敗しました(constructor)')
  })

  it.each([null, undefined, ''])('読めない(%j)ときは null', (code) => {
    expect(failureReasonHeadline(code)).toBeNull()
  })
})
