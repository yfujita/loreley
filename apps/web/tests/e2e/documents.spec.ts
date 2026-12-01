// X1 文書の確認の E2E(API はモック。documents 1〜11 章・E 5.5・5.6)。AF-11(スキップ)・AF-12(抽出失敗)・AF-13(原本サイズ超過)・
// AF-14(要約未生成)・AF-15(登録文書数)を実ブラウザで確かめる。URL の条件との同期・タブごとに独立した状態・
// 404 でタブと件数を残さないこと・J2 からの遷移・幅ごとの見え方(横スクロールなし)・タブ移動時のスクロールを確かめる。
import type { Page } from '@playwright/test'

import { apiErrorResponse, jsonResponse, type MockResponse } from '../support/apiErrors'
import { expect, test } from '../support/e2eTest'
import { E2E_BASE_URL } from '../support/e2eServer'
import {
  documentListOf,
  documents,
  extractFailedDocument,
  manyDocuments,
  skippedDocument,
} from '../support/fixtures/documents'
import { jobDetail } from '../support/fixtures/jobs'
import { meta } from '../support/fixtures/meta'
import { sourceListItem, sourceListOf, sourceList } from '../support/fixtures/sources'
import { mockApi, type ApiRouteKey, type MockApi, type MockApiTable } from '../support/mockApi'

const DOCS: ApiRouteKey = 'GET /sources/demo-handbook/documents'

/** タブごとの既定の応答(EP-11)。 */
function byTab(
  responses: Partial<Record<string, MockResponse>> = {},
): (request: { searchParams: URLSearchParams }) => MockResponse {
  return (request) => {
    const tab = request.searchParams.get('tab') ?? ''
    return (
      responses[tab] ??
      jsonResponse(
        {
          skipped: documents.skipped(),
          extract_failed: documents.extractFailed(),
          oversize: documents.oversize(),
          summary_pending: documents.summaryPending(),
        }[tab],
      )
    )
  }
}

/** X1 を開く。`overrides` で、一覧・データソースの応答を差し替える。 */
async function openDocuments(
  page: Page,
  overrides: MockApiTable | Record<string, never> = {},
  options: { path?: string; waitForPanel?: boolean } = {},
) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    [DOCS]: byTab(),
    ...overrides,
  })
  await page.goto(options.path ?? 'documents?source=demo-handbook')
  if (options.waitForPanel !== false) await expect(page.getByRole('tabpanel')).toBeVisible()
  return api
}

const tab = (page: Page, name: RegExp | string) => page.getByRole('tab', { name })
const sourceSelect = (page: Page) => page.getByRole('combobox', { name: 'データソース' })
/** セレクトを開く操作の対象(入力そのものは、見た目の枠に覆われていてクリックできない) */
const sourceField = (page: Page) => page.locator('.filter-bar .v-field')
const queryOf = (page: Page) => Object.fromEntries(new URL(page.url()).searchParams)
/** EP-11 に最後に送ったクエリ。 */
const lastQuery = (api: MockApi) =>
  Object.fromEntries(
    api.requests.filter((r) => r.path.endsWith('/documents')).at(-1)?.searchParams ?? [],
  )
const documentRequests = (api: MockApi) => api.requests.filter((r) => r.path.endsWith('/documents'))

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

