import { describe, expect, it } from 'vitest'

import { documentTabByApiTab } from './documentTabs'
import {
  documentsParams,
  fromAdminSort,
  toAdminSort,
  toDocumentsQuery,
  type DocumentsPageParams,
} from './documentsParams'

const SKIPPED = documentTabByApiTab('skipped')
const OVERSIZE = documentTabByApiTab('oversize')

describe('documentsParams.parse(URL → 条件。documents 1 章・E 5.6)', () => {
  it('URL なしは既定値(未選択・スキップ・1 ページ目・25 件・指定なし)', () => {
    expect(documentsParams.parse({})).toEqual({
      sourceId: null,
      tab: 'skipped',
      page: 1,
      itemsPerPage: 25,
      sort: null,
    })
  })

  it('source・tab(kebab)・page・size・sort を読む。tab は API の値(snake)にする', () => {
    expect(
      documentsParams.parse({
        source: 'demo-handbook',
        tab: 'extract-failed',
        page: '3',
        size: '50',
        sort: 'last_seen_at',
      }),
    ).toEqual({
      sourceId: 'demo-handbook',
      tab: 'extract_failed',
      page: 3,
      itemsPerPage: 50,
      sort: 'last_seen_at',
    })
    expect(documentsParams.parse({ tab: 'summary-pending' }).tab).toBe('summary_pending')
    expect(documentsParams.parse({ tab: 'oversize' }).tab).toBe('oversize')
  })

  it('tab は kebab の id だけ。snake・未知の値は既定のタブ', () => {
    for (const tab of ['extract_failed', 'summary_pending', 'all', '', 'constructor']) {
      expect(documentsParams.parse({ tab }).tab).toBe('skipped')
    }
  })

  it('source が空文字なら未選択', () => {
    expect(documentsParams.parse({ source: '' }).sourceId).toBeNull()
  })

  it('不正な page(0・負・小数・数字以外)は 1。不正な size は 25。page × size が 10,000 を超える page は 1', () => {
    for (const page of ['0', '-1', '1.5', 'abc', '']) {
      expect(documentsParams.parse({ page }).page).toBe(1)
    }
    expect(documentsParams.parse({ size: '10' }).itemsPerPage).toBe(25)
    expect(documentsParams.parse({ page: '400' }).page).toBe(400)
    expect(documentsParams.parse({ page: '401' }).page).toBe(1)
  })

  it('sort は、そのタブの並べ替えできる列(昇順)だけ。降順(-列)・別のタブの列・未知の値は指定なし', () => {
    expect(documentsParams.parse({ sort: 'last_skipped_at' }).sort).toBe('last_skipped_at')
    expect(documentsParams.parse({ tab: 'oversize', sort: 'last_detected_at' }).sort).toBe(
      'last_detected_at',
    )
    // 既定(降順)・別のタブの列・未知
    expect(documentsParams.parse({ sort: '-last_skipped_at' }).sort).toBeNull()
    expect(documentsParams.parse({ tab: 'oversize', sort: 'last_skipped_at' }).sort).toBeNull()
    expect(documentsParams.parse({ sort: 'external_id' }).sort).toBeNull()
  })

  it('同じキーの繰り返し(配列)は先頭を使う', () => {
    expect(documentsParams.parse({ source: ['a', 'b'] }).sourceId).toBe('a')
  })
})

describe('documentsParams.serialize(条件 → URL。既定値は省略)', () => {
  const base: DocumentsPageParams = {
    sourceId: 'demo-handbook',
    tab: 'skipped',
    page: 1,
    itemsPerPage: 25,
    sort: null,
  }

  it('既定値は省略する(source だけ残る)。スキップのタブは tab を出さない', () => {
    expect(documentsParams.serialize({ ...base, tab: 'skipped' })).toEqual({
      source: 'demo-handbook',
    })
  })

  it('tab は kebab の id で出す(API の snake を URL に出さない)', () => {
    expect(documentsParams.serialize({ ...base, tab: 'extract_failed' })).toEqual({
      source: 'demo-handbook',
      tab: 'extract-failed',
    })
    expect(documentsParams.serialize({ ...base, tab: 'summary_pending' })).toEqual({
      source: 'demo-handbook',
      tab: 'summary-pending',
    })
  })

  it('既定と違う page・size・sort を出す。未選択なら source を出さない', () => {
    expect(
      documentsParams.serialize({
        sourceId: null,
        tab: 'oversize',
        page: 2,
        itemsPerPage: 100,
        sort: 'last_detected_at',
      }),
    ).toEqual({ tab: 'oversize', page: '2', size: '100', sort: 'last_detected_at' })
  })

  it('parse と serialize は往復で同じ条件に戻る(全タブ)', () => {
    for (const apiTab of ['skipped', 'extract_failed', 'oversize', 'summary_pending'] as const) {
      const sortKey = documentTabByApiTab(apiTab).sortKey
      const params = {
        sourceId: 'demo-handbook',
        tab: apiTab,
        page: 4,
        itemsPerPage: 50 as const,
        sort: sortKey,
      }
      expect(documentsParams.parse(documentsParams.serialize(params))).toEqual(params)
    }
  })

  it('条件の変更は push で、データソース・タブ・件数を変えたら 1 ページ目に戻す', () => {
    expect(documentsParams.navigation).toBe('push')
    expect(documentsParams.pageKey).toBe('page')
    expect(documentsParams.resetPageOn).toEqual(['sourceId', 'tab', 'itemsPerPage'])
  })
})

describe('toDocumentsQuery・並べ替えの変換', () => {
  it('Query の条件にはデータソースを含めない(key の別の位置に入る)', () => {
    const params = documentsParams.parse({ source: 'a', tab: 'oversize', page: '2' })
    expect(toDocumentsQuery(params)).toEqual({
      tab: 'oversize',
      page: 2,
      itemsPerPage: 25,
      sort: null,
    })
  })

  it('指定なしは、そのタブの列の降順。指定ありは昇順', () => {
    expect(toAdminSort(SKIPPED, null)).toEqual({ key: 'last_skipped_at', order: 'desc' })
    expect(toAdminSort(OVERSIZE, 'last_detected_at')).toEqual({
      key: 'last_detected_at',
      order: 'asc',
    })
  })

  it('表の並べ替えから URL の sort へ。降順(既定)・そのタブの列でない key・並べ替えなしは指定なし', () => {
    expect(fromAdminSort(SKIPPED, { key: 'last_skipped_at', order: 'asc' })).toBe('last_skipped_at')
    expect(fromAdminSort(SKIPPED, { key: 'last_skipped_at', order: 'desc' })).toBeNull()
    expect(fromAdminSort(SKIPPED, { key: 'last_seen_at', order: 'asc' })).toBeNull()
    expect(fromAdminSort(SKIPPED, null)).toBeNull()
  })
})
