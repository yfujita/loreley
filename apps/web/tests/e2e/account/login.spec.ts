import type { Page } from '@playwright/test'

import { authError, mockAuthApi, stubDestinations } from '../../support/account/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'

const LOGGED_OUT = { 'GET /me': authError(401, 'unauthenticated') }
const USER = { username: 'tanaka', role: 'user', password_change_required: false, is_guest: false }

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

// ── ログインせずに使う(認証の画面仕様 v0.2 の 3.1)

const GUEST = { username: 'guest', role: 'user', password_change_required: false, is_guest: true }
const GUEST_AVAILABLE = {
  status: 401,
  body: {
    error: {
      code: 'unauthenticated',
      message: 'm',
      retryable: false,
      details: { guest_available: true },
    },
  },
}
const useWithoutLogin = (page: Page) => page.getByTestId('a1-use-without-login')

test('未ログインで開いても自動で移らず、Tab の順で「ログインせずに使う」に届いて移る', async ({
  page,
}) => {
  await stubDestinations(page)
  const api = await mockAuthApi(page, { 'GET /me': { body: GUEST } })
  await page.goto('login?next=/chat/')
  await expect(useWithoutLogin(page)).toHaveText('ログインせずに使う')
  await expect(page.getByLabel('ユーザー名')).toBeFocused()

  await page.keyboard.press('Tab')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'ログイン', exact: true })).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(useWithoutLogin(page)).toBeFocused()
  await page.keyboard.press('Enter')

  await page.waitForURL('**/chat/')
  expect(api.requests.map((request) => request.key)).toEqual(['GET /me', 'GET /me'])
})

test('使えなくなった Cookie は、ログアウトで消してから移る', async ({ page }) => {
  await stubDestinations(page)
  const api = await mockAuthApi(page, {
    'GET /me': GUEST_AVAILABLE,
    'POST /logout': { status: 204 },
  })
  await page.goto('login?next=/admin/')

  await useWithoutLogin(page).click()

  await page.waitForURL('**/search/')
  expect(api.requests.at(-1)?.key).toBe('POST /logout')
})

test('押すまでに別のタブでログインしていたら、ログアウトしない', async ({ page }) => {
  await stubDestinations(page)
  const api = await mockAuthApi(page, { 'GET /me': GUEST_AVAILABLE })
  await page.goto('login?next=/chat/')
  await expect(useWithoutLogin(page)).toBeVisible()

  api.set('GET /me', { body: USER })
  await useWithoutLogin(page).click()

  await page.waitForURL('**/chat/')
  expect(api.requests.map((request) => request.key)).toEqual(['GET /me', 'GET /me'])
})

test('guest が無効なら、ボタンを出さない', async ({ page }) => {
  await mockAuthApi(page, LOGGED_OUT)

  await page.goto('login')

  await expect(page.getByRole('button', { name: 'ログイン', exact: true })).toBeVisible()
  await expect(useWithoutLogin(page)).toHaveCount(0)
})

for (const width of [1280, 320]) {
  test(`幅 ${width}px: 2 つのボタンとアラートが収まる`, async ({ page }) => {
    await page.setViewportSize({ width, height: 568 })
    await mockAuthApi(page, {
      'GET /me': GUEST_AVAILABLE,
      'POST /logout': authError(403, 'origin_not_allowed'),
    })
    await page.goto('login')

    await useWithoutLogin(page).click()

    await expect(page.getByRole('alert')).toContainText('この URL からは操作できません')
    await expect(useWithoutLogin(page)).toBeFocused()
    await expect(useWithoutLogin(page)).toHaveText('ログインせずに使う')
    await expectNoHorizontalOverflow(page)
  })
}