test.describe('X1: タブ・条件と URL の同期(documents 5・9 章・E 5.6)', () => {
  test('タブの切替: URL の tab(kebab)と API の tab(snake)に反映し、1 ページ目に戻る。スキップへ戻すと tab を外す。戻るで前のタブに戻る', async ({
    page,
  }) => {
    const api = await openDocuments(
      page,
      {
        [DOCS]: byTab({ skipped: jsonResponse(manyDocuments('skipped', 25, 240)) }),
      },
      { path: 'documents?source=demo-handbook&page=3&sort=last_skipped_at' },
    )
    await expect(page.getByText('51–75 / 240 件')).toBeVisible()

    await tab(page, /^抽出失敗/).click()
    await expect
      .poll(() => queryOf(page))
      .toEqual({ source: 'demo-handbook', tab: 'extract-failed' })
    await expect.poll(() => lastQuery(api)).toMatchObject({ tab: 'extract_failed', page: '1' })
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    // 並べ替えはタブごとに列が違うので解除する
    expect(lastQuery(api)).not.toHaveProperty('sort')

    await tab(page, /^原本サイズ超過/).click()
    await expect.poll(() => queryOf(page)).toEqual({ source: 'demo-handbook', tab: 'oversize' })
    await expect.poll(() => lastQuery(api)).toMatchObject({ tab: 'oversize' })

    await tab(page, /^要約未生成/).click()
    await expect
      .poll(() => queryOf(page))
      .toEqual({ source: 'demo-handbook', tab: 'summary-pending' })
    await expect.poll(() => lastQuery(api)).toMatchObject({ tab: 'summary_pending' })

    await tab(page, /^スキップ/).click()
    await expect.poll(() => queryOf(page)).toEqual({ source: 'demo-handbook' })
    await expect.poll(() => lastQuery(api)).toMatchObject({ tab: 'skipped', page: '1' })

    await page.goBack()
    await expect
      .poll(() => queryOf(page))
      .toEqual({ source: 'demo-handbook', tab: 'summary-pending' })
    await expect(tab(page, /^要約未生成/)).toHaveAttribute('aria-selected', 'true')
  })

  test('再読み込み・URL の共有で、タブ・ページ・件数・並べ替えが再現する', async ({ page }) => {
    const api = await openDocuments(
      page,
      { [DOCS]: byTab({ oversize: jsonResponse(manyDocuments('oversize', 50, 120)) }) },
      { path: 'documents?source=demo-handbook&tab=oversize&page=2&size=50&sort=last_detected_at' },
    )

    await expect(tab(page, /^原本サイズ超過/)).toHaveAttribute('aria-selected', 'true')
    expect(lastQuery(api)).toEqual({
      tab: 'oversize',
      page: '2',
      items_per_page: '50',
      sort: 'last_detected_at',
    })
    await expect(
      page.getByTestId('x1-table-oversize').locator('th[aria-sort="ascending"]'),
    ).toContainText('直近の検出')
    await expect(page.getByText('51–100 / 120 件')).toBeVisible()

    const before = documentRequests(api).length
    await page.reload()
    // reload 後の要求で、条件が送られることを確かめる(reload 前の要求を見ない)
    await expect.poll(() => documentRequests(api).length).toBeGreaterThan(before)
    await expect(tab(page, /^原本サイズ超過/)).toHaveAttribute('aria-selected', 'true')
    expect(lastQuery(api)).toEqual({
      tab: 'oversize',
      page: '2',
      items_per_page: '50',
      sort: 'last_detected_at',
    })
  })

  test('ページング・件数・並べ替え: URL(page・size・sort)と API に反映する。件数を変えると 1 ページ目に戻る', async ({
    page,
  }) => {
    const api = await openDocuments(page, {
      [DOCS]: byTab({ skipped: jsonResponse(manyDocuments('skipped', 25, 240)) }),
    })
    await expect(page.getByText('1–25 / 240 件')).toBeVisible()

    await page.getByRole('button', { name: '次のページ' }).click()
    await expect.poll(() => queryOf(page)).toEqual({ source: 'demo-handbook', page: '2' })
    await expect.poll(() => lastQuery(api)).toMatchObject({ page: '2', items_per_page: '25' })

    await page.locator('.v-data-table-footer__items-per-page .v-field').click()
    await page.getByRole('option', { name: '100', exact: true }).click()
    await expect.poll(() => queryOf(page)).toEqual({ source: 'demo-handbook', size: '100' })
    await expect.poll(() => lastQuery(api)).toMatchObject({ page: '1', items_per_page: '100' })

    const header = page.getByRole('columnheader', { name: /初回 \/ 直近/ })
    await header.click()
    await expect(header).toHaveAttribute('aria-sort', 'ascending')
    await expect
      .poll(() => queryOf(page))
      .toEqual({
        source: 'demo-handbook',
        size: '100',
        sort: 'last_skipped_at',
      })
    await expect.poll(() => lastQuery(api)).toMatchObject({ sort: 'last_skipped_at' })

    await header.click()
    await expect(header).toHaveAttribute('aria-sort', 'descending')
    await expect.poll(() => queryOf(page)).toEqual({ source: 'demo-handbook', size: '100' })
    await expect.poll(() => 'sort' in lastQuery(api)).toBe(false)
  })

  test('不正な条件は既定値に直して URL を正規化する(tab=bogus・page=0・size=7・sort=-last_skipped_at)', async ({
    page,
  }) => {
    const api = await openDocuments(
      page,
      {},
      { path: 'documents?source=demo-handbook&tab=bogus&page=0&size=7&sort=-last_skipped_at' },
    )

    await expect.poll(() => queryOf(page)).toEqual({ source: 'demo-handbook' })
    expect(lastQuery(api)).toEqual({ tab: 'skipped', page: '1', items_per_page: '25' })
  })

  /** 総数 `total` の抽出失敗タブ。要求された `page`・`items_per_page` の範囲の行だけを返す(範囲外は 0 行)。 */
  const pagedExtractFailed = (total: number) => (request: { searchParams: URLSearchParams }) => {
    const pageNumber = Number(request.searchParams.get('page'))
    const size = Number(request.searchParams.get('items_per_page'))
    const rest = Math.max(0, total - (pageNumber - 1) * size)
    return jsonResponse(manyDocuments('extract_failed', Math.min(size, rest), total))
  }

  test('範囲外の page(60 件・25 件ずつで page=9)は、履歴を積まず最終ページ(3)へ置き換わり、表と範囲表示が合う', async ({
    page,
  }) => {
    const api = await openDocuments(
      page,
      { [DOCS]: pagedExtractFailed(60) },
      {
        path: 'documents?source=demo-handbook&tab=extract-failed&page=9',
        waitForPanel: false,
      },
    )

    await expect
      .poll(() => queryOf(page))
      .toEqual({ source: 'demo-handbook', tab: 'extract-failed', page: '3' })
    const table = page.getByTestId('x1-table-extract-failed')
    await expect(table.locator('tbody tr')).toHaveCount(10)
    await expect(page.getByText('51–60 / 60 件')).toBeVisible()
    await expect(page.getByText('201–60')).toHaveCount(0)
    expect(lastQuery(api)).toMatchObject({ tab: 'extract_failed', page: '3' })
    // 置き換えなので、履歴は 1 件だけ増えた(about:blank → この画面)。戻っても範囲外の URL には戻らない
    await page.goBack()
    expect(page.url()).not.toContain('page=9')
  })

  test('表示済みの 3 ページ目で「更新」して件数が 40 件に減ると、履歴を積まず 2 ページ目へ置き換わる(戻っても page=3 に戻らない)', async ({
    page,
  }) => {
    const api = await openDocuments(
      page,
      { [DOCS]: pagedExtractFailed(60) },
      {
        path: 'documents?source=demo-handbook&tab=extract-failed&page=3',
        waitForPanel: false,
      },
    )
    await expect(page.getByText('51–60 / 60 件')).toBeVisible()

    api.respond(DOCS, pagedExtractFailed(40))
    await page.getByRole('button', { name: '更新' }).click()

    await expect
      .poll(() => queryOf(page))
      .toEqual({ source: 'demo-handbook', tab: 'extract-failed', page: '2' })
    await expect(page.getByText('26–40 / 40 件')).toBeVisible()
    await expect(page.getByTestId('x1-table-extract-failed').locator('tbody tr')).toHaveCount(15)
    await page.goBack()
    expect(page.url()).not.toContain('page=')
    expect(page.url()).not.toContain('/documents')
  })

  test('キャッシュ(60 件)が残る page=9 へ画面内で移ると、最新の取得(250 件)が返るまで page を直さない(Vuetify の補正を URL に出さない)。ページ送りは通常どおり', async ({
    page,
  }) => {
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    let grown = false
    const api = await openDocuments(
      page,
      {
        [DOCS]: async (request) => {
          if (!grown) return pagedExtractFailed(60)(request)
          await gate
          return pagedExtractFailed(250)(request)
        },
      },
      {
        path: 'documents?source=demo-handbook&tab=extract-failed&page=9',
        waitForPanel: false,
      },
    )
    // 1 回目: 60 件で page=9 は範囲外 → 3 ページ目へ置き換わる(page=9 のキャッシュは 60 件)
    await expect
      .poll(() => queryOf(page))
      .toEqual({ source: 'demo-handbook', tab: 'extract-failed', page: '3' })
    await expect(page.getByText('51–60 / 60 件')).toBeVisible()

    // 件数が増えたあと、画面を離れずに page=9 へ移る(キャッシュの 60 件を出したまま再取得する)
    grown = true
    const before = documentRequests(api).length
    const path = new URL('documents', E2E_BASE_URL).pathname
    await page.evaluate((target) => {
      history.pushState({}, '', `${target}?source=demo-handbook&tab=extract-failed&page=9`)
      window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    }, path)
    await expect.poll(() => documentRequests(api).length).toBeGreaterThan(before)
    await page.waitForTimeout(300)
    expect(queryOf(page)).toEqual({
      source: 'demo-handbook',
      tab: 'extract-failed',
      page: '9',
    })

    release()
    await expect(page.getByText('201–225 / 250 件')).toBeVisible()
    expect(queryOf(page).page).toBe('9')

    // 通常のページ送りは抑止しない(次のページへ)
    await page.getByRole('button', { name: '次のページ' }).click()
    await expect.poll(() => queryOf(page).page).toBe('10')
  })

  test('総数がちょうどページ境界(50 件・25 件ずつ)のとき、page=3 は 2 ページ目(26–50)へ。page=2 はそのまま', async ({
    page,
  }) => {
    const api = await openDocuments(
      page,
      { [DOCS]: pagedExtractFailed(50) },
      { path: 'documents?source=demo-handbook&tab=extract-failed&page=3', waitForPanel: false },
    )

    await expect
      .poll(() => queryOf(page))
      .toEqual({ source: 'demo-handbook', tab: 'extract-failed', page: '2' })
    await expect(page.getByText('26–50 / 50 件')).toBeVisible()
    await expect(page.getByTestId('x1-table-extract-failed').locator('tbody tr')).toHaveCount(25)

    const requestsBefore = documentRequests(api).length
    await page.reload()
    await expect(page.getByText('26–50 / 50 件')).toBeVisible()
    expect(queryOf(page)).toEqual({ source: 'demo-handbook', tab: 'extract-failed', page: '2' })
    // page=2 は範囲内: 置き換えず、取得は 1 回だけ
    expect(documentRequests(api).length - requestsBefore).toBe(1)
  })

  test('総数 0 の page=4 は、1 ページ目(page を外す)に直し、空の状態を出す', async ({ page }) => {
    await openDocuments(
      page,
      { [DOCS]: jsonResponse(documents.empty()) },
      { path: 'documents?source=demo-handbook&page=4', waitForPanel: false },
    )

    await expect.poll(() => queryOf(page)).toEqual({ source: 'demo-handbook' })
    await expect(page.getByTestId('x1-state-empty')).toBeVisible()
  })

  test('キーボード: 矢印キーで隣のタブへ移ると同時に選択される(Home・End で端へ)。Tab キーでタブリストからパネルへ移る', async ({
    page,
  }) => {
    await openDocuments(page)

    await tab(page, /^スキップ/).focus()
    await page.keyboard.press('ArrowRight')
    await expect(tab(page, /^抽出失敗/)).toHaveAttribute('aria-selected', 'true')
    await expect
      .poll(() => queryOf(page))
      .toEqual({ source: 'demo-handbook', tab: 'extract-failed' })
    await page.keyboard.press('ArrowRight')
    await expect(tab(page, /^原本サイズ超過/)).toHaveAttribute('aria-selected', 'true')
    await page.keyboard.press('End')
    await expect(tab(page, /^要約未生成/)).toHaveAttribute('aria-selected', 'true')
    await page.keyboard.press('Home')
    await expect(tab(page, /^スキップ/)).toHaveAttribute('aria-selected', 'true')
    await page.keyboard.press('ArrowLeft')
    // 先頭から左へは、最後へ回る
    await expect(tab(page, /^要約未生成/)).toHaveAttribute('aria-selected', 'true')

    // 選択中のタブだけが Tab キーの対象(ほかは tabindex=-1)
    await expect(page.getByRole('tab', { selected: false }).first()).toHaveAttribute(
      'tabindex',
      '-1',
    )
    await expect(page.getByRole('tabpanel')).toHaveAttribute('aria-labelledby', /.+/)
  })

  test('タブ・パネルの関連づけ: タブの aria-controls がパネルの id、パネルの aria-labelledby が選択中のタブの id', async ({
    page,
  }) => {
    await openDocuments(page)

    const selected = page.getByRole('tab', { selected: true })
    const panel = page.getByRole('tabpanel')
    const panelId = await panel.getAttribute('id')
    await expect(selected).toHaveAttribute('aria-controls', panelId ?? '')
    await expect(panel).toHaveAttribute(
      'aria-labelledby',
      (await selected.getAttribute('id')) ?? '',
    )
  })
})

