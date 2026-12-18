// X1 文書の確認の E2E(API はモック。documents 1〜11 章・E 5.5・5.6)。AF-11(スキップ)・AF-12(抽出失敗)・AF-13(原本サイズ超過)・AF-14(要約未生成)・AF-15(登録文書数)を実ブラウザで確かめる。
import { jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import {
  documentListOf,
  documents,
  extractFailedDocument,
  summaryPendingDocument,
} from '../../../support/admin/fixtures/documents'
import { DOCS, openDocuments, sourceSelect, tab } from './documentsHelpers'

test.describe('X1 文書の確認: スキップ(AF-11)・登録文書数(AF-15)', () => {
  test('h1・説明・データソース選択・登録文書数・S2 へのリンク・タブ(件数つき)・注記・表(caption・列・行)・ページング', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page)

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('文書の確認')
    await expect(page.getByText('データソースごとに、確認が必要な文書を一覧します。')).toBeVisible()
    await expect(sourceSelect(page)).toBeVisible()
    await expect(page.getByTestId('x1-card')).toContainText('登録文書数')
    await expect(page.getByTestId('x1-card')).toContainText('1,284 件')
    await expect(
      page.getByRole('link', { name: 'データソースの詳細(クロールの起動)' }),
    ).toHaveAttribute('href', '/admin/sources/demo-handbook')
    await expect(page.getByRole('tablist', { name: '確認の種類' }).getByRole('tab')).toHaveText([
      /^スキップ\s*2$/,
      /^抽出失敗\s*1$/,
      /^原本サイズ超過\s*1$/,
      /^要約未生成\s*0$/,
    ])
    await expect(page.getByRole('tab', { selected: true })).toContainText('スキップ')
    await expect(page.getByRole('tabpanel')).toContainText(
      '取得または登録に失敗して、スキップした文書です。',
    )

    const table = page.getByTestId('x1-table-skipped')
    await expect(table.locator('caption')).toHaveText(
      'スキップされた文書(demo-handbook)。直近のスキップが新しい順',
    )
    await expect(table.locator('thead th')).toHaveText([
      '文書',
      '理由',
      '既存・新規',
      '初回 / 直近',
    ])
    await expect(table.locator('th[aria-sort]')).toHaveCount(1)
    await expect(table.locator('th[aria-sort="descending"]')).toContainText('初回 / 直近')
    const first = table.locator('tbody tr').first()
    await expect(first).toContainText('manuals/2026/guide.pdf')
    await expect(first).toContainText('取得の権限がなかった')
    await expect(first).toContainText('取得段階')
    await expect(first).toContainText('fetch_permission_denied')
    await expect(first).toContainText('既存')
    await expect(first).toContainText('古い内容で検索に残る')
    await expect(first).toContainText('試行 3 回')
    await expect(first).toContainText('連続 5 回')
    await expect(table.locator('tbody tr').nth(1)).toContainText('新規')
    await expect(table.locator('tbody tr').nth(1)).toContainText('検索に未登録')
    await expect(page.getByText('2 件', { exact: true })).toBeVisible()
    await expect(page.getByText('1–2 / 2 件')).toBeVisible()
    await expect(page.getByText(/最終更新 \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/)).toBeVisible()
  })

  test('直近のジョブ ID は J2 へのリンク(本文内のリンクの操作領域は高さ 24px 以上)', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page)

    const link = page.getByTestId('x1-table-skipped').getByRole('link').first()
    await expect(link).toHaveAttribute('href', '/admin/jobs/job-20261122T030000Z-77aa01bc')
    expect((await link.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(24)
  })

  test('既存・新規・確認できません: 一括検索の失敗(全行の existence が unknown)は「—」+確認できません。ページ全体は表示する', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page, {
      [DOCS]: jsonResponse(documents.skippedExistenceUnavailable()),
    })

    const rows = page.getByTestId('x1-table-skipped').locator('tbody tr')
    await expect(rows).toHaveCount(2)
    for (const row of await rows.all()) {
      await expect(row).toContainText('確認できません')
      await expect(row).not.toContainText('既存')
      await expect(row).not.toContainText('新規')
    }
  })

  test('文書 ID が読めない行(document_id=null): 表に出し、既存・新規は「確認できません」。画面を壊さない', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page, { [DOCS]: jsonResponse(documents.skippedUnreadableDocumentId()) })

    const rows = page.getByTestId('x1-table-skipped').locator('tbody tr')
    await expect(rows).toHaveCount(1)
    await expect(rows.first()).toContainText('確認できません')
    await expect(rows.first()).not.toContainText('既存')
    await expect(rows.first()).not.toContainText('新規')
  })

  test('登録文書数・タブの件数を取得できない: 「—」+視覚的に隠した文言(件数を取得できません)。表は出す', async ({
    page,
  }) => {
    await openDocuments(page, { [DOCS]: jsonResponse(documents.countsUnavailable()) })

    await expect(
      page.getByTestId('x1-card').getByText('取得できません', { exact: true }),
    ).toBeAttached()
    await expect(tab(page, /要約未生成/)).toContainText('—')
    await expect(tab(page, /要約未生成/)).toContainText('件数を取得できません')
    await expect(tab(page, /^スキップ/)).toContainText('2')
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
  })

  test('件数が窓(10,000)を超える: 「表示できるのは先頭 10,000 件までです」', async ({ page }) => {
    await openDocuments(page, { [DOCS]: jsonResponse(documents.overWindow()) })

    await expect(page.getByText('25,000 件', { exact: true })).toBeVisible()
    await expect(page.getByText('表示できるのは先頭 10,000 件までです')).toBeVisible()
  })
})

