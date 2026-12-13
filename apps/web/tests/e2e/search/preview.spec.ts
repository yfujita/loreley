// 本文プレビュー(UI 6 章)。フォーカスの戻り・Tab の順・固定する見出し・全画面・「戻る」は、実ブラウザで確かめる。
import type { Locator, Page } from '@playwright/test'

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
  // 「閉じる」の Shift+Tab は見出しに戻り、そこからの Shift+Tab は末尾の操作へ回る。
  await page.keyboard.press('Shift+Tab')
  await expect(heading(page)).toBeFocused()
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

/** データソース ID(最大 256 文字)・タイトル・URL・パスが、どれも長い文書。 */
const LONG_VALUES = {
  source_id: `demo-${'handbook'.repeat(25)}`,
  title: '長いタイトルの見本です。'.repeat(30),
  url: `https://wiki.example.com/${'segment/'.repeat(40)}`,
  path: `/archive/${'directory-name/'.repeat(24)}manual.md`,
}
const longHeader: SearchApiTable = {
  documents: {
    body: {
      ...searchResults.mixed(),
      items: [{ ...searchResults.mixed().items[0], ...LONG_VALUES }],
    },
  },
  document: {
    body: { ...documentContent.firstPage(), ...LONG_VALUES, content: LONG_LINES },
  },
}

for (const viewport of [
  { width: 320, height: 568 },
  { width: 375, height: 667 },
  { width: 640, height: 400 },
]) {
  test.describe(`${viewport.width}×${viewport.height} の長い見出し`, () => {
    test.use({ viewport })

    test('見出し部分だけがキーボードでスクロールし、「閉じる」と本文の領域が残る', async ({
      page,
    }) => {
      await mockSearchApi(page, { sources: { body: sources.list() }, ...longHeader })
      await page.goto('./?q=a')
      await page.getByRole('button', { name: /^本文をプレビュー/ }).click()
      await expect(heading(page)).toBeFocused()
      await waitForOpenAnimation(page)
      // 見出しを囲む領域が、スクロールする。
      const meta = heading(page).locator('xpath=..')
      const updated = dialog(page).locator('.document-origin__updated')

      const regionBox = await region(page).boundingBox()
      expect(regionBox?.height).toBeGreaterThanOrEqual(viewport.height * 0.3)
      await expect(closeButton(page)).toBeInViewport({ ratio: 1 })
      const closeBox = await closeButton(page).boundingBox()
      // 下を文字が通るので、ボタンは地の色を持つ。
      await expect(closeButton(page)).toHaveCSS('background-color', 'rgb(255, 255, 255)')
      await expect(updated).not.toBeInViewport()

      await page.keyboard.press('ArrowDown')
      await expect.poll(() => meta.evaluate((element) => element.scrollTop)).toBeGreaterThan(0)
      const distanceToBottom = () =>
        meta.evaluate((element) => element.scrollHeight - element.clientHeight - element.scrollTop)
      // 矢印キーのスクロールが動いている間の「End」は取りこぼすことがあるので、末尾に届くまで押し直す。
      await expect(async () => {
        await page.keyboard.press('End')
        await expect.poll(distanceToBottom, { timeout: 2000 }).toBeLessThan(1)
      }).toPass()
      // 更新日は、600px 以上では長い所在の行の中ほどに並ぶ(末尾ではない)。スクロールの範囲の中にあることを確かめる。
      await updated.evaluate((element) => element.scrollIntoView({ block: 'nearest' }))
      await expect(updated).toBeInViewport({ ratio: 1 })
      expect(await closeButton(page).boundingBox()).toEqual(closeBox)
      expect(await cardOverflow(page)).toBe(0)
      expect(await meta.evaluate((element) => element.scrollWidth - element.clientWidth)).toBe(0)
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(viewport.width)
      // スクロールする領域は、見出しから「閉じる」・本文へ進む Tab の順を変えない。
      await page.keyboard.press('Tab')
      await expect(closeButton(page)).toBeFocused()
      await page.keyboard.press('Tab')
      await expect(region(page)).toBeFocused()
      await page.keyboard.press('Shift+Tab')
      await expect(closeButton(page)).toBeFocused()
      // Tab で離れた後も、キーボードで見出しに戻ってスクロールできる。
      await meta.evaluate((element) => (element.scrollTop = 0))
      await page.keyboard.press('Shift+Tab')
      await expect(heading(page)).toBeFocused()
      await page.keyboard.press('ArrowDown')
      await expect.poll(() => meta.evaluate((element) => element.scrollTop)).toBeGreaterThan(0)
      // 上に何かが重なっていれば、押せずに失敗する。
      await closeButton(page).click()
      await expect(dialog(page)).toHaveCount(0)
    })
  })
}