test.describe('X1: タブ移動時のスクロール(documents 9 章)', () => {
  test('タブ移動はスクロール位置を先頭に戻さない。ただし、表の上端が画面の上に外れていたら、タブの位置まで戻す', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 500 })
    await openDocuments(
      page,
      {
        [DOCS]: byTab({
          skipped: jsonResponse(manyDocuments('skipped', 100, 100)),
          extract_failed: jsonResponse(manyDocuments('extract_failed', 100, 100)),
        }),
      },
      { path: 'documents?source=demo-handbook&size=100' },
    )
    await expect(page.getByTestId('x1-table-skipped').locator('tbody tr')).toHaveCount(100)

    // タブのすぐ下まで画面をスクロールする(タブの上側が画面の外に少し出た位置)
    const tabs = page.getByRole('tablist', { name: '確認の種類' })
    const tabsTop = await tabs.evaluate((el) => el.getBoundingClientRect().top + window.scrollY)
    await page.evaluate((y) => window.scrollTo(0, y + 12), tabsTop)
    expect(await tabs.evaluate((el) => el.getBoundingClientRect().top)).toBeLessThan(0)

    await tab(page, /^抽出失敗/).click({ position: { x: 20, y: 30 } })
    await expect(page.getByTestId('x1-table-extract-failed').locator('tbody tr')).toHaveCount(100)

    // 先頭(scrollY=0)までは戻さず、タブの上端が画面の上端にそろう
    await expect
      .poll(() => tabs.evaluate((el) => Math.round(el.getBoundingClientRect().top)))
      .toBeGreaterThanOrEqual(0)
    expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(0)
  })

  test('表の上端が画面に見えているときは、スクロール位置を動かさない', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page)

    const before = await page.evaluate(() => window.scrollY)
    await tab(page, /^抽出失敗/).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    expect(await page.evaluate(() => window.scrollY)).toBe(before)
  })
})

