// 未ログイン(guest)の Search View と、利用者が替わったときの破棄(認証の画面仕様 v0.2 の 4・6・9 章)。
import type { Page } from '@playwright/test'

import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { apiError, mockSearchApi } from '../../support/search/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow, expectNoOverlap } from '../../support/shared/layout'

const GUEST = { username: 'guest', role: 'user', password_change_required: false, is_guest: true }
const DOCUMENT_PATH = '**/api/search/v1/documents/*'
const PREVIEW_BUTTON = '本文をプレビュー (経費精算の手順)'

const menuButton = (page: Page) => page.getByTestId('user-menu')
const menu = (page: Page) => page.getByRole('menu', { name: 'アカウントメニュー' })
const searchbox = (page: Page) => page.getByRole('searchbox')

function mockSearch(page: Page) {
  return mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.mixed() },
    chatStatus: { body: { enabled: true, llm_host: 'llm.example.com', llm_model: 'demo' } },
  })
}

async function mockMe(page: Page, me: object): Promise<void> {
  await page.route('**/api/auth/v1/me', (route) => route.fulfill({ json: me }))
}

/** プレビューの応答を 404 にする。`mark` は `X-Loreley-Guest`(null は付けない)。 */
async function mockPreviewNotFound(page: Page, mark: string | null): Promise<void> {
  await page.route(DOCUMENT_PATH, (route) =>
    route.fulfill({
      status: 404,
      headers: mark === null ? {} : { 'x-loreley-guest': mark },
      json: { error: { code: 'document_not_found', message: 'm', retryable: false } },
    }),
  )
}

test('メニューは「未ログイン」と「ログイン」だけで、ログインは同じタブで開く', async ({ page }) => {
  await mockSearch(page)
  await mockMe(page, GUEST)
  await page.goto('./?q=a')
  await expect(menuButton(page)).toHaveAccessibleName('アカウントメニュー(未ログイン)')

  await menuButton(page).focus()
  await page.keyboard.press('Enter')

  await expect(menu(page).getByRole('menuitem')).toHaveText(['ログイン'])
  await expect(page.getByTestId('user-menu-login')).toBeFocused()
  await expect(page.getByTestId('user-menu-login')).toHaveAttribute(
    'href',
    '/account/login?next=/search/?q=a',
  )
  await expect(page.getByTestId('user-menu-login')).not.toHaveAttribute('target')
  await expect(menu(page)).toHaveAccessibleDescription(
    '未ログイン 公開されている範囲の文書を検索できます。',
  )
  await expect(page.getByTestId('user-menu-content')).not.toContainText('guest')
})

test('利用者が分からないときは、状態・再試行・ログアウトだけを出し、再試行で読み直す', async ({
  page,
}) => {
  await mockSearch(page)
  await page.route('**/api/auth/v1/me', (route) => route.fulfill(apiError503()))
  await page.goto('./?q=a')
  await expect(menuButton(page)).toHaveAccessibleName('アカウントメニュー')

  await menuButton(page).focus()
  await page.keyboard.press('Enter')

  await expect(menu(page).getByRole('menuitem')).toHaveText(['再試行', 'ログアウト'])
  await expect(page.getByRole('status').filter({ hasText: 'ログイン状態' })).toHaveText(
    'ログイン状態を確認できません',
  )
  await expect(page.getByTestId('user-menu-retry')).toBeFocused()

  await mockMe(page, GUEST)
  await page.keyboard.press('Enter')

  await expect(menu(page).getByRole('menuitem')).toHaveText(['ログイン'])
  await expect(page.getByTestId('user-menu-login')).toBeFocused()
})

function apiError503() {
  return {
    status: 503,
    json: { error: { code: 'unavailable', message: 'm', retryable: true } },
  }
}

