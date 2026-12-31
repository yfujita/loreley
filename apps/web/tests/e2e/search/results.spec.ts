// 結果の表示・状態・ページング(UI 5.6〜5.9)。URL・履歴・フォーカス・スクロールは、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { apiError, mockSearchApi, type SearchApiTable } from '../../support/search/mockApi'
import { E2E_SEARCH_BASE_URL } from '../../support/shared/e2eServer'
import { expect, test } from '../../support/shared/e2eTest'

/** `offset` に合わせたページを返す。 */
const paged =
  (total: number): SearchApiTable['documents'] =>
  (searchParams) => ({
    body: searchResults.page(Number(searchParams.get('offset') ?? 0), total),
  })

const keywordInput = (page: Page) => page.getByRole('searchbox', { name: 'キーワード' })
const countHeading = (page: Page, keyword: string) =>
  page.getByRole('heading', { level: 2, name: `「${keyword}」の検索結果` })
const pageButton = (page: Page, number: number) =>
  page.getByRole('button', { name: `${number}ページ目に移動`, exact: true })
const rows = (page: Page) => page.getByTestId('q1-results').getByRole('article')
const retryButton = (page: Page) => page.getByRole('button', { name: '再試行' })
const errorBlock = (page: Page) => page.getByTestId('q1-state-error')

async function openWith(page: Page, path: string, table: SearchApiTable) {
  const api = await mockSearchApi(page, { sources: { body: sources.list() }, ...table })
  await page.goto(path)
  return api
}

test('ページの移動で URL が変わり、件数行の見出しへフォーカスする。「戻る」で前のページと前の条件に戻る', async ({
  page,
}) => {
  await openWith(page, './', { documents: paged(25) })
  await keywordInput(page).fill('a')
  await keywordInput(page).press('Enter')
  await expect(rows(page)).toHaveCount(10)

  await pageButton(page, 3).click()

  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=a&page=3`)
  await expect(rows(page)).toHaveCount(5)
  await expect(countHeading(page, 'a')).toBeFocused()
  await expect(countHeading(page, 'a')).toBeInViewport()
  await expect(page.getByRole('status').filter({ hasText: '25 件' })).toContainText(
    '21 から 25 件目',
  )
  await expect(page.getByRole('button', { name: '現在のページ、ページ 3' })).toHaveAttribute(
    'aria-current',
    'page',
  )

  await page.goBack()
  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=a`)
  await expect(rows(page).first()).toContainText('手順書 1')

  await page.goBack()
  await expect(page).toHaveURL(E2E_SEARCH_BASE_URL)
  await expect(page.getByTestId('q1-state-idle')).toBeVisible()
})

test('ページの移動の取得中に「戻る」をしたら、後の取得が終わってもフォーカスを移さない', async ({
  page,
}) => {
  let release = () => {}
  const released = new Promise<void>((resolve) => {
    release = resolve
  })
  await openWith(page, './?q=a', {
    documents: async (searchParams) => {
      const offset = Number(searchParams.get('offset') ?? 0)
      if (offset > 0) await released
      return { body: searchResults.page(offset, 25) }
    },
  })
  await expect(rows(page)).toHaveCount(10)
  await pageButton(page, 2).click()
  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=a&page=2`)

  await page.goBack()
  await expect(page.getByRole('button', { name: '現在のページ、ページ 1' })).toBeVisible()
  await expect(countHeading(page, 'a')).not.toBeFocused()

  await page.goForward()
  release()

  await expect(rows(page).first()).toContainText('手順書 11')
  await expect(countHeading(page, 'a')).not.toBeFocused()
})

test('URL の範囲外の `page` は、履歴を積まずに最後のページへ置き換えて案内する', async ({
  page,
}) => {
  await openWith(page, './', { documents: paged(25) })

  await page.goto('./?q=a&page=9')

  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=a&page=3`)
  await expect(page.getByTestId('q1-notice-out-of-range')).toContainText(
    '指定のページ(9 ページ目)はないため、最後のページ(3 ページ目)を表示しています。',
  )
  await expect(rows(page)).toHaveCount(5)
  await page.goBack()
  await expect(page).toHaveURL(E2E_SEARCH_BASE_URL)
})

test('URL のデータソースが 51 件以上なら、先頭の 50 件で検索して案内する', async ({ page }) => {
  const query = Array.from({ length: 51 }, (_, i) => `source=s${String(i).padStart(2, '0')}`)
  const api = await openWith(page, `./?${query.join('&')}`, { documents: paged(25) })

  await expect(page.getByTestId('q1-notice-url-sources')).toBeVisible()
  await expect(rows(page)).toHaveCount(10)
  expect(api.requests.documents[0]?.getAll('source_ids')).toHaveLength(50)
})

test('URL のキーワードが長すぎるときは、検索せず入力欄にエラーを出す', async ({ page }) => {
  const api = await openWith(page, `./?q=${'a'.repeat(101)}`, {})

  await expect(keywordInput(page)).toHaveAttribute('aria-invalid', 'true')
  await expect(page.getByRole('search')).toContainText('いまは 101 文字')
  await expect(page.getByRole('heading', { level: 2 })).toHaveCount(0)
  expect(api.requests.documents).toHaveLength(0)
})

