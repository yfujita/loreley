import { describe, expect, it } from 'vitest'

import { MAX_SOURCE_IDS } from '@/shared/lib/sourceFilter'

import {
  isSearchTarget,
  readConditions,
  toSearchApiQuery,
  toUrlQuery,
  viewOf,
  type SearchConditions,
  type UrlQuery,
} from './searchParams'

const NO_CONDITIONS: SearchConditions = {
  keyword: '',
  isKeywordTooLong: false,
  sourceIds: [],
  page: 1,
}

const conditionsOf = (overrides: Partial<SearchConditions>): SearchConditions => ({
  ...NO_CONDITIONS,
  ...overrides,
})

/** `s00`・`s01`…(昇順に並ぶ ID)。 */
const sourceIdsOfCount = (count: number) =>
  Array.from({ length: count }, (_, i) => `s${String(i).padStart(2, '0')}`)

describe('readConditions: q', () => {
  it('前後の空白を除き NFC にする。正規化で変われば URL を置き換える', () => {
    const result = readConditions({ q: '\u3000か\u3099\u3000' })

    expect(result.conditions.keyword).toBe('が')
    expect(result.canonicalQuery).toEqual({ q: 'が' })
    expect(result.isCanonical).toBe(false)
  })

  it('配列は最初の値。値のない `?q` はキーワードなし', () => {
    expect(readConditions({ q: ['経費', '旅費'] }).conditions.keyword).toBe('経費')
    expect(readConditions({ q: null }).conditions.keyword).toBe('')
    expect(readConditions({ q: [null, '旅費'] }).conditions.keyword).toBe('')
  })

  it.each([{ q: '' }, { q: '  ' }, { q: null }])('空の q は URL から省く: %j', (query) => {
    const result = readConditions(query)

    expect(result.canonicalQuery).toEqual({})
    expect(result.isCanonical).toBe(false)
  })

  it('長すぎるキーワードは印を付け、URL から消さない', () => {
    const keyword = 'a'.repeat(101)
    const result = readConditions({ q: keyword })

    expect(result.conditions).toEqual(conditionsOf({ keyword, isKeywordTooLong: true }))
    expect(result.canonicalQuery).toEqual({ q: keyword })
    expect(result.isCanonical).toBe(true)
  })
})

describe('readConditions: source', () => {
  it.each([
    'a',
    'A1',
    'demo-handbook',
    'v1.2_rc',
    `a${'b'.repeat(255)}`, // 256 文字
  ])('形式に合う ID は使う: %s', (id) => {
    expect(readConditions({ source: id }).conditions.sourceIds).toEqual([id])
  })

  it.each([
    '',
    '-a',
    '.a',
    '_a',
    'a b',
    'a/b',
    'a\n',
    'データ',
    `a${'b'.repeat(256)}`, // 257 文字
  ])('形式に合わない ID は黙って除き、URL を置き換える: %j', (id) => {
    const result = readConditions({ source: [id, 'ok'] })

    expect(result.conditions.sourceIds).toEqual(['ok'])
    expect(result.canonicalQuery).toEqual({ source: ['ok'] })
    expect(result.isCanonical).toBe(false)
    expect(result.isSourceLimitExceeded).toBe(false)
  })

  it('値のない指定は除く', () => {
    expect(readConditions({ source: null }).conditions.sourceIds).toEqual([])
    expect(readConditions({ source: [null, 'a'] }).conditions.sourceIds).toEqual(['a'])
  })

  it('重複を除き、昇順(大文字が先)にする', () => {
    const result = readConditions({ source: ['b', 'a', 'b', 'B'] })

    expect(result.conditions.sourceIds).toEqual(['B', 'a', 'b'])
    expect(result.canonicalQuery).toEqual({ source: ['B', 'a', 'b'] })
    expect(result.isCanonical).toBe(false)
  })

  it('50 件はそのまま使い、案内しない', () => {
    const ids = sourceIdsOfCount(MAX_SOURCE_IDS)
    const result = readConditions({ source: ids })

    expect(MAX_SOURCE_IDS).toBe(50)
    expect(result.conditions.sourceIds).toEqual(ids)
    expect(result.isSourceLimitExceeded).toBe(false)
    expect(result.isCanonical).toBe(true)
  })

  it('51 件以上は、指定の順の先頭 50 件を昇順にして案内する', () => {
    // 降順で指定するので、並べ替えてから切ると s00 が残ってしまう。
    const ids = sourceIdsOfCount(51).reverse()
    const result = readConditions({ source: ids })

    expect(result.conditions.sourceIds).toEqual(sourceIdsOfCount(51).slice(1))
    expect(result.isSourceLimitExceeded).toBe(true)
    expect(result.isCanonical).toBe(false)
  })

  it.each([
    ['末尾', (ids: string[]) => [...ids, 's00', '-bad']],
    // 除く前に先頭 50 件で切ると、末尾の ID が落ちる。
    ['先頭', (ids: string[]) => ['s00', '-bad', ...ids]],
  ])('50 件の数え方は、形式違いと重複を除いた後(%sにある)', (_name, addExtras) => {
    const ids = sourceIdsOfCount(MAX_SOURCE_IDS)
    const result = readConditions({ source: addExtras(ids) })

    expect(result.conditions.sourceIds).toEqual(ids)
    expect(result.isSourceLimitExceeded).toBe(false)
  })
})