test.describe('X1: タブごとに独立した状態(documents 8 章)', () => {
  test('1 つのタブだけ取得に失敗: そのパネルだけエラー(role=alert)。そのタブの数字は「—」。ほかのタブ・データソースの選択は操作できる。再試行で復旧', async ({
    page,
  }) => {
    let failing = true
    const api = await openDocuments(page, {
      [DOCS]: (request) =>
        failing && request.searchParams.get('tab') === 'extract_failed'
          ? apiErrorResponse(503, 'unavailable', { retryable: true })
          : byTab()(request),
    })
    // 先にスキップを表示して、件数を保持させる
    await expect(tab(page, /^抽出失敗/)).toContainText('1')

    await tab(page, /^抽出失敗/).click()
    const error = page.getByTestId('x1-state-error')
    await expect(error).toBeVisible()
    await expect(error).toHaveAttribute('role', 'alert')
    await expect(error.getByRole('heading')).toHaveText('抽出に失敗した文書を取得できません')
    await expect(error.getByRole('link', { name: 'ダッシュボードを開く' })).toHaveAttribute(
      'href',
      '/admin/',
    )
    await expect(tab(page, /^抽出失敗/)).toContainText('—')
    await expect(tab(page, /^抽出失敗/)).toContainText('件数を取得できません')
    // ほかのタブの数字は前回の値のまま
    await expect(tab(page, /^スキップ/)).toContainText('2')
    await expect(tab(page, /^原本サイズ超過/)).toContainText('1')
    await expect(page.getByTestId('x1-card')).toContainText('1,284 件')
    await expect(sourceSelect(page)).toBeEnabled()

    failing = false
    await error.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    await expect(tab(page, /^抽出失敗/)).toContainText('1')
    expect(documentRequests(api).length).toBeGreaterThanOrEqual(3)
  })

  test('最初の取得が失敗: パネルはエラー、全タブの数字・登録文書数は「—」。ほかのタブへ移れる', async ({
    page,
  }) => {
    await openDocuments(
      page,
      {
        [DOCS]: (request) =>
          request.searchParams.get('tab') === 'skipped'
            ? apiErrorResponse(503, 'unavailable', { retryable: true })
            : byTab()(request),
      },
      { waitForPanel: false },
    )

    await expect(page.getByTestId('x1-state-error')).toBeVisible()
    for (const name of [/^スキップ/, /^抽出失敗/, /^原本サイズ超過/, /^要約未生成/]) {
      await expect(tab(page, name)).toContainText('件数を取得できません')
    }
    await tab(page, /^抽出失敗/).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    await expect(page.getByTestId('x1-state-error')).toHaveCount(0)
  })

  test('再取得の失敗(前回データあり): パネル上部に stale の警告(role=alert)+前回の表+最終更新(成功)。再読み込みで復旧', async ({
    page,
  }) => {
    let failing = false
    await openDocuments(page, {
      [DOCS]: (request) => (failing ? apiErrorResponse(500, 'internal_error') : byTab()(request)),
    })

    failing = true
    await page.getByRole('button', { name: '更新' }).click()
    const stale = page.getByTestId('x1-state-stale')
    await expect(stale).toBeVisible()
    await expect(stale).toHaveAttribute('role', 'alert')
    await expect(stale).toContainText('最新の状態を取得できませんでした')
    await expect(stale).toContainText('最新のクロールの結果と異なる可能性があります。')
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
    await expect(page.getByText(/最終更新\(成功\) \d{4}-/)).toBeVisible()

    failing = false
    await stale.getByRole('button', { name: '再読み込み' }).click()
    await expect(stale).toHaveCount(0)
  })

  test('0 件(empty)でも「更新」と最終更新を出す。押すと再取得し、2 回目の応答で件数・行が増えて表示される', async ({
    page,
  }) => {
    let calls = 0
    const api = await openDocuments(
      page,
      {
        [DOCS]: () => {
          calls += 1
          return jsonResponse(calls === 1 ? documents.empty() : documents.skipped())
        },
      },
      { waitForPanel: true },
    )

    const empty = page.getByTestId('x1-state-empty')
    await expect(empty).toContainText('スキップされた文書はありません')
    await expect(empty).toContainText(/最終更新 \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/)
    await expect(tab(page, /^スキップ/)).toContainText('0')

    await page.getByTestId('x1-refresh-empty').click()

    await expect(page.getByTestId('x1-table-skipped').locator('tbody tr')).toHaveCount(2)
    await expect(tab(page, /^スキップ/)).toContainText('2')
    await expect(page.getByTestId('x1-state-empty')).toHaveCount(0)
    expect(documentRequests(api)).toHaveLength(2)
  })

  test('行のキーが欠けた想定外の応答(抽出失敗の title 欠落): 画面を壊さず、診断つきのエラーブロック+再試行。再試行で正常な応答に復旧する', async ({
    page,
  }) => {
    let broken = true
    await openDocuments(
      page,
      {
        [DOCS]: (request) =>
          broken && request.searchParams.get('tab') === 'extract_failed'
            ? jsonResponse(
                documentListOf('extract_failed', [
                  { last_seen_at: null, unavailable: {} } as unknown as ReturnType<
                    typeof skippedDocument
                  >,
                ]),
              )
            : byTab()(request),
      },
      { path: 'documents?source=demo-handbook&tab=extract-failed', waitForPanel: false },
    )

    const error = page.getByTestId('x1-state-error')
    await expect(error).toContainText('抽出に失敗した文書を取得できません')
    await expect(error).toContainText('code: unexpected_documents_response / HTTP 200')
    await expect(page.getByRole('tab')).toHaveCount(4)

    broken = false
    await error.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('x1-table-extract-failed').locator('tbody tr')).toHaveCount(2)
    await expect(page.getByTestId('x1-state-error')).toHaveCount(0)
  })

  test('読み込み中: データソースの選択とタブは先に出し、タブの数字・登録文書数・表の中をスケルトンにする(進行を role=status で読み上げる)', async ({
    page,
  }) => {
    await openDocuments(page, { [DOCS]: { kind: 'hang' } }, { waitForPanel: false })

    await expect(sourceSelect(page)).toBeVisible()
    await expect(page.getByRole('tab')).toHaveCount(4)
    await expect(page.getByTestId('x1-state-loading')).toBeVisible()
    await expect(page.getByTestId('x1-state-loading')).toHaveAttribute('aria-busy', 'true')
    await expect(
      page.getByRole('status').filter({ hasText: 'スキップされた文書を読み込み中' }),
    ).toBeAttached()
    await expect(
      page.getByRole('tab', { name: /^スキップ/ }).locator('.skeleton-line'),
    ).toBeVisible()
    await expect(
      page.getByRole('status').filter({ hasText: '登録文書数を読み込み中' }),
    ).toBeAttached()
  })

  test('タブを切り替えて取得している間は、同じデータソースの前回の件数を残す(スケルトンに戻さない)', async ({
    page,
  }) => {
    let hang = false
    await openDocuments(page, {
      [DOCS]: (request) =>
        hang && request.searchParams.get('tab') === 'oversize'
          ? { kind: 'hang' }
          : byTab()(request),
    })
    await expect(tab(page, /^スキップ/)).toContainText('2')

    hang = true
    await tab(page, /^原本サイズ超過/).click()
    await expect(page.getByTestId('x1-state-loading')).toBeVisible()
    await expect(tab(page, /^スキップ/)).toContainText('2')
    await expect(tab(page, /^原本サイズ超過/)).toContainText('1')
    await expect(page.getByTestId('x1-card')).toContainText('1,284 件')
    // タブの数字・登録文書数はスケルトンに戻さない(表の中だけがスケルトン)
    await expect(page.locator('.count-tabs .skeleton-line')).toHaveCount(0)
    await expect(page.locator('.source-document-count .skeleton-line')).toHaveCount(0)
  })

  test('応答の行が選んだタブの行型に合わない: 診断つきのエラーブロック(想定外の応答)', async ({
    page,
  }) => {
    const wrong = documentListOf('skipped', [
      { ...extractFailedDocument() } as unknown as ReturnType<typeof skippedDocument>,
    ])
    await openDocuments(page, { [DOCS]: jsonResponse(wrong) }, { waitForPanel: false })

    const error = page.getByTestId('x1-state-error')
    await expect(error).toContainText('スキップされた文書を取得できません')
    await expect(error).toContainText('code: unexpected_documents_response / HTTP 200')
    // 見出し側(タブ・件数)は操作できる
    await expect(page.getByRole('tab')).toHaveCount(4)
  })
})

