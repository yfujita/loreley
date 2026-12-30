// 未ログイン(guest)の Chat View と、利用者が替わったときの破棄(認証の画面仕様 v0.2 の 4・6・9 章)。
import type { Page } from '@playwright/test'

import { answered, deltaFrame, doneFrame, sourcesBody } from '../../support/chat/events'
import { mockChatApi, type ChatApiTable } from '../../support/chat/mockApi'
import { expect, test } from '../../support/shared/e2eTest'

const ANSWER = { events: deltaFrame('回答です。') + doneFrame(answered()) }
const GUEST = { username: 'guest', role: 'user', password_change_required: false, is_guest: true }
const USER = { username: 'sato', role: 'user', password_change_required: false, is_guest: false }

const question = (page: Page) => page.getByRole('textbox', { name: '質問' })
const previousQuestion = (page: Page) => page.getByRole('heading', { name: '前の利用者の質問' })
const menuButton = (page: Page) => page.getByTestId('user-menu')

async function mockMe(page: Page, me: object): Promise<void> {
  await page.route('**/api/auth/v1/me', (route) => route.fulfill({ json: me }))
}

async function openAsGuest(page: Page, table: ChatApiTable = {}) {
  const chat = await mockChatApi(page, { answers: [ANSWER], ...table })
  await mockMe(page, GUEST)
  await page.goto('./')
  await expect(menuButton(page)).toHaveAccessibleName('アカウントメニュー(未ログイン)')
  return chat
}

async function ask(page: Page, text: string): Promise<void> {
  await question(page).fill(text)
  await page.keyboard.press('Enter')
}

async function converseAsGuest(page: Page) {
  const chat = await openAsGuest(page)
  await ask(page, '前の利用者の質問')
  await expect(page.getByRole('status')).toContainText('回答が完了しました')
  return chat
}

test('会話中の「ログイン」は同じタブで開き、会話が消えることを示す', async ({ page }) => {
  await converseAsGuest(page)

  await menuButton(page).click()

  const menu = page.getByRole('menu', { name: 'アカウントメニュー' })
  await expect(menu.getByRole('menuitem')).toHaveText(['ログイン'])
  await expect(page.getByTestId('user-menu-login')).not.toHaveAttribute('target')
  await expect(menu).toHaveAccessibleDescription(/ログイン画面に移ると、この会話は消えます。/)
})

test('送る直前にログイン済みの利用者に替わっていたら、質問を送らずに画面を戻す', async ({
  page,
}) => {
  const chat = await converseAsGuest(page)
  await mockMe(page, USER)

  const reloaded = page.waitForEvent('load')
  await ask(page, '続きの質問')
  await reloaded

  await expect(previousQuestion(page)).toHaveCount(0)
  expect(chat.answerRequests).toHaveLength(1)
})

test('別のタブでログインしたら、guest の会話を消す', async ({ page, otherPage }) => {
  await converseAsGuest(page)
  await mockChatApi(otherPage)
  await otherPage.goto('./')
  await mockMe(page, USER)

  const reloaded = page.waitForEvent('load')
  await otherPage.evaluate(() =>
    new BroadcastChannel('loreley-session').postMessage({ type: 'login', username: 'sato' }),
  )
  await reloaded

  await expect(previousQuestion(page)).toHaveCount(0)
  await expect(menuButton(page)).toHaveAccessibleName('アカウントメニュー(sato)')
})

test('データソースの一覧が利用者の結果で届いたら、guest の会話を消す', async ({ page }) => {
  await converseAsGuest(page)
  // 読み直した後は `me` と一覧が食い違わないように、1 回だけ差し替える。
  await page.route(
    '**/api/search/v1/sources',
    (route) => route.fulfill({ headers: { 'x-loreley-guest': '0' }, json: sourcesBody('private') }),
    { times: 1 },
  )

  // 「新しい会話」は一覧を読み直す。書きかけの文は、画面を捨てれば残らない。
  await question(page).fill('書きかけ')
  const reloaded = page.waitForEvent('load')
  await page.getByRole('button', { name: '新しい会話', exact: true }).click()
  await reloaded

  await expect(question(page)).toHaveValue('')
})

test('閲覧できるデータソースがなければ、ログインを勧める', async ({ page }) => {
  await openAsGuest(page, { sources: { body: sourcesBody() } })

  await expect(
    page.getByText(
      '閲覧できるデータソースがありません。ログインすると、閲覧できる場合があります。',
    ),
  ).toBeVisible()
})
