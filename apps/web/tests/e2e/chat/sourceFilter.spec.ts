// Chat View のデータソースの絞り込み(CF 3.5、CV3)。API はモック。
import type { Page } from '@playwright/test'

import {
  answered,
  defaultSourcesBody,
  deltaFrame,
  doneFrame,
  sourcesBody,
} from '../../support/chat/events'
import { mockChatApi } from '../../support/chat/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'

const ANSWER = { events: deltaFrame('回答です[出典1]。') + doneFrame(answered()) }

/** 狭い幅で、タグの欄があふれる数と長さ。 */
const MANY_IDS = Array.from({ length: 16 }, (_, i) => `demo-department-${i + 10}-shared-documents`)

const question = (page: Page) => page.getByRole('textbox', { name: '質問' })
const sendButton = (page: Page) => page.getByRole('button', { name: '送信' })
const sourceRow = (page: Page) => page.getByRole('group', { name: 'データソース' })
const chooseButton = (page: Page) => page.getByRole('button', { name: 'データソースを選ぶ' })
const changeButton = (page: Page) => page.getByRole('button', { name: '新しい会話で対象を変更' })
const menu = (page: Page) => page.getByTestId('q1-source-menu')
const option = (page: Page, sourceId: string) =>
  page.getByTestId(`q1-source-option-${sourceId}`).getByRole('checkbox')
const chosenList = (page: Page) => page.getByRole('list', { name: /選択中のデータソース/ })

async function choose(page: Page, ...sourceIds: string[]): Promise<void> {
  await chooseButton(page).click()
  for (const sourceId of sourceIds) await option(page, sourceId).check()
  await menu(page).getByRole('button', { name: '閉じる' }).click()
  await expect(menu(page)).toBeHidden()
}

async function ask(page: Page, text: string): Promise<void> {
  await question(page).fill(text)
  await question(page).press('Enter')
  await expect(page.getByRole('article').last()).toContainText('回答です')
}

test('複数を選んで質問すると、追加の質問にも同じ範囲を送る', async ({ page }) => {
  const api = await mockChatApi(page, { answers: [ANSWER] })
  await page.goto('./')
  await expect(sourceRow(page)).toContainText('すべて')

  await choose(page, 'demo-wiki', 'demo-handbook')
  await expect(chosenList(page).getByRole('listitem')).toHaveText(['demo-handbook', 'demo-wiki'])
  await ask(page, '質問1')
  await ask(page, '質問2')

  expect(api.answerRequests.map((request) => request.source_ids)).toEqual([
    ['demo-handbook', 'demo-wiki'],
    ['demo-handbook', 'demo-wiki'],
  ])
})

test('未選択では、`source_ids` の項目を送らない', async ({ page }) => {
  const api = await mockChatApi(page, { answers: [ANSWER] })
  await page.goto('./')

  await ask(page, '質問')

  expect(api.answerRequests[0]).not.toHaveProperty('source_ids')
})

test('会話中は読み取り専用で、「新しい会話で対象を変更」で選び直せる', async ({ page }) => {
  const api = await mockChatApi(page, { answers: [ANSWER, 'hang', ANSWER] })
  await page.goto('./')
  await choose(page, 'demo-wiki')
  await ask(page, '質問1')

  await expect(sourceRow(page)).toContainText('1 件')
  await expect(chooseButton(page)).toHaveCount(0)

  await question(page).fill('質問2')
  await question(page).press('Enter')
  await expect(changeButton(page)).toHaveAttribute('aria-disabled', 'true')
  await changeButton(page).click({ force: true })
  await expect(page.getByRole('article')).toHaveCount(2)

  await page.getByRole('button', { name: '中止' }).click()
  await question(page).fill('書きかけ')
  await changeButton(page).click()

  await expect(page.getByRole('article')).toHaveCount(0)
  await expect(chooseButton(page)).toBeFocused()
  await expect(question(page)).toHaveValue('書きかけ')
  await expect(chosenList(page)).toContainText('demo-wiki')
  await expect.poll(() => api.sourceRequests).toBe(2)

  await choose(page, 'demo-handbook')
  await ask(page, '質問3')
  expect(api.answerRequests.at(-1)!.source_ids).toEqual(['demo-handbook', 'demo-wiki'])
})

test('メニューを開いたまま「送信」を押すと、付けたチェックを反映して送る', async ({ page }) => {
  const api = await mockChatApi(page, { answers: [ANSWER] })
  await page.goto('./')
  await question(page).fill('質問')
  await chooseButton(page).click()
  await option(page, 'demo-wiki').check()

  await sendButton(page).click()

  await expect.poll(() => api.answerRequests.length).toBe(1)
  expect(api.answerRequests[0]!.source_ids).toEqual(['demo-wiki'])
  await expect(menu(page)).toBeHidden()
  await expect(chosenList(page)).toContainText('demo-wiki')
  // 閉じるメニューがフォーカスを奪わない。
  await expect(page.getByRole('article')).toContainText('回答です')
  await expect(sendButton(page)).toBeFocused()
})