test.describe('X1: データソースの選択(documents 2 章)', () => {
  test('選択肢に登録済みのデータソース。変更すると、タブは保ったまま 1 ページ目に戻って再取得し、URL を更新する', async ({
    page,
  }) => {
    const api = await openDocuments(
      page,
      {
        'GET /sources/demo-wiki/documents': byTab({
          oversize: jsonResponse(documents.oversize()),
        }),
      },
      { path: 'documents?source=demo-handbook&tab=oversize&page=2&size=50' },
    )
    await expect(sourceSelect(page)).toHaveValue('demo-handbook')

    await sourceField(page).click()
    await expect(page.getByRole('option')).toHaveText(['demo-handbook', 'demo-wiki'])
    await page.getByRole('option', { name: 'demo-wiki', exact: true }).click()

    await expect
      .poll(() => queryOf(page))
      .toEqual({
        source: 'demo-wiki',
        tab: 'oversize',
        size: '50',
      })
    await expect(tab(page, /^原本サイズ超過/)).toHaveAttribute('aria-selected', 'true')
    expect(api.requests.some((r) => r.path === '/sources/demo-wiki/documents')).toBe(true)
    await expect(page.getByTestId('x1-table-oversize').locator('caption')).toContainText(
      'demo-wiki',
    )
  })

  test('削除中のデータソースは「(削除中)」を添え、選べない', async ({ page }) => {
    await openDocuments(page, {
      'GET /sources': jsonResponse(
        sourceListOf([
          sourceListItem({ source_id: 'demo-handbook' }),
          sourceListItem({ source_id: 'demo-old', status: 'deleting' }),
        ]),
      ),
    })

    await sourceField(page).click()
    const deleting = page.getByRole('option', { name: 'demo-old(削除中)' })
    await expect(deleting).toBeVisible()
    await expect(deleting).toHaveClass(/v-list-item--disabled/)
    await deleting.click({ force: true })
    await expect(page).toHaveURL(/source=demo-handbook/)
  })

  test('未選択(ナビから開く・登録 2 件以上): 「データソースを選んでください」+選択肢のリスト(識別子のリンク+登録文書数)。選ぶと表示する', async ({
    page,
  }) => {
    const api = await openDocuments(page, {}, { path: 'documents', waitForPanel: false })

    const state = page.getByTestId('x1-state-no-source')
    await expect(state).toContainText('データソースを選んでください')
    const list = state.getByRole('list', { name: 'データソースの選択' })
    await expect(list.getByRole('listitem')).toHaveCount(2)
    await expect(list.getByRole('listitem').first()).toContainText('1,284 件')
    await expect(page.getByRole('tab')).toHaveCount(0)
    expect(documentRequests(api)).toHaveLength(0)

    await list.getByRole('link', { name: 'demo-handbook' }).click()
    await expect(page).toHaveURL(/\/admin\/documents\?source=demo-handbook$/)
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
  })

  test('未選択でも、セレクトから選べる', async ({ page }) => {
    await openDocuments(
      page,
      { 'GET /sources/demo-wiki/documents': byTab() },
      { path: 'documents', waitForPanel: false },
    )

    await sourceField(page).click()
    await page.getByRole('option', { name: 'demo-wiki', exact: true }).click()
    await expect(page).toHaveURL(/source=demo-wiki/)
  })

  test('登録が 1 件だけ: そのデータソースを自動で選ぶ(履歴を積まない。戻るで文書の確認の前の画面に戻る)', async ({
    page,
  }) => {
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      'GET /sources': jsonResponse(sourceListOf([sourceListItem({ source_id: 'demo-handbook' })])),
      [DOCS]: byTab(),
    })
    await page.goto('sources')
    await page.getByRole('link', { name: '文書の確認' }).click()

    await expect(page).toHaveURL(/\/admin\/documents\?source=demo-handbook$/)
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
    await page.goBack()
    await expect(page).toHaveURL(/\/admin\/sources$/)
  })

  test('登録が 0 件: 「データソースがまだ登録されていません」+「データソースを登録」(S3 へ)', async ({
    page,
  }) => {
    await openDocuments(
      page,
      { 'GET /sources': jsonResponse(sourceList.empty()) },
      {
        path: 'documents',
        waitForPanel: false,
      },
    )

    const state = page.getByTestId('x1-state-no-sources')
    await expect(state).toContainText('データソースがまだ登録されていません')
    await state.getByRole('link', { name: 'データソースを登録' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/new$/)
  })

  test('データソース一覧の取得に失敗(未選択): エラーブロック+再試行', async ({ page }) => {
    let failing = true
    await openDocuments(
      page,
      {
        'GET /sources': () =>
          failing
            ? apiErrorResponse(503, 'unavailable', { retryable: true })
            : jsonResponse(sourceList.normal()),
      },
      { path: 'documents', waitForPanel: false },
    )

    const error = page.getByTestId('x1-state-error')
    await expect(error).toContainText('データソースを取得できません')
    failing = false
    await error.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('x1-state-no-source')).toBeVisible()
  })

  test('データソース一覧の取得に失敗(選択済み): 一覧は出し、選択中の値を選択肢に残す', async ({
    page,
  }) => {
    await openDocuments(page, {
      'GET /sources': apiErrorResponse(503, 'unavailable', { retryable: true }),
    })

    await expect(sourceSelect(page)).toHaveValue('demo-handbook')
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
  })
})

