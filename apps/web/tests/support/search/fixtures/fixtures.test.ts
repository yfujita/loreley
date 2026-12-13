// フィクスチャの名前とコメントが主張する状態のうち、画面側のテストでは検出しにくいものだけを確認する
// (Admin の tests/support/admin/fixtures/fixtures.test.ts と同じ考え方)。
// 応答の形の表との整合は src/search/api/responseShapes.test.ts が確かめる(SR-2: ここから表は import できない)。
import { describe, expect, it } from 'vitest'

import { toLinkHref } from '../../../../src/search/lib/externalLink'
import { documentContent } from './documentContent'
import { searchResults } from './searchResults'
import { sources } from './sources'

describe('searchResults', () => {
  it('mixed: リンクになる行は先頭の 1 件だけで、抽出失敗の行に関連箇所・要約がない', () => {
    const { items, total } = searchResults.mixed()

    expect(total).toBe(items.length)
    expect(items.map((item) => toLinkHref(item.url))).toEqual([
      'https://wiki.example.com/pages/1001',
      null,
      null,
      null,
    ])
    expect(items.filter((item) => item.index_status === 'extract_failed')).toEqual([
      expect.objectContaining({ digest: [], summary: null }),
    ])
  })
})

describe('documentContent', () => {
  it('firstPage と lastPage は、切れ目なくつながり、全体の長さになる', () => {
    const first = documentContent.firstPage()
    const last = documentContent.lastPage()

    expect(first.next_offset).toBe(last.offset)
    expect(last.offset + last.length).toBe(last.total_length)
    expect([...(first.content + last.content)]).toHaveLength(last.total_length)
  })
})

describe('sources', () => {
  it('list: source_id の昇順(S 5.2)', () => {
    const ids = sources.list().items.map((item) => item.source_id)

    expect(ids).toEqual([...ids].sort())
  })
})