test('0 件のときは状態ブロックを出し、選択を外して検索し直せる', async ({ page }) => {
  const api = await openWith(page, './?q=a&source=demo-handbook', {
    documents: { body: searchResults.noMatches() },
  })
  const empty = page.getByTestId('q1-state-empty')
  await expect(empty).toContainText('条件に合う文書は見つかりませんでした')
  await expect(page.getByTestId('q1-pagination')).toHaveCount(0)

  await empty.getByRole('button', { name: 'データソースの選択を外す' }).click()

  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=a`)
  await expect(page.getByRole('button', { name: 'データソースを選ぶ' })).toBeFocused()
  expect(api.requests.documents).toHaveLength(2)
})

test('データソースが未登録なら、未入力の案内の代わりに状態ブロックを出す', async ({ page }) => {
  await openWith(page, './', { sources: { body: sources.none() } })

  await expect(page.getByTestId('q1-state-no-sources')).toBeVisible()
  await expect(page.getByTestId('q1-state-idle')).toHaveCount(0)
})

for (const { failure, response, title } of [
  {
    failure: '503 の失敗',
    response: apiError(503, 'unavailable', true),
    title: '検索サービスが一時的に利用できません',
  },
  {
    failure: 'Nginx の HTML の 504 の失敗',
    response: { status: 504, html: '<html><body>504 Gateway Time-out</body></html>' },
    title: 'サーバーの応答がありません',
  },
  { failure: '通信断の失敗', response: 'network-error', title: 'サーバーに接続できません' },
] as const) {
  test(`${failure}を出し、「再試行」で結果を出して件数行へフォーカスする`, async ({ page }) => {
    const api = await openWith(page, './?q=a', { documents: response })
    await expect(errorBlock(page)).toHaveRole('alert')
    await expect(errorBlock(page)).toContainText(title)
    api.respond({ documents: paged(25) })

    await retryButton(page).click()

    await expect(rows(page)).toHaveCount(10)
    await expect(countHeading(page, 'a')).toBeFocused()
  })
}

test('再試行が再試行できない失敗で終わったら、件数行へフォーカスする', async ({ page }) => {
  const api = await openWith(page, './?q=a', { documents: apiError(503, 'unavailable', true) })
  await expect(errorBlock(page)).toBeVisible()
  api.respond({ documents: apiError(400, 'invalid_request') })

  await retryButton(page).press('Enter')

  await expect(retryButton(page)).toHaveCount(0)
  await expect(countHeading(page, 'a')).toBeFocused()
})

test('再試行を送っている間は、ボタンにフォーカスを残し、もう一度押しても送らない', async ({
  page,
}) => {
  const api = await openWith(page, './?q=a', { documents: apiError(503, 'unavailable', true) })
  await expect(errorBlock(page)).toBeVisible()
  api.respond({ documents: 'hang' })

  await retryButton(page).press('Enter')
  const sending = page.getByRole('button', { name: '再試行しています' })
  await expect(sending).toHaveAttribute('aria-disabled', 'true')
  await sending.press('Enter')

  await expect(sending).toBeFocused()
  expect(api.requests.documents).toHaveLength(2)
})

test('開ける `url` のタイトルだけを、新しいタブで開くリンクにする', async ({ page, context }) => {
  // 外部には出さない。
  await context.route('https://wiki.example.com/**', (route) =>
    route.fulfill({ contentType: 'text/html; charset=utf-8', body: '<title>原文の見本</title>' }),
  )
  await openWith(page, './?q=a', { documents: { body: searchResults.mixed() } })

  // Chromium は、視覚的に隠した(位置指定した)要素の前に空白を入れて名前を作る。
  const link = page.getByRole('link', { name: /^経費精算の手順 ?\(別タブで開く\)$/ })
  await expect(link).toHaveAttribute('href', 'https://wiki.example.com/pages/1001')
  await expect(link).toHaveAttribute('target', '_blank')
  await expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  await expect(page.getByTestId('q1-results').getByRole('link')).toHaveCount(1)
  await expect(page.getByRole('article', { name: '経費精算の手順', exact: true })).toBeVisible()

  const opened = context.waitForEvent('page')
  await link.click()
  await expect(await opened).toHaveTitle('原文の見本')
})

test('検索後のロゴを押すと、条件と未実行の入力が消えた検索のトップへ移り、「戻る」で結果に戻る', async ({
  page,
}) => {
  await openWith(page, './?q=a&page=2', { documents: paged(25) })
  await expect(rows(page)).toHaveCount(10)
  await keywordInput(page).fill('未実行の入力')

  const logoLink = page.getByRole('link', { name: /Loreley.*トップページへ戻る/ })
  expect((await logoLink.boundingBox())!.height).toBeGreaterThanOrEqual(44)
  await logoLink.click()

  await expect(page).toHaveURL(E2E_SEARCH_BASE_URL)
  await expect(page.getByTestId('q1-state-idle')).toBeVisible()
  await expect(keywordInput(page)).toHaveValue('')
  await expect(page.getByRole('link', { name: /トップページへ戻る/ })).toHaveCount(0)

  await page.goBack()
  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=a&page=2`)
  await expect(rows(page)).toHaveCount(10)
})