test.describe('X1: 見つかりません(0013 4 章・FMOD-U-9)', () => {
  test('存在しないデータソース(404 source_config_not_found): 「データソースが見つかりません」。タブ・登録文書数を出さず、セレクトで選び直せる', async ({
    page,
  }) => {
    await openDocuments(
      page,
      {
        'GET /sources/ghost/documents': apiErrorResponse(404, 'source_config_not_found'),
      },
      { path: 'documents?source=ghost', waitForPanel: false },
    )

    await expect(page.getByTestId('x1-state-notfound')).toContainText(
      'データソースが見つかりません',
    )
    await expect(page.getByRole('tab')).toHaveCount(0)
    await expect(page.getByRole('tablist')).toHaveCount(0)
    await expect(page.getByTestId('x1-card')).not.toContainText('登録文書数')
    await sourceField(page).click()
    await page.getByRole('option', { name: 'demo-handbook', exact: true }).click()
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
  })

  test('一度表示できたあと、再取得が 404 になったら、前回のタブ・件数・表を残さない(S2・J2 と同じ)', async ({
    page,
  }) => {
    let gone = false
    await openDocuments(page, {
      [DOCS]: (request) =>
        gone ? apiErrorResponse(404, 'source_config_not_found') : byTab()(request),
    })
    await expect(tab(page, /^スキップ/)).toContainText('2')

    gone = true
    await page.getByRole('button', { name: '更新' }).click()

    await expect(page.getByTestId('x1-state-notfound')).toBeVisible()
    await expect(page.getByRole('tab')).toHaveCount(0)
    await expect(page.getByTestId('x1-table-skipped')).toHaveCount(0)
    await expect(page.getByTestId('x1-card')).not.toContainText('登録文書数')
    await expect(page.getByTestId('x1-card')).not.toContainText('データソースの詳細')
  })

  test('source が `.`・`..`(パス値として不正): 取得せず「見つかりません」。別の EP を呼ばない', async ({
    page,
  }) => {
    for (const source of ['..', '.']) {
      const api = await openDocuments(
        page,
        {},
        { path: `documents?source=${source}`, waitForPanel: false },
      )

      await expect(page.getByTestId('x1-state-notfound')).toBeVisible()
      expect(documentRequests(api)).toHaveLength(0)
      expect(api.requests.map((r) => r.path)).not.toContain('/sources/documents')
    }
  })
})

