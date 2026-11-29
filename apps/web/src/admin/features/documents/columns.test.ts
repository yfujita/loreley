// X1 の列の定義(documents 6・10 章): タブ・レイアウトごとの見出し、並べ替えできる列(タブごとに 1 つ)。
import { describe, expect, it } from 'vitest'

import { DOCUMENT_COLUMNS, toAdminColumns, visibleColumns } from './columns'
import type { DocumentsLayout } from './documentsLayout'
import { DOCUMENT_TABS, type DocumentTabId } from './documentTabs'

const titles = (id: DocumentTabId, layout: DocumentsLayout) =>
  toAdminColumns(visibleColumns(DOCUMENT_COLUMNS[id], layout), layout).map((column) => column.title)

describe('列(タブ × レイアウト)', () => {
  it('スキップ: 840px 以上は文書・理由・既存・新規・初回/直近(回数・ジョブは文書の補足行)。840〜1144px は見出しが「直近」', () => {
    expect(titles('skipped', 'full')).toEqual(['文書', '理由', '既存・新規', '初回 / 直近'])
    expect(titles('skipped', 'compact')).toEqual(['文書', '理由', '既存・新規', '直近'])
  })

  it('スキップ: 840px 未満は積み表示で、回数・ジョブを含む全項目', () => {
    expect(titles('skipped', 'stacked')).toEqual([
      '文書',
      '理由',
      '既存・新規',
      '回数',
      '初回 / 直近',
      'ジョブ',
    ])
  })

  it('抽出失敗・要約未生成: 形式は 840〜1144px だけ文書の補足行へ移す(1145px 以上・840px 未満は列)', () => {
    expect(titles('extract-failed', 'full')).toEqual([
      '文書',
      '形式',
      'サイズ',
      '更新日',
      '存在確認日時',
    ])
    expect(titles('extract-failed', 'compact')).toEqual([
      '文書',
      'サイズ',
      '更新日',
      '存在確認日時',
    ])
    expect(titles('extract-failed', 'stacked')).toEqual(titles('extract-failed', 'full'))
    expect(titles('summary-pending', 'full')).toEqual(['文書', '形式', '更新日', '登録日時'])
    expect(titles('summary-pending', 'compact')).toEqual(['文書', '更新日', '登録日時'])
    expect(titles('summary-pending', 'stacked')).toEqual(titles('summary-pending', 'full'))
  })

  it('原本サイズ超過: 840px 以上は初回の検出・ジョブを文書の補足行へ。840px 未満は全項目', () => {
    expect(titles('oversize', 'full')).toEqual(['文書', '拒否した側', '原本のサイズ', '直近の検出'])
    expect(titles('oversize', 'compact')).toEqual(titles('oversize', 'full'))
    expect(titles('oversize', 'stacked')).toEqual([
      '文書',
      '拒否した側',
      '原本のサイズ',
      '初回の検出',
      '直近の検出',
      'ジョブ',
    ])
  })

  it('サイズの列は右揃え(数値。DS 4.3)', () => {
    const size = (id: DocumentTabId) =>
      toAdminColumns(visibleColumns(DOCUMENT_COLUMNS[id], 'full'), 'full').find(
        (column) => column.key === 'size',
      )
    expect(size('extract-failed')?.align).toBe('end')
    expect(size('oversize')?.align).toBe('end')
  })
})

describe('並べ替えできる列', () => {
  it('タブごとに 1 つだけで、列の key は API の項目名(タブ定義の sortKey)。どのレイアウトでも出る', () => {
    for (const tab of DOCUMENT_TABS) {
      for (const layout of ['full', 'compact', 'stacked'] as const) {
        const sortable = toAdminColumns(
          visibleColumns(DOCUMENT_COLUMNS[tab.id], layout),
          layout,
        ).filter((column) => column.sortable === true)
        expect(sortable.map((column) => column.key)).toEqual([tab.sortKey])
      }
    }
  })

  it('列の key はタブの中で一意。先頭は文書の列', () => {
    for (const tab of DOCUMENT_TABS) {
      const keys = DOCUMENT_COLUMNS[tab.id].map((column) => column.key)
      expect(new Set(keys).size).toBe(keys.length)
      expect(keys[0]).toBe('document')
    }
  })

  it('全タブに列の定義がある(タブの定義と 1 対 1)', () => {
    expect(Object.keys(DOCUMENT_COLUMNS).sort()).toEqual(DOCUMENT_TABS.map((tab) => tab.id).sort())
  })
})
