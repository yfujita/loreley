import { describe, expect, it } from 'vitest'

import { searchTitle } from './title'

describe('searchTitle(document.title の 3 つの形)', () => {
  it('未入力', () => {
    expect(searchTitle({ keyword: '', sourceIds: [] })).toBe('文書を検索 - Loreley')
  })

  it('キーワードあり(データソースの選択の有無によらない)', () => {
    expect(searchTitle({ keyword: '経費 精算', sourceIds: [] })).toBe(
      '経費 精算 の検索結果 - Loreley',
    )
    expect(searchTitle({ keyword: '経費', sourceIds: ['a'] })).toBe('経費 の検索結果 - Loreley')
  })

  it('キーワードなしでデータソースあり', () => {
    expect(searchTitle({ keyword: '', sourceIds: ['a'] })).toBe(
      '選んだデータソースの文書 - Loreley',
    )
  })
})