test.describe('J2 から X1 への遷移(登録結果のリンク。jobs 2 章・documents 2 章)', () => {
  const JOB = 'GET /jobs/job-1'

  for (const [label, tabId, apiTab, tabName] of [
    ['スキップ', 'skipped', 'skipped', /^スキップ/],
    ['原本サイズ超過', 'oversize', 'oversize', /^原本サイズ超過/],
    ['エラー(抽出失敗)', 'extract-failed', 'extract_failed', /^抽出失敗/],
  ] as const) {
    test(`登録結果の「${label}」の件数 → 文書の確認(tab=${tabId})。そのタブが選ばれ、API に ${apiTab} で要求する`, async ({
      page,
    }) => {
      const api = await mockApi(page, {
        'GET /meta': jsonResponse(meta.noDashboards()),
        'GET /sources': jsonResponse(sourceList.normal()),
        [JOB]: jsonResponse(jobDetail({ job_id: 'job-1', source_id: 'demo-handbook' })),
        [DOCS]: byTab(),
      })
      await page.goto('jobs/job-1')

      await page.getByTestId('j2-registration').locator(`a[href$="tab=${tabId}"]`).click()

      // スキップは既定のタブなので、URL の正規化で tab が外れる
      await expect(page).toHaveURL(
        tabId === 'skipped'
          ? /\/admin\/documents\?source=demo-handbook$/
          : new RegExp(`/admin/documents\\?source=demo-handbook&tab=${tabId}$`),
      )
      await expect(tab(page, tabName)).toHaveAttribute('aria-selected', 'true')
      await expect.poll(() => lastQuery(api)).toMatchObject({ tab: apiTab })
    })
  }

  test('登録結果の「文書の確認」リンク(タブ指定なし)は、スキップのタブを開く', async ({ page }) => {
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      'GET /sources': jsonResponse(sourceList.normal()),
      [JOB]: jsonResponse(jobDetail({ job_id: 'job-1', source_id: 'demo-handbook' })),
      [DOCS]: byTab(),
    })
    await page.goto('jobs/job-1')

    await page.getByRole('link', { name: /文書の確認\)$/ }).click()
    await expect(page).toHaveURL(/\/admin\/documents\?source=demo-handbook$/)
    await expect(tab(page, /^スキップ/)).toHaveAttribute('aria-selected', 'true')
  })
})

