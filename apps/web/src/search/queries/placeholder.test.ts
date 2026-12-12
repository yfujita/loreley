import { describe, expect, it } from 'vitest'

import { keepPreviousWithinSameSearch, type SearchDocumentsKey } from './placeholder'

const key = (q?: string, sourceIds?: string[]): SearchDocumentsKey => [
  { query: { q, source_ids: sourceIds } },
]

const PREVIOUS_DATA = { total: 25 }

describe('keepPreviousWithinSameSearch(SFE 5.7)', () => {
  it('q と source_ids が同じ(ページだけの違い)なら、前のデータを返す', () => {
    const placeholder = keepPreviousWithinSameSearch<typeof PREVIOUS_DATA>(key('経費', ['a', 'b']))

    const result = placeholder(PREVIOUS_DATA, {
      queryKey: key('経費', ['a', 'b']),
      state: { status: 'success' },
    })

    expect(result).toBe(PREVIOUS_DATA)
  })

  it.each<[string, SearchDocumentsKey]>([
    ['キーワードが違う', key('出張', ['a'])],
    ['キーワードがない', key(undefined, ['a'])],
    ['データソースが違う', key('経費', ['b'])],
    ['データソースが増えた', key('経費', ['a', 'b'])],
    ['データソースがない', key('経費')],
  ])('前の条件の%sなら、返さない', (_name, previousKey) => {
    const placeholder = keepPreviousWithinSameSearch<typeof PREVIOUS_DATA>(key('経費', ['a']))

    const result = placeholder(PREVIOUS_DATA, {
      queryKey: previousKey,
      state: { status: 'success' },
    })

    expect(result).toBeUndefined()
  })

  it('前の取得が失敗していたら、保っている古いデータを返さない', () => {
    const placeholder = keepPreviousWithinSameSearch<typeof PREVIOUS_DATA>(key('経費'))

    const result = placeholder(PREVIOUS_DATA, {
      queryKey: key('経費'),
      state: { status: 'error' },
    })

    expect(result).toBeUndefined()
  })

  it('前の取得がなければ、返さない', () => {
    const placeholder = keepPreviousWithinSameSearch<typeof PREVIOUS_DATA>(key('経費'))

    expect(placeholder(undefined, undefined)).toBeUndefined()
  })
})
