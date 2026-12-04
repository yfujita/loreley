// X1 の文書の表: タブごとの行型・列の定義から描く。幅(viewport)ごとの列の省略(DS 4.3・documents 10 章)と、各セルの表示。
// 実ブラウザの幅・並べ替え・ページングは tests/e2e/admin/documents/。
import { flushPromises } from '@vue/test-utils'
import { afterEach, describe, expect, it } from 'vitest'

import type { DocumentTab } from '@/admin/api'

import { documents } from '../../../../../tests/support/admin/fixtures/documents'
import { mountInLayout } from '../../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'
import { DOCUMENT_COLUMNS } from '../columns'
import { documentTabByApiTab } from '../documentTabs'
import DocumentsTable from './DocumentsTable.vue'

const RESPONSES = {
  skipped: documents.skipped,
  extract_failed: documents.extractFailed,
  oversize: documents.oversize,
  summary_pending: documents.summaryPending,
} as const

const originalWidth = window.innerWidth
afterEach(() => {
  window.innerWidth = originalWidth
})

/** Vuetify の `useDisplay` は、`createVuetify` の時点の `window.innerWidth` で幅を決める。 */
async function mountTable(apiTab: DocumentTab, width: number) {
  window.innerWidth = width
  const tab = documentTabByApiTab(apiTab)
  const rows = tab.adapt(RESPONSES[apiTab]()) ?? []
  const mounted = await mountInLayout(DocumentsTable, {
    routes: ROUTE_STUBS,
    props: {
      columns: DOCUMENT_COLUMNS[tab.id],
      rows,
      itemsLength: rows.length,
      page: 1,
      itemsPerPage: 25,
      caption: 'テストの表',
      sort: { key: tab.sortKey, order: 'desc' },
    },
  })
  await flushPromises()
  return mounted
}

const headers = (wrapper: Awaited<ReturnType<typeof mountTable>>['wrapper']) =>
  wrapper.findAll('thead th').map((th) => th.text())

describe('DocumentsTable の列の省略(viewport。documents 10 章)', () => {
  it('1145px 以上: スキップは 4 列。回数・ジョブは文書の補足行に出す', async () => {
    const { wrapper } = await mountTable('skipped', 1280)

    expect(headers(wrapper)).toEqual(['文書', '理由', '既存・新規', '初回 / 直近'])
    const firstRow = wrapper.find('tbody tr')
    expect(firstRow.text()).toContain('試行 3 回 · 連続 5 回 ·')
    expect(firstRow.find('a').text()).toBe('job-20261122T030000Z-77aa01bc')
    // 補足行の「初回」の日時も出す
    expect(firstRow.text()).toContain('初回')
  })

  it('840〜1144px: 見出しは「直近」。初回の日時の行と、既存・新規の補足文(見える文言)を省く', async () => {
    const { wrapper } = await mountTable('skipped', 1000)

    expect(headers(wrapper)).toEqual(['文書', '理由', '既存・新規', '直近'])
    const row = wrapper.find('tbody tr')
    expect(row.text()).not.toContain('初回')
    expect(row.text()).toContain('直近')
    // 補足文は読み上げ用に残す(視覚的に隠す)
    const note = row.findAll('.existence-cell__note')
    expect(note).toHaveLength(1)
    expect(note[0]?.classes()).toContain('sr-only')
    expect(note[0]?.text()).toBe('古い内容で検索に残る')
  })

  it('840px 未満: 積み表示で、回数・ジョブも列(補足行は出さない)', async () => {
    const { wrapper } = await mountTable('skipped', 600)

    const row = wrapper.find('tbody tr')
    expect(row.text()).toContain('回数')
    expect(row.text()).toContain('ジョブ')
    expect(row.text()).not.toContain('試行 3 回 · 連続')
    expect(row.find('.skipped-document-cell__sub').exists()).toBe(false)
  })

  it('抽出失敗: 840〜1144px は形式を文書の補足行へ(列にしない)。1145px 以上は列', async () => {
    const compact = await mountTable('extract_failed', 1000)
    const full = await mountTable('extract_failed', 1280)

    expect(headers(compact.wrapper)).not.toContain('形式')
    expect(compact.wrapper.find('.titled-document-cell__sub').text()).toBe('application/pdf')
    expect(headers(full.wrapper)).toContain('形式')
    expect(full.wrapper.find('.titled-document-cell__sub').exists()).toBe(false)
  })
})

describe('DocumentsTable のセル(1145px 以上)', () => {
  it('スキップ: 理由は日本語+「取得段階 · 分類名」。既存・新規は枠線のタグ+補足文', async () => {
    const { wrapper } = await mountTable('skipped', 1280)
    const rows = wrapper.findAll('tbody tr')

    expect(rows[0]?.text()).toContain('取得の権限がなかった')
    // 空白は表示上は 1 つにまとまる
    expect(rows[0]?.text().replace(/\s+/g, ' ')).toContain('取得段階 · fetch_permission_denied')
    expect(rows[0]?.text()).toContain('既存')
    expect(rows[0]?.text()).toContain('古い内容で検索に残る')
    expect(rows[1]?.text()).toContain('新規')
    expect(rows[1]?.text()).toContain('検索に未登録')
  })

  it('抽出失敗: タイトルなしは「(タイトルなし)」。サイズは MB / KB 表記', async () => {
    const { wrapper } = await mountTable('extract_failed', 1280)
    const rows = wrapper.findAll('tbody tr')

    expect(rows[0]?.text()).toContain('Broken PDF')
    expect(rows[0]?.text()).toContain('1 MB')
    expect(rows[1]?.text()).toContain('(タイトルなし)')
    expect(rows[1]?.text()).toContain('no-title.pdf')
  })

  it('原本サイズ超過: サイズは MB+バイト値、分からないときは「不明」+補足。拒否した側は Crawler / Indexer', async () => {
    const { wrapper } = await mountTable('oversize', 1280)
    const rows = wrapper.findAll('tbody tr')

    expect(rows[0]?.text()).toContain('412.8 MB')
    expect(rows[0]?.text()).toContain('432,800,000 B')
    expect(rows[0]?.text()).toContain('Crawler')
    expect(rows[1]?.text()).toContain('不明')
    expect(rows[1]?.text()).toContain('サイズが分かる場合だけ表示')
    expect(rows[1]?.text()).toContain('Indexer')
  })

  it('要約未生成: 文書(タイトル+パス)・形式・更新日・登録日時', async () => {
    const { wrapper } = await mountTable('summary_pending', 1280)

    expect(headers(wrapper)).toEqual(['文書', '形式', '更新日', '登録日時'])
    expect(wrapper.find('tbody tr').text()).toContain('Handbook')
    expect(wrapper.find('tbody tr').text()).toContain('text/markdown')
  })
})

describe('DocumentsTable の見出し', () => {
  it('並べ替えできる列は 1 つで、aria-sort が付く。全見出しに scope=col', async () => {
    const { wrapper } = await mountTable('skipped', 1280)

    expect(wrapper.findAll('th[aria-sort]')).toHaveLength(1)
    expect(wrapper.find('th[aria-sort]').attributes('aria-sort')).toBe('descending')
    expect(wrapper.findAll('thead th').every((th) => th.attributes('scope') === 'col')).toBe(true)
    expect(wrapper.find('caption').text()).toBe('テストの表')
  })
})