test.describe('X1: 幅ごとの見え方(documents 10 章)', () => {
  async function horizontalOverflow(page: Page): Promise<boolean> {
    return page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    )
  }

  for (const width of [1280, 1024, 840, 768, 375] as const) {
    test(`${width}px: ページ全体の横スクロールがない(4 つのタブすべてで)`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await openDocuments(page)

      for (const name of [/^スキップ/, /^抽出失敗/, /^原本サイズ超過/, /^要約未生成/]) {
        // 375px はタブの列だけを横にスクロールできる。クリックで選ぶ前に画面内へ寄せる
        await tab(page, name).scrollIntoViewIfNeeded()
        await tab(page, name).click()
        await expect(tab(page, name)).toHaveAttribute('aria-selected', 'true')
        await expect(page.getByRole('tabpanel')).toBeVisible()
        expect(await horizontalOverflow(page)).toBe(false)
      }
    })
  }

  test('1280px(1145px 以上): 表は全列+補足行(文書の下に回数・連続・ジョブ)。サイドバー常時', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page)

    const table = page.getByTestId('x1-table-skipped')
    await expect(table.locator('thead th')).toHaveText([
      '文書',
      '理由',
      '既存・新規',
      '初回 / 直近',
    ])
    const firstRow = table.locator('tbody tr').first()
    await expect(firstRow.locator('.skipped-document-cell__sub')).toContainText(
      '試行 3 回 · 連続 5 回 ·',
    )
    await expect(firstRow).toContainText('初回')
    await expect(page.getByRole('navigation', { name: 'メインメニュー' })).toBeVisible()
  })

  test('1024px(840〜1144px): 見出しは「直近」。初回の行・既存・新規の補足文(見える文言)を省く(読み上げ用に残す)。タブの余白は 10px', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1024, height: 900 })
    await openDocuments(page)

    const table = page.getByTestId('x1-table-skipped')
    await expect(table.locator('thead th')).toHaveText(['文書', '理由', '既存・新規', '直近'])
    const firstRow = table.locator('tbody tr').first()
    await expect(firstRow).not.toContainText('初回')
    await expect(firstRow.locator('.existence-cell__note')).toHaveText('古い内容で検索に残る')
    // 視覚的に隠す(1px 角)。読み上げには残る
    const noteBox = await firstRow.locator('.existence-cell__note').boundingBox()
    expect(noteBox?.width ?? 0).toBeLessThanOrEqual(1)
    expect(await tab(page, /^スキップ/).evaluate((el) => getComputedStyle(el).paddingLeft)).toBe(
      '10px',
    )
  })

  test('1024px: 抽出失敗・要約未生成は形式を文書の補足行へ移す', async ({ page }) => {
    await page.setViewportSize({ width: 1024, height: 900 })
    await openDocuments(page, {}, { path: 'documents?source=demo-handbook&tab=extract-failed' })

    const table = page.getByTestId('x1-table-extract-failed')
    await expect(table.locator('thead th')).toHaveText(['文書', 'サイズ', '更新日', '存在確認日時'])
    await expect(
      table.locator('tbody tr').first().locator('.titled-document-cell__sub'),
    ).toHaveText('application/pdf')
  })

  test('1280px: タブの余白は 16px', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page)

    expect(await tab(page, /^スキップ/).evaluate((el) => getComputedStyle(el).paddingLeft)).toBe(
      '16px',
    )
  })

  test('768px(840px 未満): ナビはドロワー。行を積み、ラベル付きで全項目(回数・ジョブも)を出す。補足行は出さない', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 768, height: 900 })
    await openDocuments(page)

    // 閉じている間のドロワーは inert(フォーカスも読み上げも届かない)
    await expect(page.getByRole('navigation', { name: 'メインメニュー' })).toHaveAttribute(
      'inert',
      '',
    )
    const firstRow = page.getByTestId('x1-table-skipped').locator('tbody tr').first()
    for (const label of ['文書', '理由', '既存・新規', '回数', '初回 / 直近', 'ジョブ']) {
      await expect(firstRow).toContainText(label)
    }
    await expect(firstRow.locator('.skipped-document-cell__sub')).toHaveCount(0)
  })

  test('375px: タブが収まらないため、タブの列だけを横にスクロールできる。操作できる要素は高さ 44px 以上', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openDocuments(page)

    // 末尾のタブへ移る(列が横にスクロールして画面内に入る)
    await tab(page, /^要約未生成/).scrollIntoViewIfNeeded()
    await tab(page, /^要約未生成/).click()
    await expect(tab(page, /^要約未生成/)).toHaveAttribute('aria-selected', 'true')
    const box = await tab(page, /^要約未生成/).boundingBox()
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(44)
    expect(box ? box.x + box.width : 0).toBeLessThanOrEqual(375 + 1)
    const updateButton = await page.getByRole('button', { name: '更新' }).boundingBox()
    expect(updateButton?.height ?? 0).toBeGreaterThanOrEqual(44)
  })
})

test.describe('X1: 読み取り専用(documents 1 章)', () => {
  test('データを変更する操作はない(更新ボタンは再取得だけ)。GET 以外の API を呼ばない', async ({
    page,
  }) => {
    const api = await openDocuments(page)

    await page.getByRole('button', { name: '更新' }).click()
    await expect.poll(() => documentRequests(api).length).toBeGreaterThanOrEqual(2)
    expect(api.requests.every((request) => request.method === 'GET')).toBe(true)
    await expect(page.locator('.page-actions')).toHaveCount(0)
  })

  test('初期表示で二重に取得しない(表の @update:options の初期発火を使わない。FARC-U-2)。タブを切り替えた取得も 1 回', async ({
    page,
  }) => {
    const api = await openDocuments(page)
    await page.waitForTimeout(300)
    expect(documentRequests(api)).toHaveLength(1)

    await tab(page, /^抽出失敗/).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    await page.waitForTimeout(300)
    expect(documentRequests(api)).toHaveLength(2)
  })

  test('更新ボタンは手動のみ。自動更新・フォーカスでの再取得はしない', async ({ page }) => {
    const api = await openDocuments(page)
    const before = documentRequests(api).length

    await page.evaluate(() => window.dispatchEvent(new Event('focus')))
    await page.waitForTimeout(300)
    expect(documentRequests(api).length).toBe(before)
  })
})
