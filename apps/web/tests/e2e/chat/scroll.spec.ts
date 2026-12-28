// Chat View のスクロール(CV 4.2・6 章、WCAG 2.4.11)。
import type { Locator, Page } from '@playwright/test'

import { answered, deltaFrame, doneFrame } from '../../support/chat/events'
import { type ChatApiTable, mockChatApi } from '../../support/chat/mockApi'
import { expect, test } from '../../support/shared/e2eTest'

const LONG_ANSWER = Array.from({ length: 30 }, (_, i) => `段落 ${i + 1} の文です。`).join('\n\n')

const question = (page: Page) => page.getByRole('textbox', { name: '質問' })
const scrollY = (page: Page) => page.evaluate(() => window.scrollY)

async function ask(page: Page, text: string, count: number): Promise<void> {
  await question(page).fill(text)
  await question(page).press('Enter')
  await expect(page.getByRole('article')).toHaveCount(count)
  await expect(page.getByRole('status')).toContainText('回答が完了しました')
  // 送信時のスクロール(次の描画の後)が済んでから、次の操作へ進む。
  await expectAtTop(page)
}

/** 最後の質問が、固定した上部バーのすぐ下にある。 */
async function expectAtTop(page: Page): Promise<void> {
  const header = (await page.getByRole('banner').boundingBox())!
  const heading = page.getByRole('heading', { level: 2 }).last()
  await expect.poll(async () => (await heading.boundingBox())!.y).toBeLessThan(header.height + 40)
  expect((await heading.boundingBox())!.y).toBeGreaterThanOrEqual(header.height - 1)
}

const LONG_ANSWERED = { events: deltaFrame(LONG_ANSWER) + doneFrame(answered()) }

async function openWithAnswer(
  page: Page,
  width: number,
  height: number,
  answers: ChatApiTable['answers'] = [LONG_ANSWERED],
): Promise<void> {
  await page.setViewportSize({ width, height })
  await mockChatApi(page, { answers })
  await page.goto('./')
  await ask(page, '質問', 1)
}

for (const [width, height] of [
  [1280, 720],
  [375, 667],
] as const) {
  test(`${width}x${height}: 入力欄に文字を打っても、ページは動かない`, async ({ page }) => {
    await openWithAnswer(page, width, height)
    await page.evaluate(() => window.scrollTo(0, 200))
    await question(page).focus()
    const before = await scrollY(page)

    await question(page).pressSequentially('abc')
    await question(page).press('Shift+Enter')
    await question(page).pressSequentially('def')

    await expect(question(page)).toHaveValue('abc\ndef')
    expect(await scrollY(page)).toBe(before)
  })

  test(`${width}x${height}: 短い回答で入力欄の行を消しても、ページは動かない`, async ({ page }) => {
    await openWithAnswer(page, width, height, [
      { events: deltaFrame('短い回答') + doneFrame(answered()) },
    ])
    // 高さの反映(CSS 変数)が追いつくまで待つ。
    const settled = () =>
      expect
        .poll(() =>
          page.locator('#chat-dock').evaluate((dock) => {
            const applied = document.documentElement.style.getPropertyValue('--q-dock-h')
            return parseFloat(applied) - dock.getBoundingClientRect().height
          }),
        )
        .toBe(0)
    const heightOf = async () => (await question(page).boundingBox())!.height
    const before = await scrollY(page)
    expect(before).toBeGreaterThan(0)

    await question(page).pressSequentially('a')
    await question(page).press('Shift+Enter')
    await question(page).press('Shift+Enter')
    await settled()
    const threeLines = await heightOf()
    await question(page).press('Backspace')
    await expect.poll(heightOf).toBeLessThan(threeLines)
    await settled()

    expect(await scrollY(page)).toBe(before)
  })

  test(`${width}x${height}: 長い質問を送っても、質問は上部バーの下まで寄る`, async ({ page }) => {
    // 2 回目は応答を返さない。回答の本文があると、`min-height` が足りなくても寄せられてしまう。
    await openWithAnswer(page, width, height, [LONG_ANSWERED, 'hang'])
    const heightOf = async () => (await question(page).boundingBox())!.height
    const oneLine = await heightOf()

    await question(page).fill(Array(8).fill('長い質問の行です。').join('\n'))
    await expect.poll(heightOf).toBeGreaterThan(oneLine + 100)
    await question(page).press('Enter')

    await expect(page.getByRole('button', { name: '中止' })).toBeVisible()
    await expect(page.getByRole('article')).toHaveCount(2)
    await expectAtTop(page)
  })
}

test('キーボードの移動先は、固定した上部バーと入力欄に隠れない', async ({ page }) => {
  await openWithAnswer(page, 1280, 720)
  await ask(page, '追加の質問', 2)
  const citations = page.getByRole('link', { name: /在宅勤務規程/ })
  const header = (await page.getByRole('banner').boundingBox())!
  // 本文を隠すのは、入力欄だけでなく、余白と枠線を含む固定した帯の全体。
  const dock = page.locator('#chat-dock')

  async function expectUncovered(citation: Locator): Promise<void> {
    await expect(citation).toBeFocused()
    const box = (await citation.boundingBox())!
    expect(box.y).toBeGreaterThanOrEqual(header.height - 1)
    expect(box.y + box.height).toBeLessThanOrEqual((await dock.boundingBox())!.y + 1)
  }

  // 出典の上端が、画面の指定の高さに来るようにスクロールする。画面の外に出すと、ブラウザは中央へ寄せて
  // `scroll-padding` がなくても隠れないので、固定部の裏(画面の中)に置く。
  async function placeAt(citation: Locator, y: number): Promise<void> {
    await citation.evaluate((element, top) => {
      window.scrollBy(0, element.getBoundingClientRect().top - top)
    }, y)
    expect((await citation.boundingBox())!.y).toBeCloseTo(y, -1)
  }

  // 入力欄から Shift+Tab で、入力欄の裏にある出典へ戻る(入力欄にフォーカスがある間だけ下を空けないので、
  // 外へ移る瞬間に効くことを確かめる)。
  await question(page).focus()
  await placeAt(citations.last(), (await dock.boundingBox())!.y)
  await page.keyboard.press('Shift+Tab')
  await expectUncovered(citations.last())

  // 上部バーから Tab で、上部バーの裏にある出典へ進む。
  await page.getByRole('button', { name: '新しい会話', exact: true }).focus()
  await placeAt(citations.first(), header.height / 2)
  await page.keyboard.press('Tab')
  await expectUncovered(citations.first())
})