test.describe('X1: 抽出失敗(AF-12)・原本サイズ超過(AF-13)・要約未生成(AF-14)', () => {
  test('抽出失敗: 注記・列(文書・形式・サイズ・更新日・存在確認日時)・タイトルなし・サイズ(MB)', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page, {}, { path: 'documents?source=demo-handbook&tab=extract-failed' })

    await expect(tab(page, /^抽出失敗/)).toHaveAttribute('aria-selected', 'true')
    await expect(page.getByRole('tabpanel')).toContainText(
      '抽出に失敗し、タイトルとメタデータだけを登録した文書です。',
    )
    const table = page.getByTestId('x1-table-extract-failed')
    await expect(table.locator('caption')).toHaveText(
      '抽出に失敗した文書(demo-handbook)。存在確認日時の新しい順',
    )
    await expect(table.locator('thead th')).toHaveText([
      '文書',
      '形式',
      'サイズ',
      '更新日',
      '存在確認日時',
    ])
    await expect(table.locator('th[aria-sort="descending"]')).toContainText('存在確認日時')
    const rows = table.locator('tbody tr')
    await expect(rows.first()).toContainText('Broken PDF')
    await expect(rows.first()).toContainText('manuals/broken.pdf')
    await expect(rows.first()).toContainText('application/pdf')
    await expect(rows.first()).toContainText('1 MB')
    await expect(rows.nth(1)).toContainText('(タイトルなし)')
    // スキップの件数には数えない(別のタブの件数)
    await expect(tab(page, /^スキップ/)).toContainText('2')
  })

  test('原本サイズ超過: 注記・拒否した側(Crawler / Indexer)・サイズ(MB+バイト値・不明)・直近の検出', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page, {}, { path: 'documents?source=demo-handbook&tab=oversize' })

    await expect(page.getByRole('tabpanel')).toContainText(
      '原本が上限のサイズを超えているため、取り込まれていない文書です。',
    )
    await expect(page.getByRole('tabpanel')).toContainText(
      '本文が上限で切り詰められた文書は、ここには表示されません。',
    )
    const table = page.getByTestId('x1-table-oversize')
    await expect(table.locator('thead th')).toHaveText([
      '文書',
      '拒否した側',
      '原本のサイズ',
      '直近の検出',
    ])
    const rows = table.locator('tbody tr')
    await expect(rows.first()).toContainText('Crawler')
    await expect(rows.first()).toContainText('412.8 MB')
    await expect(rows.first()).toContainText('432,800,000 B')
    await expect(rows.nth(1)).toContainText('Indexer')
    await expect(rows.nth(1)).toContainText('不明')
    await expect(rows.nth(1)).toContainText('サイズが分かる場合だけ表示')
  })

  test('要約未生成(モック。実データでは要約機能の実装後): 列・タイトル・登録日時', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page, {}, { path: 'documents?source=demo-handbook&tab=summary-pending' })

    await expect(page.getByRole('tabpanel')).toContainText('要約がまだ生成されていない文書です。')
    const table = page.getByTestId('x1-table-summary-pending')
    await expect(table.locator('thead th')).toHaveText(['文書', '形式', '更新日', '登録日時'])
    await expect(table.locator('tbody tr')).toHaveCount(1)
    await expect(table.locator('tbody tr')).toContainText('Handbook')
    await expect(table.locator('tbody tr')).toContainText('text/markdown')
    await expect(table.locator('th[aria-sort="descending"]')).toContainText('登録日時')
  })

  for (const { tabId, table, column, items } of [
    {
      tabId: 'extract-failed',
      table: 'x1-table-extract-failed',
      column: 3,
      items: documentListOf('extract_failed', [
        extractFailedDocument({ source_updated_at: null }),
        extractFailedDocument({ document_id: 'b3'.repeat(32), external_id: 'dated.pdf' }),
      ]),
    },
    {
      tabId: 'summary-pending',
      table: 'x1-table-summary-pending',
      column: 2,
      items: documentListOf('summary_pending', [
        summaryPendingDocument({ source_updated_at: null }),
        summaryPendingDocument({ document_id: 'd5'.repeat(32), external_id: 'dated.md' }),
      ]),
    },
  ]) {
    test(`${tabId}: 更新日がない文書(null)は「なし」と表示し、「読み取れません」にしない。375px の積み表示でも同じ`, async ({
      page,
    }) => {
      await page.setViewportSize({ width: 1280, height: 900 })
      await openDocuments(
        page,
        { [DOCS]: jsonResponse(items) },
        { path: `documents?source=demo-handbook&tab=${tabId}` },
      )

      const rows = page.getByTestId(table).locator('tbody tr')
      const updatedAt = (row: number) => rows.nth(row).locator('th, td').nth(column)
      await expect(updatedAt(0)).toHaveText('なし')
      await expect(updatedAt(1)).toHaveText(/^2026-11-10 \d{2}:\d{2}$/)
      await expect(rows.first()).not.toContainText('読み取れません')

      await page.setViewportSize({ width: 375, height: 800 })
      await expect(updatedAt(0)).toContainText('なし')
      await expect(updatedAt(0).getByText('なし', { exact: true })).toBeVisible()
      await expect(rows.first()).not.toContainText('読み取れません')
    })
  }

  test('各タブの 0 件は、肯定的な文言の空状態(要約未生成は、無効のときも 0 件になる説明つき)', async ({
    page,
  }) => {
    const empty = (tab: 'skipped' | 'extract_failed' | 'oversize' | 'summary_pending') =>
      jsonResponse(
        documentListOf(tab, [], {
          tab_counts: { skipped: 0, extract_failed: 0, oversize: 0, summary_pending: 0 },
        }),
      )
    await openDocuments(page, {
      [DOCS]: (request) => empty(request.searchParams.get('tab') as 'skipped'),
    })

    const state = page.getByTestId('x1-state-empty')
    await expect(state).toContainText('スキップされた文書はありません')
    await tab(page, /^抽出失敗/).click()
    await expect(state).toContainText('抽出に失敗した文書はありません')
    await tab(page, /^原本サイズ超過/).click()
    await expect(state).toContainText('原本サイズ超過の文書はありません')
    await tab(page, /^要約未生成/).click()
    await expect(state).toContainText('要約が未生成の文書はありません')
    await expect(state).toContainText('要約は既定で無効のため、無効のときも 0 件になります。')
    await expect(tab(page, /^要約未生成/)).toContainText('0')
  })
})
