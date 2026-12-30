// Admin View の利用者メニュー(認証の画面仕様 4 章): 840px 以上はサイドバーの下、未満はアプリバーの右。
import type { Page } from '@playwright/test'

import { jsonResponse } from '../../../support/admin/apiErrors'
import { dashboard } from '../../../support/admin/fixtures/dashboard'
import { meta } from '../../../support/admin/fixtures/meta'
import { mockApi } from '../../../support/admin/mockApi'
import { expect, test } from '../../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import { expectReloadWhenRestored } from '../../../support/shared/pageRestore'

const menuButton = (page: Page) => page.getByTestId('user-menu')

test.beforeEach(async ({ page }) => {
  await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /dashboard': jsonResponse(dashboard.allNormal()),
  })
})

for (const width of [1280, 839, 320]) {
  test(`幅 ${width}px: メニューを開くと、検索画面への導線とログアウトを出す`, async ({ page }) => {
    await page.setViewportSize({ width, height: 720 })
    await page.goto('./')
    await expect(menuButton(page)).toHaveAccessibleName('アカウントメニュー(admin)')
    await expectNoHorizontalOverflow(page)

    await menuButton(page).click()

    const menu = page.getByRole('menu', { name: 'アカウントメニュー' })
    await expect(menu.getByRole('menuitem')).toHaveText([
      '検索画面',
      'API トークン',
      'パスワードを変更',
      'ログアウト',
    ])
    await expect(menu).toBeInViewport({ ratio: 1 })
  })
}

test('ログアウトすると、検索画面へ移る', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/auth/v1/logout',
    (route) => route.fulfill({ status: 204 }),
  )
  // Search View は別のアプリ(この dev サーバーは配信しない)。
  await page.route(
    (url) => url.pathname === '/search/',
    (route) =>
      route.fulfill({ contentType: 'text/html', body: '<!doctype html><title>検索</title>' }),
  )
  await page.goto('./')

  await menuButton(page).click()
  await page.getByRole('menuitem', { name: 'ログアウト' }).click()

  await page.waitForURL('**/search/')
})

test('「戻る」で画面がメモリごと復元されたら、読み直す', async ({ page }) => {
  await page.goto('./')
  await expect(menuButton(page)).toBeVisible()

  await expectReloadWhenRestored(page)
})