for (const { viewport, padding, closeSize } of [
  {
    viewport: { width: 1280, height: 800 },
    padding: { top: 16, right: 16, left: 24 },
    closeSize: 36,
  },
  { viewport: { width: 375, height: 667 }, padding: { top: 8, right: 8, left: 16 }, closeSize: 44 },
]) {
  test.describe(`${viewport.width}px の通常の長さの見出し`, () => {
    test.use({ viewport })

    test('スクロールせず、出典は全幅のまま', async ({ page }) => {
      await openPreview(page)
      const head = dialog(page).locator('.preview__head')
      const boxOf = async (target: Locator) => (await target.boundingBox())!
      const headBox = await boxOf(head)
      const titleBox = await boxOf(heading(page))
      const closeBox = await boxOf(closeButton(page))
      const originBox = await boxOf(dialog(page).locator('.document-origin'))
      const innerWidth = headBox.width - padding.left - padding.right

      expect(titleBox.x - headBox.x).toBeCloseTo(padding.left, 0)
      expect(titleBox.y - headBox.y).toBeCloseTo(padding.top, 0)
      expect(titleBox.width).toBeCloseTo(innerWidth - 12 - closeSize, 0)
      expect(titleBox.height).toBeCloseTo(closeSize, 0)
      expect(headBox.x + headBox.width - (closeBox.x + closeBox.width)).toBeCloseTo(
        padding.right,
        0,
      )
      expect(closeBox.y - headBox.y).toBeCloseTo(padding.top, 0)
      expect(originBox.x - headBox.x).toBeCloseTo(padding.left, 0)
      expect(originBox.y - (titleBox.y + titleBox.height)).toBeCloseTo(4, 0)
      expect(originBox.width).toBeCloseTo(innerWidth, 0)
      // 出典の下は、余白の 12px と境界線の 1px。
      expect(headBox.y + headBox.height - (originBox.y + originBox.height)).toBeCloseTo(13, 0)
      expect(
        await heading(page)
          .locator('xpath=..')
          .evaluate((element) => element.scrollHeight - element.clientHeight),
      ).toBe(0)
    })
  })
}

/** 2 ページ目の応答を、`release` を呼ぶまで待たせる。 */
function heldSecondPage(total: number) {
  let release = () => {}
  const released = new Promise<void>((resolve) => {
    release = resolve
  })
  const documents: SearchApiTable['documents'] = async (searchParams) => {
    const offset = Number(searchParams.get('offset') ?? 0)
    if (offset > 0) await released
    return { body: searchResults.page(offset, total) }
  }
  return { documents, release }
}

test('ページの移動の取得が開いている間に終わっても、フォーカスは中に残り、閉じた後に件数行の見出しへ移す', async ({
  page,
}) => {
  const { documents, release } = heldSecondPage(25)
  await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents,
    document: twoPages,
  })
  await page.goto('./?q=a')
  const rows = page.getByTestId('q1-results').locator('article')
  await page.getByRole('button', { name: '2ページ目に移動', exact: true }).click()
  await page.getByRole('button', { name: '本文をプレビュー (手順書 1)', exact: true }).click()
  await expect(heading(page)).toBeFocused()

  release()

  await expect(rows.first()).toContainText('手順書 11')
  await expect(heading(page)).toBeFocused()

  await page.keyboard.press('Escape')

  await expect(dialog(page)).toHaveCount(0)
  const countHeading = page.getByRole('heading', { level: 2, name: '「a」の検索結果' })
  await expect(countHeading).toBeFocused()
  await expect(countHeading).toBeInViewport()
})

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
