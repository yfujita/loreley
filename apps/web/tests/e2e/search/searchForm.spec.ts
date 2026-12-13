// 検索フォームと画面の形(UI v0.2 4・5.3)。暗黙の送信・フォーカス・実際の寸法は、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { mockSearchApi } from '../../support/search/mockApi'
import { E2E_SEARCH_BASE_URL } from '../../support/shared/e2eServer'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'

const keywordInput = (page: Page) => page.getByRole('searchbox', { name: 'キーワード' })
const searchButton = (page: Page) => page.getByRole('button', { name: '検索', exact: true })
const shell = (page: Page) => page.locator('[data-view]')

const mockAll = (page: Page) =>
  mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.mixed() },
  })

for (const [way, run] of [
  ['「検索」のクリック', (page: Page) => searchButton(page).click()],
  ['入力欄の Enter キー', (page: Page) => keywordInput(page).press('Enter')],
] as const) {
  test(`${way}で検索でき、検索後の形になる`, async ({ page }) => {
    const api = await mockAll(page)
    await page.goto('./')
    await expect(shell(page)).toHaveAttribute('data-view', 'idle')

    await keywordInput(page).fill('経費')
    await run(page)

    await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=%E7%B5%8C%E8%B2%BB`)
    await expect(shell(page)).toHaveAttribute('data-view', 'results')
    await expect(page).toHaveTitle('経費 の検索結果 - Loreley')
    await expect
      .poll(() => api.requests.documents.map((params) => params.get('q')))
      .toEqual(['経費'])
  })
}

test('検索のランドマークは banner の中にあり、`main` は 1 つ', async ({ page }) => {
  await mockAll(page)
  await page.goto('./')

  await expect(page.getByRole('banner').getByRole('search', { name: '文書の検索' })).toBeVisible()
  await expect(page.getByRole('main')).toHaveCount(1)
})

test('形が変わっても入力欄は作り直されず、フォーカスが残る', async ({ page }) => {
  await mockAll(page)
  await page.goto('./')
  await keywordInput(page).fill('経費')
  const input = await keywordInput(page).elementHandle()

  await keywordInput(page).press('Enter')

  await expect(shell(page)).toHaveAttribute('data-view', 'results')
  await expect(keywordInput(page)).toBeFocused()
  expect(await input?.evaluate((element) => element.isConnected)).toBe(true)
})

test('URL に条件があれば、最初から検索後の形で、入力欄に値が入る', async ({ page }) => {
  const api = await mockAll(page)

  await page.goto('./?q=経費&source=demo-handbook')

  await expect(shell(page)).toHaveAttribute('data-view', 'results')
  await expect(keywordInput(page)).toHaveValue('経費')
  await expect(page.getByRole('list', { name: '選択中のデータソース(1 件)' })).toContainText(
    'demo-handbook',
  )
  await expect.poll(() => api.requests.documents.length).toBe(1)
  expect(api.requests.documents[0]?.getAll('source_ids')).toEqual(['demo-handbook'])
})

test('長すぎるキーワードは、エラーを出して検索しない', async ({ page }) => {
  const api = await mockAll(page)
  await page.goto('./')

  await keywordInput(page).fill('あ'.repeat(257))
  await searchButton(page).click()

  await expect(keywordInput(page)).toHaveAttribute('aria-invalid', 'true')
  await expect(keywordInput(page)).toHaveAccessibleDescription(
    'キーワードは 256 文字以内で入力してください(いまは 257 文字)。',
  )
  await expect(page).toHaveURL(E2E_SEARCH_BASE_URL)
  expect(api.requests.documents).toHaveLength(0)
})

test('SEP-03 が失敗しても検索でき、「再試行」で選べるようになる', async ({ page }) => {
  const api = await mockSearchApi(page, {
    sources: { status: 500, body: {} },
    documents: { body: searchResults.mixed() },
  })
  await page.goto('./')
  const alert = page.getByTestId('q1-source-filter-error')
  await expect(alert).toContainText('データソースの一覧を取得できません。')

  await keywordInput(page).fill('経費')
  await keywordInput(page).press('Enter')
  await expect.poll(() => api.requests.documents.length).toBe(1)

  api.respond({ sources: { body: sources.list() } })
  await page.getByRole('button', { name: '再試行' }).click()

  await expect(alert).toBeHidden()
  await expect(page.getByRole('button', { name: 'データソースを選ぶ' })).toBeEnabled()
})

for (const width of [1280, 1145, 1144, 1024, 768, 375, 320]) {
  test.describe(`幅 ${width}px`, () => {
    test.use({ viewport: { width, height: 800 } })

    test('検索欄は未入力と検索後で同じ横位置・幅で、横スクロールがない', async ({ page }) => {
      await mockAll(page)
      const field = page.locator('.v-field')
      const boxOfField = async () => {
        const box = await field.boundingBox()
        return box && { x: Math.round(box.x), width: Math.round(box.width) }
      }

      await page.goto('./')
      await expect(page.getByRole('button', { name: 'データソースを選ぶ' })).toBeEnabled()
      await expectNoHorizontalOverflow(page, '未入力')
      const idleBox = await boxOfField()

      await keywordInput(page).fill('経費')
      await keywordInput(page).press('Enter')
      await expect(shell(page)).toHaveAttribute('data-view', 'results')
      await expectNoHorizontalOverflow(page, '検索後')

      // headless の Chromium のスクロールバーは幅を取らないので、結果で縦に長くなってもそのまま比べられる。
      expect(await boxOfField()).toEqual(idleBox)
    })
  })
}

test('1 段の上部バーで、検索欄は画面の中央にあり、ロゴと重ならない', async ({ page }) => {
  await mockAll(page)
  await page.setViewportSize({ width: 1145, height: 800 })
  await page.goto('./?q=経費')

  const field = await page.locator('.v-field').boundingBox()
  const logo = await page.getByText('Loreley').locator('..').boundingBox()
  expect(Math.round(field!.x + field!.width / 2)).toBeCloseTo(1145 / 2, -1)
  expect(logo!.x + logo!.width).toBeLessThan(field!.x)
  expect(Math.abs(field!.y + field!.height / 2 - (logo!.y + logo!.height / 2))).toBeLessThan(2)
})
