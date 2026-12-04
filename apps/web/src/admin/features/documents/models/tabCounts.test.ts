// タブ名の件数と登録文書数(AF-15)。取得失敗は「—」(最上位の unavailable。topCell)。
import { describe, expect, it } from 'vitest'

import { documentListOf, documents } from '../../../../../tests/support/admin/fixtures/documents'
import { LOADING_COUNTS, toDocumentsCounts, UNAVAILABLE_COUNTS } from './tabCounts'

describe('toDocumentsCounts', () => {
  it('各タブの件数と登録文書数を、値として持つ。0 件も 0', () => {
    expect(toDocumentsCounts(documents.skipped())).toEqual({
      tabs: {
        skipped: { kind: 'value', value: 2 },
        extract_failed: { kind: 'value', value: 1 },
        oversize: { kind: 'value', value: 1 },
        summary_pending: { kind: 'value', value: 0 },
      },
      documentCount: { kind: 'value', value: 1284 },
    })
    const empty = toDocumentsCounts(documents.empty())
    expect(Object.values(empty.tabs)).toEqual(Array(4).fill({ kind: 'value', value: 0 }))
  })

  it('取得できない件数(null+最上位の unavailable)は「—」。他のタブには影響しない', () => {
    const counts = toDocumentsCounts(documents.countsUnavailable())

    expect(counts.tabs.summary_pending).toEqual({ kind: 'unavailable' })
    expect(counts.tabs.skipped).toEqual({ kind: 'value', value: 2 })
    expect(counts.documentCount).toEqual({ kind: 'unavailable' })
  })

  it('キーのない null(保存値が読めない)も「—」(件数は値があるはずの項目)', () => {
    const response = documentListOf('skipped', [], {
      document_count: null,
      tab_counts: { skipped: null, extract_failed: 1, oversize: 1, summary_pending: 1 },
      unavailable: {},
    })
    const counts = toDocumentsCounts(response)

    expect(counts.tabs.skipped).toEqual({ kind: 'unavailable' })
    expect(counts.documentCount).toEqual({ kind: 'unavailable' })
  })

  it('別のタブの失敗のキーは、そのタブの件数だけに効く', () => {
    const response = documentListOf('skipped', [], {
      tab_counts: { skipped: null, extract_failed: null, oversize: 1, summary_pending: 1 },
      unavailable: { 'tab_counts.skipped': 'timeout' },
    })
    const counts = toDocumentsCounts(response)

    expect(counts.tabs.skipped).toEqual({ kind: 'unavailable' })
    // キーがない null も「—」(読み取れません)。件数としては同じ見せ方
    expect(counts.tabs.extract_failed).toEqual({ kind: 'unavailable' })
    expect(counts.tabs.oversize).toEqual({ kind: 'value', value: 1 })
  })
})

describe('LOADING_COUNTS・UNAVAILABLE_COUNTS', () => {
  it('4 タブすべてと登録文書数が、読み込み中・取得できない', () => {
    expect(Object.values(LOADING_COUNTS.tabs)).toEqual(Array(4).fill({ kind: 'loading' }))
    expect(LOADING_COUNTS.documentCount).toEqual({ kind: 'loading' })
    expect(Object.values(UNAVAILABLE_COUNTS.tabs)).toEqual(Array(4).fill({ kind: 'unavailable' }))
    expect(UNAVAILABLE_COUNTS.documentCount).toEqual({ kind: 'unavailable' })
  })
})
