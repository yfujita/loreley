import { authError, mockAuthApi, stubDestinations } from '../../support/account/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'

const LOGGED_OUT = { 'GET /me': authError(401, 'unauthenticated') }
const USER = { username: 'tanaka', role: 'user', password_change_required: false }

test('ユーザー名から Enter で送り、next へ移る(クエリを含めて 1 つの値)', async ({ page }) => {
  await stubDestinations(page)
  const api = await mockAuthApi(page, { ...LOGGED_OUT, 'POST /login': { body: USER } })
  await page.goto('login?next=/search/?q=a&source=b')

  const username = page.getByLabel('ユーザー名')
  await expect(username).toBeFocused()
  await username.fill('tanaka')
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('パスワード', { exact: true })).toBeFocused()
  await page.keyboard.type('long-enough-password')
  await page.keyboard.press('Enter')

  await page.waitForURL('**/search/?q=a&source=b')
  expect(api.requests.at(-1)).toEqual({
    key: 'POST /login',
    body: { username: 'tanaka', password: 'long-enough-password' },
  })
})

test('外部の next は使わず、検索画面へ移る', async ({ page }) => {
  await stubDestinations(page)
  await mockAuthApi(page, { 'GET /me': { body: USER } })

  await page.goto('login?next=//evil.example.com/search/')

  await page.waitForURL('**/search/')
  expect(new URL(page.url()).hostname).toBe('localhost')
})

test('パスワードの誤りは、アラートを出して欄を空にする', async ({ page }) => {
  await mockAuthApi(page, {
    ...LOGGED_OUT,
    'POST /login': authError(401, 'invalid_credentials'),
  })
  await page.goto('login')

  await page.getByLabel('ユーザー名').fill('tanaka')
  await page.getByLabel('パスワード', { exact: true }).fill('wrong')
  await page.getByRole('button', { name: 'ログイン' }).click()

  await expect(page.getByRole('alert')).toContainText('ユーザー名またはパスワードが違います')
  await expect(page.getByLabel('パスワード', { exact: true })).toHaveValue('')
  await expect(page.getByLabel('パスワード', { exact: true })).toBeFocused()
})

for (const [width, height] of [
  [1280, 800],
  [320, 568],
  [568, 320],
] as const) {
  test(`${width}x${height}: 横スクロールがなく、フォームが画面の幅に収まる`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await mockAuthApi(page, LOGGED_OUT)
    await page.goto('login')

    const button = page.getByRole('button', { name: 'ログイン' })
    await expect(button).toBeVisible()
    await expectNoHorizontalOverflow(page)
    const box = (await button.boundingBox())!
    expect(box.x).toBeGreaterThanOrEqual(16)
    expect(box.x + box.width).toBeLessThanOrEqual(width - 16)
    expect(box.width).toBeLessThanOrEqual(400)
  })
}
