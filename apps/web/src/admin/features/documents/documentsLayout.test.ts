import { describe, expect, it } from 'vitest'

import { documentsLayoutOf } from './documentsLayout'

describe('documentsLayoutOf(documents 10 章)', () => {
  it('840px 未満(mobile)は積む。lg 以上は全列。その間は省略', () => {
    expect(documentsLayoutOf({ mobile: true, lgAndUp: false })).toBe('stacked')
    expect(documentsLayoutOf({ mobile: false, lgAndUp: false })).toBe('compact')
    expect(documentsLayoutOf({ mobile: false, lgAndUp: true })).toBe('full')
  })

  it('mobile を優先する(通常は lgAndUp と同時に true にならない)', () => {
    expect(documentsLayoutOf({ mobile: true, lgAndUp: true })).toBe('stacked')
  })
})
