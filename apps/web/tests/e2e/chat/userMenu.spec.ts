// Chat View の利用者メニューの配置と、会話の画面での開き方(認証の画面仕様 4 章)。
import type { Page } from '@playwright/test'

import { answered, deltaFrame, doneFrame } from '../../support/chat/events'
import { mockChatApi } from '../../support/chat/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow, expectNoOverlap } from '../../support/shared/layout'
import { expectReloadWhenRestored } from '../../support/shared/pageRestore'

const menuButton = (page: Page) => page.getByTestId('user-menu')

for (const width of [1440, 668, 600, 480, 479, 375, 320]) {
  test(`${width}px: 入力前と会話で、上部バーの部品は重ならない`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 })
    await mockChatApi(page, {
      answers: [{ events: deltaFrame('回答です。') + doneFrame(answered()) }],
    })
    // 名前を省略して出すときの、いちばん幅の広い状態で確かめる。
    await page.route('**/api/auth/v1/me', (route) =>
      route.fulfill({
        json: {
          username: 'abcdefghijklmnopqrstuvwxyz0123',
          role: 'admin',
          password_change_required: false,
          is_guest: false,
        },
      }),
    )
    await page.goto('./')
    await expect(menuButton(page)).toBeVisible()
    await expectNoHorizontalOverflow(page)

    await page.getByRole('textbox', { name: '質問' }).fill('質問')
    await page.keyboard.press('Enter')
    await expect(page.getByRole('status')).toContainText('回答が完了しました')

    const header = page.getByRole('banner')
    await expectNoOverlap(page, {
      利用者メニュー: menuButton(page),
      新しい会話: header.getByRole('button', { name: '新しい会話' }),
      ロゴ: header.locator('.app-logo'),
    })
    await expectNoHorizontalOverflow(page)
  })
}

test('会話の画面では、リンクを別のタブで開く(会話を残す)', async ({ page }) => {
  await mockChatApi(page, {
    answers: [{ events: deltaFrame('回答です。') + doneFrame(answered()) }],
  })
  await page.goto('./')
  await page.getByRole('textbox', { name: '質問' }).fill('質問')
  await page.keyboard.press('Enter')
  await expect(page.getByRole('status')).toContainText('回答が完了しました')

  await menuButton(page).click()

  const links = page.getByRole('menu', { name: 'アカウントメニュー' }).locator('a')
  await expect(links).toHaveCount(3)
  for (const link of await links.all()) await expect(link).toHaveAttribute('target', '_blank')
})

test('「戻る」で画面がメモリごと復元されたら、読み直す', async ({ page }) => {
  await mockChatApi(page, { answers: [] })
  await page.goto('./')
  await expect(menuButton(page)).toBeVisible()

  await expectReloadWhenRestored(page)
})
