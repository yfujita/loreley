// Search View の利用者メニューの配置と操作、認証が切れたときの移動(認証の画面仕様 4 章・設計 11 章)。
import type { Page } from '@playwright/test'

import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { apiError, mockSearchApi } from '../../support/search/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow, expectNoOverlap } from '../../support/shared/layout'
import { expectReloadWhenRestored } from '../../support/shared/pageRestore'

const menuButton = (page: Page) => page.getByTestId('user-menu')
// 名前を省略して出すときの、いちばん幅の広い状態で確かめる。
const LONG_NAME = 'abcdefghijklmnopqrstuvwxyz0123'

function mockSearch(page: Page) {
  return mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.page(0, 128) },
    chatStatus: { body: { enabled: true, llm_host: 'llm.example.com', llm_model: 'demo' } },
  })
}

for (const width of [1440, 1145, 1144, 668, 600, 599, 480, 479, 375, 320]) {
  for (const [shape, url] of [
    ['入力前', './'],
    ['結果', './?q=a'],
  ] as const) {
    test(`${width}px の${shape}: 利用者メニューは、ほかの部品に重ならない`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await mockSearch(page)
      await page.route('**/api/auth/v1/me', (route) =>
        route.fulfill({
          json: {
            username: LONG_NAME,
            role: 'admin',
            password_change_required: false,
            is_guest: false,
          },
        }),
      )
      await page.goto(url)
      await expect(menuButton(page)).toHaveAccessibleName(`アカウントメニュー(${LONG_NAME})`)

      const link = page.getByRole('link', { name: 'チャットで質問' })
      await expectNoOverlap(page, {
        利用者メニュー: menuButton(page),
        導線: link,
        ロゴ: page.locator('.app-logo:visible'),
        入力欄: page.getByRole('searchbox'),
        検索ボタン: page.getByRole('search').getByRole('button', { name: '検索', exact: true }),
      })
      const mascot = page.locator('header .search-shell__mascot')
      // 360px 未満は、キャラクターを出さない。
      if (shape === '入力前' && (await mascot.isVisible())) {
        // キャラクターは検索欄に重ねる(UI v0.2 1.4)ので、右上の 2 つとだけ比べる。ボタンの余白は重なってよい。
        await expectNoOverlap(page, {
          メニューの中身: menuButton(page).locator('.v-btn__content'),
          導線の中身: link.locator('.v-btn__content'),
          キャラクター: mascot,
        })
      }
      await expectNoHorizontalOverflow(page)
    })
  }
}

test('キーボードで開くと先頭の項目にフォーカスし、Esc で閉じてボタンに戻る', async ({ page }) => {
  await mockSearch(page)
  await page.goto('./?q=a')

  await menuButton(page).focus()
  await page.keyboard.press('Enter')
  const menu = page.getByRole('menu', { name: 'アカウントメニュー' })
  await expect(menu.getByRole('menuitem').first()).toBeFocused()
  await expect(menu.getByRole('menuitem')).toHaveText([
    '管理画面',
    'API トークン',
    'パスワードを変更',
    'ログアウト',
  ])
  await expect(menu.getByRole('menuitem', { name: 'パスワードを変更' })).toHaveAttribute(
    'href',
    '/account/password?next=/search/?q=a',
  )
  await page.keyboard.press('ArrowDown')
  await expect(menu.getByRole('menuitem', { name: 'API トークン' })).toBeFocused()

  await page.keyboard.press('Escape')
  await expect(menu).toBeHidden()
  await expect(menuButton(page)).toBeFocused()
})

test('API が 401 を返したら、next を付けてログイン画面へページごと移る', async ({ page }) => {
  await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: apiError(401, 'unauthenticated'),
  })
  // ログイン画面は別のアプリ(この dev サーバーは配信しない)。
  await page.route(
    (url) => url.pathname === '/account/login',
    (route) =>
      route.fulfill({ contentType: 'text/html', body: '<!doctype html><title>ログイン</title>' }),
  )

  await page.goto('./?q=a')

  await page.waitForURL('**/account/login?next=/search/?q=a')
})

test('「戻る」で画面がメモリごと復元されたら、読み直す', async ({ page }) => {
  await mockSearch(page)
  await page.goto('./?q=a')
  await expect(menuButton(page)).toBeVisible()

  await expectReloadWhenRestored(page)
})
