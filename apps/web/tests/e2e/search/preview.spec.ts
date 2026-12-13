// 本文プレビュー(UI 6 章)。フォーカスの戻り・Tab の順・固定する見出し・全画面・「戻る」は、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import { documentContent } from '../../support/search/fixtures/documentContent'
import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { apiError, mockSearchApi, type SearchApiTable } from '../../support/search/mockApi'
import { E2E_SEARCH_BASE_URL } from '../../support/shared/e2eServer'
import { expect, test } from '../../support/shared/e2eTest'

/** `offset` に合わせて、先頭か続きを返す。 */
const twoPages: SearchApiTable['document'] = (searchParams) => ({
  body:
    searchParams.get('offset') === '0' ? documentContent.firstPage() : documentContent.lastPage(),
})

/** 本文の領域に収まらない長さの先頭(続きあり)と、その続き。 */
const LONG_LINES = 'これは長い本文の見本の行です。\n'.repeat(80)
const longPages: SearchApiTable['document'] = (searchParams) => {
  const isFirst = searchParams.get('offset') === '0'
  const offset = Number(searchParams.get('offset'))
  return {
    body: {
      ...documentContent.firstPage(),
      content: LONG_LINES,
      offset,
      length: LONG_LINES.length,
      total_length: LONG_LINES.length * 3,
      next_offset: isFirst ? LONG_LINES.length : LONG_LINES.length * 2,
    },
  }
}

const opener = (page: Page) =>
  page.getByRole('button', { name: '本文をプレビュー (経費精算の手順)' })
const dialog = (page: Page) => page.getByTestId('dlg-preview')
const heading = (page: Page) => dialog(page).getByRole('heading', { level: 2 })
const closeButton = (page: Page) => dialog(page).getByRole('button', { name: '閉じる' })
const region = (page: Page) => dialog(page).getByRole('region', { name: '本文' })
const content = (page: Page) => page.getByTestId('q2-content')
const loadMore = (page: Page) => page.getByTestId('q2-load-more')

/** カードのはみ出し。0 でなければ、フォーカスの移動などで見出しごとずれる。 */
const cardOverflow = (page: Page) =>
  dialog(page)
    .locator('.v-card')
    .evaluate((card) => card.scrollHeight - card.clientHeight)

/**
 * 開く動き(拡大)の途中は、中の要素の位置が動く。負荷が高いと、動きが終わる前に見出しへフォーカスが移るので、
 * 位置を測るテストのために、動きの終わりまで待つ。
 */
async function waitForOpenAnimation(page: Page) {
  const overlayContent = dialog(page).locator('.v-overlay__content')
  await expect
    .poll(() => overlayContent.evaluate((element) => element.getAnimations().length))
    .toBe(0)
}

async function openPreview(page: Page, table: SearchApiTable = {}) {
  const api = await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.mixed() },
    document: twoPages,
    ...table,
  })
  await page.goto('./?q=a')
  await opener(page).click()
  await expect(heading(page)).toBeFocused()
  await waitForOpenAnimation(page)
  return api
}

