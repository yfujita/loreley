// X1 のタブの定義表(documents 5 章・I-85): URL の kebab ↔ API の snake、行型のアダプタ(判別子のない 4 型の anyOf を、他の型にないキーで絞る)。
import { describe, expect, it } from 'vitest'

import type { DocumentListResponse, DocumentTab } from '@/admin/api'

import {
  documentListOf,
  documents,
  extractFailedDocument,
  oversizeDocument,
  skippedDocument,
  summaryPendingDocument,
} from '../../../../tests/support/admin/fixtures/documents'
import {
  DEFAULT_DOCUMENT_TAB,
  DOCUMENT_TABS,
  documentTabByApiTab,
  documentTabByUrlId,
} from './documentTabs'

const API_TABS: readonly DocumentTab[] = [
  'skipped',
  'extract_failed',
  'oversize',
  'summary_pending',
]

describe('URL の id(kebab-case)↔ API の tab(snake_case)', () => {
  it('4 タブが、仕様の順(スキップ・抽出失敗・原本サイズ超過・要約未生成)で並ぶ', () => {
    expect(DOCUMENT_TABS.map((tab) => [tab.id, tab.apiTab, tab.label])).toEqual([
      ['skipped', 'skipped', 'スキップ'],
      ['extract-failed', 'extract_failed', '抽出失敗'],
      ['oversize', 'oversize', '原本サイズ超過'],
      ['summary-pending', 'summary_pending', '要約未生成'],
    ])
  })

  it('API の 4 つの tab が、ちょうど 1 回ずつ定義されている(足し忘れ・重複がない)', () => {
    expect(DOCUMENT_TABS.map((tab) => tab.apiTab).sort()).toEqual([...API_TABS].sort())
    expect(new Set(DOCUMENT_TABS.map((tab) => tab.id)).size).toBe(4)
  })

  it('URL の id から定義を引く。API の値(snake_case)・未知・空・プロトタイプのキーは引けない', () => {
    expect(documentTabByUrlId('extract-failed')?.apiTab).toBe('extract_failed')
    expect(documentTabByUrlId('summary-pending')?.apiTab).toBe('summary_pending')
    for (const id of ['extract_failed', 'summary_pending', 'all', '', 'constructor', 'Skipped']) {
      expect(documentTabByUrlId(id)).toBeUndefined()
    }
  })

  it('API の tab から定義を引く(往復で同じ定義)', () => {
    for (const tab of DOCUMENT_TABS) {
      expect(documentTabByApiTab(tab.apiTab)).toBe(tab)
      expect(documentTabByUrlId(tab.id)).toBe(tab)
    }
  })

  it('J2 の登録結果のリンク(tab=skipped・oversize・extract-failed)の id がすべて引ける', () => {
    for (const id of ['skipped', 'oversize', 'extract-failed']) {
      expect(documentTabByUrlId(id)).toBeDefined()
    }
  })

  it('既定のタブはスキップ', () => {
    expect(DEFAULT_DOCUMENT_TAB.id).toBe('skipped')
  })
})

describe('タブの定義が持つ値', () => {
  it('並べ替えできる列は、タブごとに API の項目名 1 つ(既定は降順)', () => {
    expect(DOCUMENT_TABS.map((tab) => tab.sortKey)).toEqual([
      'last_skipped_at',
      'last_seen_at',
      'last_detected_at',
      'indexed_at',
    ])
  })

  it('注記(2 段落)・空状態・表の testid(DS 9)を持つ', () => {
    for (const tab of DOCUMENT_TABS) {
      expect(tab.notes).toHaveLength(2)
      expect(tab.emptyTitle).not.toBe('')
      expect(tab.emptyMessage).not.toBe('')
      expect(tab.tableTestid).toBe(`x1-table-${tab.id}`)
    }
  })

  it('空状態の見出しは、肯定的な文言(documents 8 章)', () => {
    expect(DOCUMENT_TABS.map((tab) => tab.emptyTitle)).toEqual([
      'スキップされた文書はありません',
      '抽出に失敗した文書はありません',
      '原本サイズ超過の文書はありません',
      '要約が未生成の文書はありません',
    ])
  })

  it('要約未生成の空状態は、要約が無効のときも 0 件になることを説明する', () => {
    expect(documentTabByApiTab('summary_pending').emptyMessage).toContain(
      '要約は既定で無効のため、無効のときも 0 件になります。',
    )
  })
})