test('ログアウトすると検索画面へ移り、未ログインの表示に変わる', async ({ page }) => {
  await mockSearch(page)
  await page.goto('./?q=secret')
  await page.route('**/api/auth/v1/logout', async (route) => {
    await mockMe(page, GUEST)
    await route.fulfill({ status: 204 })
  })

  await menuButton(page).click()
  await menu(page).getByRole('menuitem', { name: 'ログアウト' }).click()

  await expect(menuButton(page)).toHaveAccessibleName('アカウントメニュー(未ログイン)')
  await expect(page).toHaveURL(/\/search\/$/)
  await expect(searchbox(page)).toHaveValue('')
})

for (const [owner, me, mark] of [
  ['ログイン済みのタブに guest の結果', null, '1'],
  ['guest のタブに利用者の結果', GUEST, '0'],
] as const) {
  test(`${owner}が 404 で届いたら、「見つかりません」を出さずに画面を捨てる`, async ({ page }) => {
    await mockSearch(page)
    if (me !== null) await mockMe(page, me)
    await mockPreviewNotFound(page, mark)
    await page.goto('./?q=secret')
    await expect(menuButton(page)).toHaveAccessibleName(/アカウントメニュー\(/)

    const reloaded = page.waitForEvent('load')
    await page.getByRole('button', { name: PREVIEW_BUTTON }).click()
    await reloaded

    await expect(page).toHaveURL(/\/search\/$/)
    await expect(searchbox(page)).toHaveValue('')
    await expect(page.getByTestId('dlg-preview')).toHaveCount(0)
  })
}

test('目印のない応答では、画面を捨てない', async ({ page }) => {
  await mockSearch(page)
  await mockPreviewNotFound(page, null)
  await page.goto('./?q=secret')
  await expect(menuButton(page)).toHaveAccessibleName('アカウントメニュー(admin)')

  await page.getByRole('button', { name: PREVIEW_BUTTON }).click()

  await expect(page.getByTestId('dlg-preview')).toContainText('見つかりません')
  await expect(searchbox(page)).toHaveValue('secret')
})

test('閲覧できるデータソースがなければ、ログインを勧める', async ({ page }) => {
  await mockSearchApi(page, { sources: { body: { items: [] } } })
  await mockMe(page, GUEST)

  await page.goto('./')

  await expect(page.getByTestId('q1-state-no-sources')).toContainText(
    'ログインすると、閲覧できる場合があります。',
  )
  await expect(page.getByTestId('q1-state-no-sources')).not.toContainText('管理者に依頼')
})

test('閲覧できるデータソースがない 0 件も、ログインを勧める', async ({ page }) => {
  await mockSearchApi(page, {
    sources: { body: { items: [] } },
    documents: { body: searchResults.noMatches() },
  })
  await mockMe(page, GUEST)

  await page.goto('./?q=a')

  await expect(page.getByTestId('q1-state-empty')).toContainText(
    'ログインすると、閲覧できる場合があります。',
  )
  await expect(page.getByTestId('q1-state-empty')).not.toContainText('管理者に依頼')
})

test('検索の 401(guest が無効になった)は、next を付けてログイン画面へ移る', async ({ page }) => {
  await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: apiError(401, 'unauthenticated'),
  })
  await mockMe(page, GUEST)
  await page.route(
    (url) => url.pathname === '/account/login',
    (route) =>
      route.fulfill({ contentType: 'text/html', body: '<!doctype html><title>ログイン</title>' }),
  )

  await page.goto('./?q=a')

  await page.waitForURL('**/account/login?next=/search/?q=a')
})

for (const width of [1280, 600, 375, 320]) {
  test(`${width}px: 「未ログイン」のメニューは、ほかの部品に重ならない`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 })
    await mockSearch(page)
    await mockMe(page, GUEST)
    await page.goto('./?q=a')
    await expect(menuButton(page)).toHaveAccessibleName('アカウントメニュー(未ログイン)')

    await expectNoOverlap(page, {
      利用者メニュー: menuButton(page),
      導線: page.getByRole('link', { name: 'チャットで質問' }),
      ロゴ: page.locator('.app-logo:visible'),
      入力欄: searchbox(page),
    })
    await expectNoHorizontalOverflow(page)
  })
}
