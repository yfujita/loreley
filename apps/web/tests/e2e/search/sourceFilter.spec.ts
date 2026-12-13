// データソースの絞り込みのメニュー(UI 5.4)。フォーカスの循環・外側のクリック・履歴は、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { mockSearchApi } from '../../support/search/mockApi'
import { E2E_SEARCH_BASE_URL } from '../../support/shared/e2eServer'
import { expect, test } from '../../support/shared/e2eTest'

const openButton = (page: Page) => page.getByRole('button', { name: 'データソースを選ぶ' })
const menu = (page: Page) => page.getByRole('dialog', { name: 'データソースを選ぶ' })
const option = (page: Page, sourceId: string) =>
  page.getByTestId(`q1-source-option-${sourceId}`).getByRole('checkbox')

async function openPage(page: Page, path = './') {
  const api = await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.mixed() },
  })
  await page.goto(path)
  await expect(openButton(page)).toBeEnabled()
  return api
}

test('開くと最初の選択肢にフォーカスし、Tab はメニューの中を回る', async ({ page }) => {
  await openPage(page)

  await openButton(page).click()

  await expect(openButton(page)).toHaveAttribute('aria-expanded', 'true')
  await expect(option(page, 'demo-archive')).toBeFocused()
  for (const next of [
    option(page, 'demo-handbook'),
    option(page, 'demo-new-source'),
    menu(page).getByRole('button', { name: 'データソースの選択を外す' }),
    menu(page).getByRole('button', { name: '閉じる' }),
    option(page, 'demo-archive'),
  ]) {
    await page.keyboard.press('Tab')
    await expect(next).toBeFocused()
  }
})

for (const [way, close] of [
  ['「閉じる」', (page: Page) => menu(page).getByRole('button', { name: '閉じる' }).click()],
  ['Esc', (page: Page) => page.keyboard.press('Escape')],
  ['外側のクリック', (page: Page) => page.mouse.click(5, 5)],
] as const) {
  test(`${way}で閉じたときに 1 回だけ反映し、フォーカスを起動ボタンに戻す`, async ({ page }) => {
    const api = await openPage(page)
    await openButton(page).click()
    await option(page, 'demo-handbook').press('Space')
    await option(page, 'demo-archive').press('Space')
    expect(api.requests.documents).toHaveLength(0)

    await close(page)

    await expect(menu(page)).toBeHidden()
    await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?source=demo-archive&source=demo-handbook`)
    await expect.poll(() => api.requests.documents.length).toBe(1)
    await expect(openButton(page)).toBeFocused()
  })
}

test('行のどこを押しても切り替わる', async ({ page }) => {
  await openPage(page)
  await openButton(page).click()

  await menu(page).getByText('全社共有の規程').click()

  await expect(option(page, 'demo-handbook')).toBeChecked()
})

test('メニューを開いたまま「検索」を押すと、キーワードと選択の両方が URL に入る', async ({
  page,
}) => {
  await openPage(page)
  await page.getByRole('searchbox', { name: 'キーワード' }).fill('経費')
  await openButton(page).click()
  await option(page, 'demo-handbook').press('Space')

  await page.getByRole('button', { name: '検索', exact: true }).click()

  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?q=%E7%B5%8C%E8%B2%BB&source=demo-handbook`)
  await expect(menu(page)).toBeHidden()
})

test('選択を外すと未入力に戻り、フォーカスは「選ぶ」に移る', async ({ page }) => {
  await openPage(page, './?source=demo-handbook')

  await page.getByRole('button', { name: 'データソースの選択を外す' }).press('Enter')

  await expect(page).toHaveURL(E2E_SEARCH_BASE_URL)
  await expect(page.locator('[data-view]')).toHaveAttribute('data-view', 'idle')
  await expect(openButton(page)).toBeFocused()
})