describe('アダプタ(応答の items を、そのタブの行型にする)', () => {
  const byTab = (apiTab: DocumentTab) => documentTabByApiTab(apiTab)

  it('自分のタブの応答は、行に変換する。rowKey は「ページ-位置」(document_id は null になりうるため)', () => {
    const rows = byTab('skipped').adapt(documents.skipped())
    expect(rows?.map((row) => row.rowKey)).toEqual(['1-0', '1-1'])

    const page3 = documentListOf('oversize', [oversizeDocument(), oversizeDocument()], { page: 3 })
    expect(
      byTab('oversize')
        .adapt(page3)
        ?.map((row) => row.rowKey),
    ).toEqual(['3-0', '3-1'])
  })

  it('4 つのタブすべてで、自分の応答を受け入れる', () => {
    expect(byTab('skipped').adapt(documents.skipped())).toHaveLength(2)
    expect(byTab('extract_failed').adapt(documents.extractFailed())).toHaveLength(2)
    expect(byTab('oversize').adapt(documents.oversize())).toHaveLength(2)
    expect(byTab('summary_pending').adapt(documents.summaryPending())).toHaveLength(1)
  })

  it('0 件の応答は、空の配列(想定外ではない)', () => {
    expect(byTab('skipped').adapt(documents.empty())).toEqual([])
  })

  it('応答の tab が自分のタブでなければ null(想定外の応答)。行の形が合っていても受け入れない', () => {
    const mismatched = documentListOf('extract_failed', [skippedDocument()])
    expect(byTab('skipped').adapt(mismatched)).toBeNull()
    expect(byTab('extract_failed').adapt(mismatched)).toBeNull()
  })

  it('他の型の行(他の型にないキーがない行)が混ざると null。1 行でも合わなければ全体が想定外', () => {
    const rowsOf: Record<DocumentTab, DocumentListResponse['items'][number]> = {
      skipped: skippedDocument(),
      extract_failed: extractFailedDocument(),
      oversize: oversizeDocument(),
      summary_pending: summaryPendingDocument(),
    }
    for (const tab of API_TABS) {
      for (const other of API_TABS.filter((candidate) => candidate !== tab)) {
        const wrong = documentListOf(tab, [rowsOf[other]])
        expect(byTab(tab).adapt(wrong)).toBeNull()
      }
      const mixed = documentListOf(tab, [
        rowsOf[tab],
        rowsOf[API_TABS.find((candidate) => candidate !== tab)!],
      ])
      expect(byTab(tab).adapt(mixed)).toBeNull()
    }
  })

  it('判別のキー(existence・last_seen_at・detected_by・indexed_at)が欠けた行は null', () => {
    /** 行から、判別のキーだけを取り除く(値を捨てるので、キーを `delete` で外す) */
    const without = <TRow extends object>(row: TRow, key: keyof TRow): unknown => {
      const copy: Partial<TRow> = { ...row }
      delete copy[key]
      return copy
    }
    const cases: [DocumentTab, unknown][] = [
      ['skipped', without(skippedDocument(), 'existence')],
      ['extract_failed', without(extractFailedDocument(), 'last_seen_at')],
      ['oversize', without(oversizeDocument(), 'detected_by')],
      ['summary_pending', without(summaryPendingDocument(), 'indexed_at')],
    ]
    for (const [tab, row] of cases) {
      const response = documentListOf(tab, [row as DocumentListResponse['items'][number]])
      expect(byTab(tab).adapt(response)).toBeNull()
    }
  })

  it('判別のキーは値が null でも「ある」とみなす(値の読み取りは行モデル側)', () => {
    const response = documentListOf('oversize', [oversizeDocument({ detected_by: null })])
    expect(byTab('oversize').adapt(response)).toHaveLength(1)
  })

  it('判別のキー以外が欠けた行・型が違う行でも、adapt は例外を投げない(行か null を返す)', () => {
    const keep = <TRow extends object>(row: TRow, key: keyof TRow) => ({
      [key]: row[key],
      unavailable: {},
    })
    const rows: [DocumentTab, unknown][] = [
      ['skipped', keep(skippedDocument(), 'existence')],
      ['extract_failed', keep(extractFailedDocument(), 'last_seen_at')],
      ['oversize', keep(oversizeDocument(), 'detected_by')],
      ['summary_pending', keep(summaryPendingDocument(), 'indexed_at')],
      // 型が違う値
      ['skipped', { ...skippedDocument(), reason: 42, stage: {}, attempts: 'x' }],
      ['oversize', { ...oversizeDocument(), size: 'big', detected_by: 7 }],
    ]
    for (const [tab, row] of rows) {
      const response = documentListOf(tab, [row as DocumentListResponse['items'][number]])
      expect(() => byTab(tab).adapt(response)).not.toThrow()
    }
  })

  it('title のキーが欠けた(undefined)・文字列でない行は、「タイトルなし」ではなく想定外の応答(null)', () => {
    const noTitle = { last_seen_at: null, unavailable: {} }
    const extract = documentListOf('extract_failed', [
      noTitle as unknown as DocumentListResponse['items'][number],
    ])
    expect(byTab('extract_failed').adapt(extract)).toBeNull()
    const pending = documentListOf('summary_pending', [
      { indexed_at: null, unavailable: {} } as unknown as DocumentListResponse['items'][number],
    ])
    expect(byTab('summary_pending').adapt(pending)).toBeNull()
    const numeric = documentListOf('extract_failed', [
      {
        ...extractFailedDocument(),
        title: 123,
      } as unknown as DocumentListResponse['items'][number],
    ])
    expect(byTab('extract_failed').adapt(numeric)).toBeNull()
    // title が null のキーありは、従来どおり「タイトルなし」の行
    expect(
      byTab('extract_failed').adapt(
        documentListOf('extract_failed', [extractFailedDocument({ title: null })]),
      ),
    ).toHaveLength(1)
  })

  it('items が配列でない応答・オブジェクトでない行は null', () => {
    const notArray = { ...documents.skipped(), items: null } as unknown as DocumentListResponse
    expect(byTab('skipped').adapt(notArray)).toBeNull()
    const notObject = documentListOf('skipped', [
      'text' as unknown as DocumentListResponse['items'][number],
    ])
    expect(byTab('skipped').adapt(notObject)).toBeNull()
  })
})