describe('readConditions: page', () => {
  it.each([
    ['2', 2],
    ['1000', 1000],
  ])('%s は %i ページ目', (page, expected) => {
    const result = readConditions({ page })

    expect(result.conditions.page).toBe(expected)
    expect(result.isCanonical).toBe(true)
  })

  it.each(['1', '0', '-1', '1001', '1.5', '1e2', '02', ' 2', 'abc', '', '99999999999999999999'])(
    '%j は 1 ページ目で、URL から省く',
    (page) => {
      const result = readConditions({ page })

      expect(result.conditions.page).toBe(1)
      expect(result.canonicalQuery).toEqual({})
      expect(result.isCanonical).toBe(false)
    },
  )

  it('配列は最初の値', () => {
    expect(readConditions({ page: ['3', '4'] }).conditions.page).toBe(3)
  })
})

describe('readConditions: 正規の形', () => {
  it('条件なしの URL は正規の形', () => {
    expect(readConditions({})).toEqual({
      conditions: NO_CONDITIONS,
      canonicalQuery: {},
      isCanonical: true,
      isSourceLimitExceeded: false,
    })
  })

  it.each<UrlQuery>([
    { q: '経費', source: ['a', 'b'], page: '2' },
    { page: '2', source: ['a', 'b'], q: '経費' }, // キーの順は問わない
    { q: '経費', source: 'a' }, // 1 件の source は文字列で届く
    { q: '経費', source: undefined },
  ])('正規の形なら置き換えない: %j', (query) => {
    expect(readConditions(query).isCanonical).toBe(true)
  })

  it.each<UrlQuery>([
    { q: '経費', utm: 'x' }, // 未知のパラメータは捨てる
    { q: ['経費'], page: ['2', '3'] },
    { source: ['b', 'a'] },
  ])('正規の形と違えば置き換える: %j', (query) => {
    expect(readConditions(query).isCanonical).toBe(false)
  })

  it('正規の形を読み直すと、同じ条件で正規の形になる', () => {
    const first = readConditions({ q: ' 経費 ', source: ['b', 'a', 'a'], page: '3', x: '1' })
    const second = readConditions(first.canonicalQuery)

    expect(second.conditions).toEqual(first.conditions)
    expect(second.isCanonical).toBe(true)
  })
})

describe('toUrlQuery', () => {
  it('省略する値は項目ごと持たず、source は重複を除いた昇順', () => {
    expect(toUrlQuery({ keyword: '', sourceIds: [], page: 1 })).toEqual({})
    expect(toUrlQuery({ keyword: '経費', sourceIds: ['b', 'a', 'b'], page: 2 })).toStrictEqual({
      q: '経費',
      source: ['a', 'b'],
      page: '2',
    })
  })
})

describe('viewOf', () => {
  it.each([
    ['条件なし', {}, 'idle'],
    ['キーワードだけ', { q: '経費' }, 'results'],
    ['データソースだけ', { source: 'a' }, 'results'],
    ['長すぎるキーワード', { q: 'a'.repeat(101) }, 'results'],
    ['形式違いの source だけ', { source: ['-a', 'a b'] }, 'idle'],
    ['空白だけの q', { q: '  ' }, 'idle'],
    ['page だけ', { page: '3' }, 'idle'],
  ])('%s', (_, query, expected) => {
    expect(viewOf(readConditions(query).conditions)).toBe(expected)
  })
})

describe('isSearchTarget', () => {
  it('キーワードかデータソースがあり、長すぎないときだけ検索する', () => {
    expect(isSearchTarget(NO_CONDITIONS)).toBe(false)
    expect(isSearchTarget(conditionsOf({ keyword: '経費' }))).toBe(true)
    expect(isSearchTarget(conditionsOf({ sourceIds: ['a'] }))).toBe(true)
    const tooLong = conditionsOf({ keyword: 'a', isKeywordTooLong: true, sourceIds: ['a'] })
    expect(isSearchTarget(tooLong)).toBe(false)
  })
})

describe('toSearchApiQuery(SEP-01 の query)', () => {
  it('q と source_ids がないときは項目ごと送らない', () => {
    expect(toSearchApiQuery(NO_CONDITIONS)).toStrictEqual({ limit: 10, offset: 0 })
  })

  it('limit は 10、offset は (page − 1) × 10', () => {
    const conditions = conditionsOf({ keyword: '経費', sourceIds: ['a', 'b'], page: 3 })

    expect(toSearchApiQuery(conditions)).toStrictEqual({
      q: '経費',
      source_ids: ['a', 'b'],
      limit: 10,
      offset: 20,
    })
  })
})
