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
        json: { username: 'admin', role: 'admin', password_change_required: false },
      }),
  )
}

/** E2E 用の `test`。モックしていない `/api/` への要求があれば、テストを失敗させる(E 10.2)。 */
export const test = base.extend({
  page: async ({ page }, use) => {
    const guard = await guardUnmockedApi(page)
    await mockCurrentUser(page)

    await use(page)

    guard.assertNone()
  },
})
