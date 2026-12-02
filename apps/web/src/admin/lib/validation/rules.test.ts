import { describe, expect, it } from 'vitest'

import {
  countDescriptionChars,
  matchesTypedConfirmation,
  normalizeDescription,
  validateDescription,
  hasTooManyDigits,
  parseMinDeleteCount,
  parseRatioThreshold,
  parseSourceId,
  parseTtl,
  RULE_MESSAGES,
} from './rules'

describe('parseSourceId(S3 の識別子)', () => {
  it.each(['demo-handbook', 'a', 'A0', '0abc', 'my.source', 'a_b-c.d', 'a'.repeat(256)])(
    '許可: %s',
    (text) => {
      expect(parseSourceId(text)).toEqual({ ok: true, value: text })
    },
  )

  it('空は必須のエラー', () => {
    expect(parseSourceId('')).toEqual({ ok: false, message: RULE_MESSAGES.sourceIdRequired })
  })

  it.each([
    ['先頭が . ', '.abc'],
    ['先頭が - ', '-abc'],
    ['先頭が _', '_abc'],
    ['空白を含む', 'a b'],
    ['前後の空白(除かない)', ' abc'],
    ['日本語', '日本語'],
    ['/ を含む', 'a/b'],
    ['257 文字', 'a'.repeat(257)],
    ['全角英数字', 'ＡＢＣ'],
  ])('形式の違反: %s', (_name, text) => {
    expect(parseSourceId(text)).toEqual({ ok: false, message: RULE_MESSAGES.sourceIdFormat })
  })
})

describe('parseTtl(1 以上の整数・9 桁まで。日・秒モード共通)', () => {
  it.each([
    ['1', 1],
    ['30', 30],
    ['999999999', 999_999_999],
    [' 30 ', 30],
    ['007', 7],
  ])('許可: %j → %d', (text, value) => {
    expect(parseTtl(text)).toEqual({ ok: true, value })
  })

  it('空・空白だけは必須のエラー', () => {
    expect(parseTtl('')).toEqual({ ok: false, message: RULE_MESSAGES.ttlRequired })
    expect(parseTtl('   ')).toEqual({ ok: false, message: RULE_MESSAGES.ttlRequired })
  })

  it.each([
    ['0(1 以上)', '0'],
    ['00', '00'],
    ['負の数', '-1'],
    ['小数', '1.5'],
    ['小数点だけ違う整数', '30.0'],
    ['文字', 'abc'],
    ['全角数字', '３０'],
    ['指数表記', '1e3'],
    ['符号', '+5'],
    ['桁区切り', '1,000'],
  ])('拒否: %s', (_name, text) => {
    expect(parseTtl(text)).toEqual({ ok: false, message: RULE_MESSAGES.ttl })
  })
})

describe('parseRatioThreshold(0 以上 100 未満・小数第 2 位まで)', () => {
  it.each([
    ['0', 0],
    ['20', 20],
    ['12.5', 12.5],
    ['12.34', 12.34],
    ['99.99', 99.99],
    ['0.01', 0.01],
    ['0.0', 0],
    ['099', 99],
    [' 20 ', 20],
  ])('許可: %j → %d', (text, value) => {
    expect(parseRatioThreshold(text)).toEqual({ ok: true, value })
  })

  it('空は必須のエラー', () => {
    expect(parseRatioThreshold('')).toEqual({ ok: false, message: RULE_MESSAGES.ratioRequired })
  })

  it.each([
    ['100(未満)', '100'],
    ['100.00', '100.00'],
    ['100.01', '100.01'],
    ['999', '999'],
    ['負の数', '-1'],
    ['末尾の小数点', '12.'],
    ['先頭の小数点', '.5'],
    ['文字', 'abc'],
    ['4 桁の整数部', '1000'],
    ['指数表記', '1e1'],
    ['パーセント記号つき', '20%'],
  ])('拒否: %s', (_name, text) => {
    expect(parseRatioThreshold(text)).toEqual({ ok: false, message: RULE_MESSAGES.ratio })
  })
})

describe('parseRatioThreshold: 小数第 3 位以下は、原因が分かる専用の文言(範囲の文言にしない)', () => {
  it.each(['20.555', '12.345', '0.001', '99.999', '20.5550', '100.555'])('%s', (text) => {
    expect(parseRatioThreshold(text)).toEqual({ ok: false, message: RULE_MESSAGES.ratioDecimals })
    expect(RULE_MESSAGES.ratioDecimals).toBe('小数は第 2 位までで入力してください')
  })

  it.each(['20.55', '99.99', '0', '20.5', '0.00'])('小数第 2 位まで(%s)は通る', (text) => {
    expect(parseRatioThreshold(text).ok).toBe(true)
  })
})

describe('parseMinDeleteCount(0 以上の整数・9 桁まで)', () => {
  it.each([
    ['0', 0],
    ['10', 10],
    ['999999999', 999_999_999],
  ])('許可: %j → %d', (text, value) => {
    expect(parseMinDeleteCount(text)).toEqual({ ok: true, value })
  })

  it('空は必須のエラー', () => {
    expect(parseMinDeleteCount('')).toEqual({
      ok: false,
      message: RULE_MESSAGES.minDeleteCountRequired,
    })
  })

  it.each(['-1', '1.5', 'abc', '1e2'])('拒否: %s', (text) => {
    expect(parseMinDeleteCount(text)).toEqual({
      ok: false,
      message: RULE_MESSAGES.minDeleteCount,
    })
  })
})