test('開くと見出しにフォーカスし、続きを読み込んで最後まで表示する。URL は変えない', async ({
  page,
}) => {
  const api = await openPreview(page)
  await expect(page.getByRole('dialog', { name: '経費精算の手順' })).toBeVisible()
  await expect(content(page)).toHaveText(documentContent.firstPage().content, {
    useInnerText: true,
  })
  await expect(heading(page)).toHaveCSS('color', 'rgb(26, 13, 171)')
  await expect(heading(page).getByRole('link')).toHaveCount(0)

  await loadMore(page).press('Enter')

  await expect(content(page)).toContainText('2. 申請書に金額を書きます。')
  await expect(loadMore(page)).toHaveCount(0)
  await expect(dialog(page)).toContainText('本文の終わりです')
  await expect(region(page)).toBeFocused()
  expect(api.requests.document.map((params) => params.get('offset'))).toEqual([
    '0',
    String(documentContent.firstPage().next_offset),
  ])
  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=a`)
})

test('見出しは固定して本文だけがスクロールし、続きを足しても読んでいた位置と、ボタンのフォーカスを保つ', async ({
  page,
}) => {
  await openPreview(page, { document: longPages })
  const headingTop = (await heading(page).boundingBox())?.y
  await loadMore(page).focus()
  const scrollTop = await region(page).evaluate((element) => element.scrollTop)
  expect(scrollTop).toBeGreaterThan(0)

  await loadMore(page).press('Enter')

  await expect(dialog(page).getByRole('status')).toContainText('続きを読み込みました')
  await expect(loadMore(page)).toBeFocused()
  expect(await region(page).evaluate((element) => element.scrollTop)).toBe(scrollTop)
  expect((await heading(page).boundingBox())?.y).toBe(headingTop)
  expect(await cardOverflow(page)).toBe(0)
})

test('Tab は閉じる → 本文 → 末尾の操作を回り、見出しからの Shift+Tab は末尾の操作へ移る', async ({
  page,
}) => {
  await openPreview(page)

  await page.keyboard.press('Shift+Tab')
  await expect(loadMore(page)).toBeFocused()

  for (const next of [closeButton(page), region(page), loadMore(page), closeButton(page)]) {
    await page.keyboard.press('Tab')
    await expect(next).toBeFocused()
  }
  await page.keyboard.press('Shift+Tab')
  await expect(loadMore(page)).toBeFocused()
})

for (const [way, close] of [
  ['×', (page: Page) => closeButton(page).click()],
  ['Esc', (page: Page) => page.keyboard.press('Escape')],
  ['背面のクリック', (page: Page) => page.mouse.click(5, 5)],
] as const) {
  test(`${way}で閉じると、開いたボタンへフォーカスが戻り、開き直すと先頭から読む`, async ({
    page,
  }) => {
    const api = await openPreview(page)
    await loadMore(page).click()
    await expect(loadMore(page)).toHaveCount(0)

    await close(page)

    await expect(dialog(page)).toHaveCount(0)
    await expect(opener(page)).toBeFocused()
    await opener(page).press('Enter')
    await expect(loadMore(page)).toBeVisible()
    expect(api.requests.document.map((params) => params.get('offset')).at(-1)).toBe('0')
  })
}

test('「戻る」は前の条件に戻り、ダイアログを閉じる', async ({ page }) => {
  await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.mixed() },
    document: twoPages,
  })
  await page.goto('./')
  const keyword = page.getByRole('searchbox', { name: 'キーワード' })
  await keyword.fill('a')
  await keyword.press('Enter')
  await opener(page).click()
  await expect(heading(page)).toBeFocused()

  await page.goBack()

  await expect(page).toHaveURL(E2E_SEARCH_BASE_URL)
  await expect(dialog(page)).toHaveCount(0)
  await expect(page.locator('[data-view]')).toHaveAttribute('data-view', 'idle')
})

test('404 は見つからない表示にし、再試行を出さない', async ({ page }) => {
  await openPreview(page, { document: apiError(404, 'document_not_found') })

  const block = page.getByTestId('q2-state-notfound')
  await expect(block).toHaveRole('alert')
  await expect(block).toContainText('この文書は削除されたか、見つかりません')
  await expect(block).toContainText('HTTP 404(document_not_found)')
  await expect(block.getByRole('button')).toHaveCount(0)
})

test('最初の読み込みの失敗は「再試行」で取り直し、見出しへフォーカスする', async ({ page }) => {
  const api = await openPreview(page, { document: apiError(503, 'unavailable', true) })
  const block = page.getByTestId('q2-state-error')
  await expect(block).toContainText('検索サービスが一時的に利用できません')
  api.respond({ document: 'hang' })

  await block.getByRole('button', { name: '再試行' }).press('Enter')
  const sending = block.getByRole('button', { name: '再試行しています' })
  await expect(sending).toBeFocused()
  await sending.press('Enter')
  expect(api.requests.document).toHaveLength(2)

  // 送信中の要求は返らないので、閉じて開き直し、失敗からの成功を確かめる。
  await closeButton(page).click()
  api.respond({ document: apiError(503, 'unavailable', true) })
  await opener(page).click()
  await expect(block).toBeVisible()
  api.respond({ document: twoPages })
  await block.getByRole('button', { name: '再試行' }).click()

  await expect(content(page)).toBeVisible()
  await expect(heading(page)).toBeFocused()
})

test('続きの失敗は本文を残し、「再試行」で同じ位置から読む', async ({ page }) => {
  const api = await openPreview(page)
  api.respond({ document: { status: 502, html: '<html><body>502 Bad Gateway</body></html>' } })

  await loadMore(page).press('Enter')

  const failure = page.getByTestId('q2-more-error')
  await expect(failure).toHaveRole('alert')
  await expect(failure).toContainText('続きを読み込めませんでした')
  await expect(failure).toContainText('HTTP 502')
  await expect(content(page)).toContainText('1. 領収書を用意します。')
  await expect(page.getByTestId('q2-state-error')).toHaveCount(0)
  const retry = failure.getByRole('button', { name: '再試行' })
  await expect(retry).toBeFocused()
  api.respond({ document: twoPages })

  await retry.press('Enter')

  await expect(content(page)).toContainText('2. 申請書に金額を書きます。')
  await expect(failure).toHaveCount(0)
  await expect(region(page)).toBeFocused()
})

for (const viewport of [
  { width: 1280, height: 800 },
  { width: 375, height: 667 },
]) {
  test.describe(`${viewport.width}px の続きの失敗`, () => {
    test.use({ viewport })

    // 末尾まで読んだ位置で押す。ボタンより背の高いエラーの表示は、送らなければ表示域の下に出る。
    async function failToLoadMore(page: Page, failed: SearchApiTable) {
      const api = await openPreview(page, { document: longPages })
      await region(page).evaluate((element) => element.scrollTo(0, element.scrollHeight))
      api.respond(failed)
      await loadMore(page).press('Enter')
      return page.getByTestId('q2-more-error')
    }

    test('エラーの文と「再試行」が見えるところまで、本文をスクロールする', async ({ page }) => {
      const failure = await failToLoadMore(page, { document: { status: 502, html: '' } })
      const retry = failure.getByRole('button', { name: '再試行' })

      await expect(retry).toBeFocused()
      await expect(failure).toBeInViewport({ ratio: 1 })
      await expect(retry).toBeInViewport({ ratio: 1 })

      // 再試行も失敗したときは、その間に読み返していても、もう一度見える位置へ送る。
      await region(page).evaluate((element) => element.scrollTo(0, 0))
      await expect(retry).not.toBeInViewport()
      await retry.press('Enter')
      await expect(retry).toBeInViewport({ ratio: 1 })
      await expect(failure).toBeInViewport({ ratio: 1 })
    })

    test('再試行できない失敗も、エラーの表示が切れない', async ({ page }) => {
      const failure = await failToLoadMore(page, {
        document: apiError(404, 'document_not_found'),
      })

      await expect(region(page)).toBeFocused()
      await expect(failure).toBeInViewport({ ratio: 1 })
    })
  })
}

test.describe('375px', () => {
  test.use({ viewport: { width: 375, height: 667 } })

  test('全画面で開き、本文だけがスクロールする', async ({ page }) => {
    await openPreview(page, { document: longPages })
    const card = dialog(page).locator('.v-card')

    await expect.poll(() => card.boundingBox()).toEqual({ x: 0, y: 0, width: 375, height: 667 })
    await expect(card).toHaveCSS('border-radius', '0px')
    const closeSize = await closeButton(page).boundingBox()
    expect(closeSize).toMatchObject({ width: 44, height: 44 })
    await region(page).evaluate((element) => element.scrollTo(0, element.scrollHeight))
    await expect(heading(page)).toBeInViewport()
    await expect(loadMore(page)).toBeInViewport()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375)
  })
})
