import { describe, expect, it } from 'vitest'

import { MAX_KEYWORD_LENGTH, normalizeKeyword } from './keyword'

// SFE 5.9 の集合(29 文字)。API の Python の `str.isspace()` と一致することを実測した文字。
const API_WHITESPACE_CODE_POINTS = [
  0x0009, 0x000a, 0x000b, 0x000c, 0x000d, 0x001c, 0x001d, 0x001e, 0x001f, 0x0020, 0x0085, 0x00a0,
  0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200a,
  0x2028, 0x2029, 0x202f, 0x205f, 0x3000,
]

const toHex = (codePoint: number) => `U+${codePoint.toString(16).toUpperCase().padStart(4, '0')}`

describe('normalizeKeyword: 前後の空白(SFE 5.9)', () => {
  it.each(API_WHITESPACE_CODE_POINTS.map((codePoint) => [toHex(codePoint), codePoint]))(
    '%s は前後から除き、途中では残す',
    (_, codePoint) => {
      const space = String.fromCodePoint(codePoint)

      expect(normalizeKeyword(`${space}${space}経費${space}`).text).toBe('経費')
      expect(normalizeKeyword(`a${space}b`).text).toBe(`a${space}b`.normalize('NFC'))
      expect(normalizeKeyword(space).text).toBe('')
    },
  )

  it('集合は、全コードポイントのうち 29 文字だけ(ほかの文字はキーワードになる)', () => {
    const trimmed: number[] = []
    for (let codePoint = 0; codePoint <= 0xffff; codePoint += 1) {
      if (normalizeKeyword(String.fromCodePoint(codePoint)).text === '') trimmed.push(codePoint)
    }

    expect(trimmed).toEqual(API_WHITESPACE_CODE_POINTS)
  })

  it.each([
    ['U+FEFF(JavaScript の trim は除くが API は除かない)', '\uFEFF'],
    ['U+200B(ゼロ幅空白)', '\u200B'],
    ['U+180E', '\u180E'],
  ])('%s は空白ではない', (_, char) => {
    expect(normalizeKeyword(`${char}a${char}`).text).toBe(`${char}a${char}`)
  })

  it('空・空白だけはキーワードなし', () => {
    for (const raw of ['', '   ', '\u3000\n\u0085']) {
      expect(normalizeKeyword(raw)).toEqual({ text: '', numCodePoints: 0, isTooLong: false })
    }
  })

  it('長い空白の並びが途中にあっても、そのまま残す', () => {
    const inner = `a${' '.repeat(100_000)}b`

    expect(normalizeKeyword(` ${inner} `).text).toBe(inner)
  })
})

describe('normalizeKeyword: NFC', () => {
  it('結合文字を合成する(NFKC にはしない)', () => {
    expect(normalizeKeyword('か\u3099').text).toBe('が')
    expect(normalizeKeyword('ｶﾞＡ①').text).toBe('ｶﾞＡ①')
  })
})

describe('normalizeKeyword: 長さ(コードポイント)', () => {
  it('256 は通り、257 は長すぎる', () => {
    expect(MAX_KEYWORD_LENGTH).toBe(256)
    expect(normalizeKeyword('a'.repeat(256))).toMatchObject({
      numCodePoints: 256,
      isTooLong: false,
    })
    expect(normalizeKeyword('a'.repeat(257))).toMatchObject({
      text: 'a'.repeat(257),
      numCodePoints: 257,
      isTooLong: true,
    })
  })

  it('サロゲートペアは 1 文字に数える', () => {
    expect(normalizeKeyword('😀'.repeat(256))).toMatchObject({
      numCodePoints: 256,
      isTooLong: false,
    })
    expect(normalizeKeyword('😀'.repeat(257)).isTooLong).toBe(true)
  })

  it('前後の空白を除き、NFC にした後で数える', () => {
    expect(normalizeKeyword(`  ${'a'.repeat(256)}\u3000`).isTooLong).toBe(false)
    expect(normalizeKeyword('か\u3099'.repeat(256))).toMatchObject({
      numCodePoints: 256,
      isTooLong: false,
    })
  })
})
