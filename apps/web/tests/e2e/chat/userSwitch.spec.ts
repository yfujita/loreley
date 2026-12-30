// 別のタブで利用者が替わったときに、前の利用者の会話を残さない(認証の設計 11 章)。
import type { Page } from '@playwright/test'

import { answered, deltaFrame, doneFrame } from '../../support/chat/events'
import { mockChatApi } from '../../support/chat/mockApi'
import { expect, test } from '../../support/shared/e2eTest'

const ANSWER = { events: deltaFrame('回答です。') + doneFrame(answered()) }

const question = (page: Page) => page.getByRole('textbox', { name: '質問' })
const previousQuestion = (page: Page) => page.getByRole('heading', { name: '前の利用者の質問' })

async function ask(page: Page, text: string): Promise<void> {
  await question(page).fill(text)
  await page.keyboard.press('Enter')
}

async function startConversation(page: Page) {
  const chat = await mockChatApi(page, { answers: [ANSWER] })
  await page.goto('./')
  // このタブの利用者が確定してから始める。
  await expect(page.getByTestId('user-menu')).toHaveAccessibleName('アカウントメニュー(admin)')
  await ask(page, '前の利用者の質問')
  await expect(page.getByRole('status')).toContainText('回答が完了しました')
  return chat
}

/** 以降の `me` を、別の利用者の応答にする(別のタブでの切り替えで、Cookie が替わった状態)。 */
async function switchCookieUser(page: Page, username: string): Promise<void> {
  await page.route('**/api/auth/v1/me', (route) =>
    route.fulfill({
      json: { username, role: 'user', password_change_required: false, is_guest: false },
    }),
  )
}

const showAgain = (page: Page) =>
  page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')))

test('別のタブでログアウトしたら、読み直して会話を消す', async ({ page, otherPage }) => {
  await startConversation(page)
  await mockChatApi(otherPage)
  await otherPage.route('**/api/auth/v1/logout', (route) => route.fulfill({ status: 204 }))
  // chat の dev サーバーは、ログアウトの移り先(Search View)を配信しない。
  await otherPage.route('**/search/', (route) =>
    route.fulfill({ contentType: 'text/html', body: '<!doctype html><title>検索</title>' }),
  )
  await otherPage.goto('./')

  const reloaded = page.waitForEvent('load')
  await otherPage.getByTestId('user-menu').click()
  await otherPage.getByRole('menuitem', { name: 'ログアウト' }).click()
  await reloaded

  await expect(question(page)).toBeVisible()
  await expect(previousQuestion(page)).toHaveCount(0)
})

test('表示し直したときに利用者が替わっていたら、読み直して会話を消す', async ({ page }) => {
  await startConversation(page)
  await switchCookieUser(page, 'sato')

  const reloaded = page.waitForEvent('load')
  await showAgain(page)
  await reloaded

  await expect(page.getByTestId('user-menu')).toHaveAccessibleName('アカウントメニュー(sato)')
  await expect(previousQuestion(page)).toHaveCount(0)
})

test('同じ利用者なら、表示し直しても会話を残し、続きを送れる', async ({ page }) => {
  const chat = await startConversation(page)

  const confirmed = page.waitForResponse('**/api/auth/v1/me')
  await showAgain(page)
  await confirmed
  await ask(page, '続きの質問')

  await expect.poll(() => chat.answerRequests.length).toBe(2)
  await expect(previousQuestion(page)).toBeVisible()
})

test('通知がなくても、利用者が替わっていたら、前の履歴を送らない', async ({ page }) => {
  const chat = await startConversation(page)
  await switchCookieUser(page, 'sato')

  const reloaded = page.waitForEvent('load')
  await ask(page, '続きの質問')
  await reloaded

  await expect(previousQuestion(page)).toHaveCount(0)
  expect(chat.answerRequests).toHaveLength(1)
})