test('キーボードだけで、選んで質問し、選び直せる', async ({ page }) => {
  const api = await mockChatApi(page, { answers: [ANSWER] })
  await page.goto('./')
  await question(page).fill('質問')

  await page.keyboard.press('Tab')
  await page.keyboard.press('Tab')
  await expect(chooseButton(page)).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(option(page, 'demo-handbook')).toBeFocused()
  await page.keyboard.press('Space')
  await page.keyboard.press('Escape')
  await expect(chooseButton(page)).toBeFocused()
  await question(page).press('Enter')
  await expect(page.getByRole('article')).toContainText('回答です')
  expect(api.answerRequests[0]!.source_ids).toEqual(['demo-handbook'])

  await question(page).focus()
  await page.keyboard.press('Tab')
  await page.keyboard.press('Tab')
  await expect(changeButton(page)).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(chooseButton(page)).toBeFocused()
})

test('一覧の取得に失敗しても質問でき、再試行で選べる。入力欄は動かない', async ({ page }) => {
  const api = await mockChatApi(page, { sources: 'hang' })
  await page.goto('./')
  await expect(chooseButton(page)).toBeDisabled()
  const inputBox = await question(page).boundingBox()

  api.setSources({ status: 503, body: {} })
  await page.reload()
  await expect(page.getByRole('alert')).toContainText(
    'データソースの一覧を取得できません。すべてのデータソースを対象に回答します。',
  )
  expect(await question(page).boundingBox()).toEqual(inputBox)

  api.setSources({ body: defaultSourcesBody() })
  await page.getByRole('button', { name: '再試行' }).click()

  await expect(chooseButton(page)).toBeFocused()
  expect(await question(page).boundingBox()).toEqual(inputBox)
})

test('読み直した一覧にないデータソースは、外さずに示す', async ({ page }) => {
  const api = await mockChatApi(page, { answers: [ANSWER] })
  await page.goto('./')
  await choose(page, 'demo-wiki')
  await ask(page, '質問1')
  api.setSources({ body: sourcesBody('demo-handbook') })

  await changeButton(page).click()

  await expect(chosenList(page)).toContainText('一覧にありません')
  await expect(sourceRow(page)).toContainText(
    '一覧にないデータソースからは、文書が見つかりません。',
  )
  await ask(page, '質問2')
  expect(api.answerRequests.at(-1)!.source_ids).toEqual(['demo-wiki'])
  await expect(sourceRow(page)).toContainText('一覧にありません')
})

test('データソースの登録が 0 件なら、行を出さない', async ({ page }) => {
  const api = await mockChatApi(page, { sources: { body: sourcesBody() }, answers: [ANSWER] })
  await page.goto('./')
  await expect.poll(() => api.sourceRequests).toBe(1)

  await expect(sourceRow(page)).toHaveCount(0)
  await ask(page, '質問')
  await expect(sourceRow(page)).toHaveCount(0)
})

test('絞り込んで見つからないときは、選んだ中だけを探したことを示す', async ({ page }) => {
  await mockChatApi(page, {
    answers: [{ events: doneFrame(answered({ outcome: 'not_found', citations: [] })) }],
  })
  await page.goto('./')
  await choose(page, 'demo-wiki')

  await question(page).fill('質問')
  await question(page).press('Enter')

  await expect(page.getByRole('article')).toContainText(
    '選択したデータソースの中だけを探しました。',
  )
  await expect(page.locator('p[role="status"].sr-only')).toContainText(
    '選択したデータソースの中だけを探しました',
  )
})

for (const [width, height] of [
  [375, 667],
  [320, 640],
] as const) {
  test(`${width}x${height}: 多く選んでも、はみ出さず、タグの欄の中でスクロールする`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height })
    await mockChatApi(page, {
      sources: { body: sourcesBody(...MANY_IDS) },
      answers: [ANSWER],
    })
    await page.goto('./')
    await choose(page, ...MANY_IDS)

    const listHeight = async () => (await chosenList(page).boundingBox())!.height
    expect(await listHeight()).toBeLessThanOrEqual(128)
    await expect(chosenList(page)).toHaveAttribute('tabindex', '0')
    await expectNoHorizontalOverflow(page)

    await ask(page, '質問')
    expect(await listHeight()).toBeLessThanOrEqual(68)
    await expectNoHorizontalOverflow(page)
    await expect(question(page)).toBeInViewport()
    await expect(changeButton(page)).toBeInViewport()
    // 固定した帯が、会話を読む範囲を残す。
    const dock = (await page.locator('#chat-dock').boundingBox())!
    expect(dock.height).toBeLessThan(height / 2)

    // タグの欄は、キーボードで中をスクロールできる。
    await changeButton(page).focus()
    await page.keyboard.press('Tab')
    await expect(chosenList(page)).toBeFocused()
    await page.keyboard.press('ArrowDown')
    await expect.poll(() => chosenList(page).evaluate((list) => list.scrollTop)).toBeGreaterThan(0)
  })
}