describe('9 桁を超える整数(既存値を含む)は、桁数の超過を明示する専用の文言(FARC-U-13)', () => {
  const message = { ok: false, message: RULE_MESSAGES.integerTooManyDigits }

  it('文言は上限の値を示す', () => {
    expect(RULE_MESSAGES.integerTooManyDigits).toBe('999,999,999 以下の整数で入力してください')
  })

  it.each(['1000000000', '12345678901', ' 1000000000 ', '9'.repeat(30)])(
    'TTL・最小件数: 10 桁以上(%j)',
    (text) => {
      expect(parseTtl(text)).toEqual(message)
      expect(parseMinDeleteCount(text)).toEqual(message)
    },
  )

  it('境界: 9 桁(999,999,999)は通り、10 桁(1,000,000,000)は専用文言', () => {
    expect(parseTtl('999999999').ok).toBe(true)
    expect(parseMinDeleteCount('999999999').ok).toBe(true)
    expect(parseTtl('1000000000')).toEqual(message)
    expect(parseMinDeleteCount('1000000000')).toEqual(message)
  })

  it('先頭の 0 を除いて 9 桁以内なら、桁数の文言にしない(形式の文言のまま)', () => {
    expect(hasTooManyDigits('0000000007')).toBe(false)
    expect(parseTtl('0000000007')).toEqual({ ok: false, message: RULE_MESSAGES.ttl })
  })

  it('整数でないもの(小数・文字・負)は、桁数の文言にしない', () => {
    for (const text of ['1000000000.5', 'abc', '-1000000000']) {
      expect(hasTooManyDigits(text)).toBe(false)
    }
  })
})

describe('9 桁の上限は JavaScript の安全整数に収まる', () => {
  it('最大値 999,999,999 は安全整数', () => {
    expect(Number.isSafeInteger(999_999_999)).toBe(true)
  })
})

describe('matchesTypedConfirmation(要入力確認。DS 4.8)', () => {
  it('前後の空白を無視した完全一致', () => {
    expect(matchesTypedConfirmation('demo-handbook', 'demo-handbook')).toBe(true)
    expect(matchesTypedConfirmation('  demo-handbook \n', 'demo-handbook')).toBe(true)
  })

  it('大文字小文字を区別する', () => {
    expect(matchesTypedConfirmation('Demo-Handbook', 'demo-handbook')).toBe(false)
  })

  it('途中の空白・前方一致・空は一致しない', () => {
    expect(matchesTypedConfirmation('demo handbook', 'demo-handbook')).toBe(false)
    expect(matchesTypedConfirmation('demo', 'demo-handbook')).toBe(false)
    expect(matchesTypedConfirmation('', 'demo-handbook')).toBe(false)
    expect(matchesTypedConfirmation('demo-handbook-2', 'demo-handbook')).toBe(false)
  })
})

describe('説明(任意・1,000 文字まで。前後の空白を除いたコードポイント数)', () => {
  it('文字数: 前後の空白(全角・改行を含む)を除いて数える。中の改行は 1 文字', () => {
    expect(countDescriptionChars('')).toBe(0)
    expect(countDescriptionChars(' \u3000\n 社内規程 \n')).toBe(4)
    expect(countDescriptionChars('a\nb')).toBe(3)
  })

  it('文字数: 絵文字などのサロゲートペアは 1 文字(UTF-16 の長さで数えない)', () => {
    expect(countDescriptionChars('😀')).toBe(1)
    expect(countDescriptionChars('😀'.repeat(1000))).toBe(1000)
  })

  it('1,000 文字ちょうどは通り、1,001 文字は「現在 n 文字」つきのエラー', () => {
    expect(validateDescription('あ'.repeat(1000))).toBeNull()
    expect(validateDescription('😀'.repeat(1000))).toBeNull()
    expect(validateDescription('あ'.repeat(1001))).toBe(
      '1,000 文字以内で入力してください(現在 1,001 文字)',
    )
  })

  it('前後の空白は数えない(空白を足して上限を超えてもエラーにしない)。空・空白だけもエラーにしない', () => {
    expect(validateDescription(` ${'あ'.repeat(1000)} \n`)).toBeNull()
    expect(validateDescription('')).toBeNull()
    expect(validateDescription('   \n  ')).toBeNull()
  })

  it('サーバーの range の文言は「現在 n 文字」を付けない', () => {
    expect(RULE_MESSAGES.descriptionRange).toBe('1,000 文字以内で入力してください')
  })

  it('保存される形: 前後の空白を除き、中の改行は保つ。空・空白だけは null(未設定)', () => {
    expect(normalizeDescription('  行 1\n\n行 3 \n')).toBe('行 1\n\n行 3')
    expect(normalizeDescription('')).toBeNull()
    expect(normalizeDescription(' \u3000\n ')).toBeNull()
  })
})
