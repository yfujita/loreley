import { test as base, type Page } from '@playwright/test'

import { guardUnmockedApi } from './unmockedApi'

export { expect } from '@playwright/test'

/**
 * 全 View の利用者メニューが読む `me`。既定は、管理者でログイン済み。
 * 別の応答にするテストは、後から `page.route` を登録する(後のものが優先される)。
 */
async function mockCurrentUser(page: Page): Promise<void> {
  await page.route(
    (url) => url.pathname === '/api/auth/v1/me',
    (route) =>
      route.fulfill({
        json: {
          username: 'admin',
          role: 'admin',
          password_change_required: false,
          is_guest: false,
        },
      }),
  )
}

/** API の捕捉と `me` の既定を置いてから渡し、終わりに未モックの要求がないことを確かめる。 */
async function useGuardedPage(page: Page, use: (page: Page) => Promise<void>): Promise<void> {
  const guard = await guardUnmockedApi(page)
  await mockCurrentUser(page)

  await use(page)

  guard.assertNone()
}

/**
 * E2E 用の `test`。モックしていない `/api/` への要求があれば、テストを失敗させる(E 10.2)。
 * `otherPage` は、同じ context の別のタブ(Cookie と `BroadcastChannel` を共有する)。
 */
export const test = base.extend<{ otherPage: Page }>({
  page: async ({ page }, use) => {
    await useGuardedPage(page, use)
  },
  otherPage: async ({ context }, use) => {
    await useGuardedPage(await context.newPage(), use)
  },
})
