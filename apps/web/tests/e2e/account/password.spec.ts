import { authError, mockAuthApi, stubDestinations } from '../../support/account/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'

const REQUIRED = {
  username: 'tanaka',
  role: 'user',
  password_change_required: true,
  is_guest: false,
}

test('要変更の変更: 違反は要約へ移り、直して送ると next へ移る', async ({ page }) => {
  await stubDestinations(page)
  const api = await mockAuthApi(page, {
    'GET /me': { body: REQUIRED },
    'PUT /password': { body: { ...REQUIRED, password_change_required: false, is_guest: false } },
  })
  await page.goto('password?next=/chat/')

  await expect(page.getByRole('heading', { level: 1, name: 'パスワードを変更' })).toBeFocused()
  await expect(page.getByText('新しいパスワードを設定してください')).toBeVisible()
  await expect(page.getByRole('banner')).toHaveCount(0)

  await page.getByRole('button', { name: '変更する' }).click()
  await expect(page.locator('.error-summary')).toBeFocused()

  await page.getByLabel('現在のパスワード').fill('temporary-password')
  await page.getByLabel('新しいパスワード', { exact: true }).fill('brand-new-password')
  await page.getByLabel('新しいパスワード(確認)').fill('brand-new-password')
  await page.keyboard.press('Enter')

  await page.waitForURL('**/chat/')
  expect(api.requests.at(-1)?.body).toEqual({
    current_password: 'temporary-password',
    new_password: 'brand-new-password',
  })
})

test('ログインしていなければ、next を保ってログイン画面へ移る', async ({ page }) => {
  await mockAuthApi(page, { 'GET /me': authError(401, 'unauthenticated') })

  await page.goto('password')

  await page.waitForURL('**/account/login?next=/account/password')
  await expect(page.getByRole('button', { name: 'ログイン' })).toBeVisible()
})

for (const width of [1280, 320]) {
  test(`幅 ${width}px: 横スクロールがない`, async ({ page }) => {
    await page.setViewportSize({ width, height: 640 })
    await page.goto('password')

    await expect(page.getByRole('button', { name: '変更する' })).toBeVisible()
    await expectNoHorizontalOverflow(page)
  })
}

for (const path of ['password', 'tokens']) {
  test(`未ログインで /account/${path} を開くと、ログイン画面へ移る`, async ({ page }) => {
    await mockAuthApi(page, {
      'GET /me': {
        body: { username: 'guest', role: 'user', password_change_required: false, is_guest: true },
      },
    })

    await page.goto(path)

    await page.waitForURL(`**/account/login?next=/account/${path}`)
    // ログイン画面は、未ログインの利用者を自動で移さない。
    await expect(page.getByTestId('a1-use-without-login')).toBeVisible()
  })
}
