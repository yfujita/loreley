import { describe, expect, it } from 'vitest'

import { splitLastGrapheme } from './text'

describe('splitLastGrapheme', () => {
  it.each([
    ['経費精算の手順', '経費精算の手', '順'],
    ['a', '', 'a'],
    ['', '', ''],
    // サロゲートペア、結合文字(か+濁点)、ゼロ幅接合子の絵文字は、途中で分けない。
    ['魚𩸽', '魚', '𩸽'],
    ['が', '', 'が'],
    ['家族👨‍👩‍👧', '家族', '👨‍👩‍👧'],
  ])('%j を分ける', (text, head, last) => {
    expect(splitLastGrapheme(text)).toEqual({ head, last })
  })
})
