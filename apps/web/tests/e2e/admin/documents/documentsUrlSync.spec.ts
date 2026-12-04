// X1 文書の確認の E2E(API はモック。documents 1〜11 章・E 5.5・5.6)。URL の条件との同期と、タブ移動時のスクロールを確かめる。
import { jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { E2E_BASE_URL } from '../../../support/shared/e2eServer'
import { documents, manyDocuments } from '../../../support/admin/fixtures/documents'
import {
  DOCS,
  byTab,
  documentRequests,
  lastQuery,
  openDocuments,
  queryOf,
  tab,
} from './documentsHelpers'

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
