// 別のタブでのログインを、ほかのタブが受け取る(認証の設計 11 章)。
import type { Page } from '@playwright/test'

import { authError, mockAuthApi, stubDestinations } from '../../support/account/mockApi'
import { expect, test } from '../../support/shared/e2eTest'

const tokenPageTitle = (page: Page) =>
  page.getByRole('heading', { name: 'API トークン', exact: true })

const me = (username: string) => ({
  body: { username, role: 'user', password_change_required: false, is_guest: false },
})

/** `page` で `tanaka` のトークン画面を開き、`otherPage` のログイン画面から `username` でログインする。 */
async function loginInOtherTab(page: Page, otherPage: Page, username: string) {
  await mockAuthApi(page, { 'GET /me': me('tanaka'), 'GET /tokens': { body: { items: [] } } })
  await page.goto('./tokens')
  await expect(page.getByTestId('user-menu')).toHaveAccessibleName('アカウントメニュー(tanaka)')
  // `kept` は読み直されたら消える目印。通知の受信は、画面の登録より後に登録するので、画面の処理の後に記録される。
  await page.evaluate(() => {
    document.body.dataset.kept = 'true'
    new BroadcastChannel('loreley-session').onmessage = () => {
      document.body.dataset.received = 'true'
    }
  })

  await mockAuthApi(otherPage, {
    'GET /me': authError(401, 'unauthenticated'),
    'POST /login': me(username),
  })
  await stubDestinations(otherPage)
  await otherPage.goto('./login')
  await otherPage.getByRole('textbox', { name: 'ユーザー名' }).fill(username)
  await otherPage.getByRole('textbox', { name: 'パスワード' }).fill('password-password')
  await otherPage.getByRole('button', { name: 'ログイン' }).click()
  await otherPage.waitForURL('**/search/')
}

test('別の利用者がログインしたら、読み直す', async ({ page, otherPage }) => {
  await loginInOtherTab(page, otherPage, 'sato')

  await expect(page.locator('body')).not.toHaveAttribute('data-kept')
  await expect(tokenPageTitle(page)).toBeVisible()
})

test('同じ利用者の再ログインでは、読み直さない', async ({ page, otherPage }) => {
  await loginInOtherTab(page, otherPage, 'tanaka')

  await expect(page.locator('body')).toHaveAttribute('data-received', 'true')
  await expect(page.locator('body')).toHaveAttribute('data-kept', 'true')
})

test('別のタブの「ログインせずに使う」で Cookie が消えたら、読み直す', async ({
  page,
  otherPage,
}) => {
  await mockAuthApi(page, { 'GET /me': me('tanaka'), 'GET /tokens': { body: { items: [] } } })
  await page.goto('./tokens')
  await expect(page.getByTestId('user-menu')).toHaveAccessibleName('アカウントメニュー(tanaka)')
  await page.evaluate(() => (document.body.dataset.kept = 'true'))

  await mockAuthApi(otherPage, {
    'GET /me': {
      status: 401,
      body: {
        error: {
          code: 'unauthenticated',
          message: 'm',
          retryable: false,
          details: { guest_available: true },
        },
      },
    },
    'POST /logout': { status: 204 },
  })
  await stubDestinations(otherPage)
  await otherPage.goto('./login')
  await otherPage.getByTestId('a1-use-without-login').click()
  await otherPage.waitForURL('**/search/')

  await expect(page.locator('body')).not.toHaveAttribute('data-kept')
})

test('利用者を読めなかったタブは、guest と分かったらログイン画面へ移って止まる', async ({
  page,
}) => {
  await mockAuthApi(page, {
    'GET /me': authError(503, 'unavailable'),
    'GET /tokens': { body: { items: [] } },
  })
  await page.goto('./tokens')
  await expect(page.getByText('API トークンはまだありません')).toBeVisible()

  await mockAuthApi(page, {
    'GET /me': {
      body: { username: 'guest', role: 'user', password_change_required: false, is_guest: true },
    },
  })
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')))

  await page.waitForURL('**/account/login?next=/account/tokens')
  // ログイン画面は guest のままでも移らないので、ここで止まる。
  await expect(page.getByTestId('a1-use-without-login')).toBeVisible()
})
