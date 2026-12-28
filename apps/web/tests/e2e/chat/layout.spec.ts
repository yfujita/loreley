// Chat View の配置(CV 2〜5 章)。jsdom では確かめられない位置・固定・はみ出し。
import type { Page } from '@playwright/test'

import { answered, deltaFrame, doneFrame, errorFrame, statusFrame } from '../../support/chat/events'
import { mockChatApi } from '../../support/chat/mockApi'
import { useStreamingAnswers } from '../../support/chat/streamingFetch'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'

const LONG_ANSWER = [
  Array.from({ length: 30 }, (_, i) => `段落 ${i + 1} の文です。`).join('\n\n'),
  '| 列1 | 列2 |\n| - | - |\n| ' + 'x'.repeat(200) + ' | b |',
  '```\n' + 'y'.repeat(200) + '\n```',
  'https://wiki.example.com/' + 'z'.repeat(200),
].join('\n\n')

const question = (page: Page) => page.getByRole('textbox', { name: '質問' })

async function askLongQuestion(page: Page, text: string): Promise<void> {
  await question(page).fill(text)
  await question(page).press('Enter')
  await expect(page.getByRole('status')).toContainText('回答が完了しました')
}

for (const [width, height] of [
  [1440, 900],
  [390, 844],
  [320, 640],
] as const) {
  test(`${width}x${height}: 横にはみ出さず、上部バーと入力欄は固定される`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await mockChatApi(page, {
      answers: [{ events: deltaFrame(LONG_ANSWER) + doneFrame(answered()) }],
    })
    await page.goto('./')
    await expectNoHorizontalOverflow(page)
    await askLongQuestion(page, '長い'.repeat(100))
    await expectNoHorizontalOverflow(page)

    // 送信した質問は、固定した上部バーのすぐ下に来る。
    const header = (await page.getByRole('banner').boundingBox())!
    const heading = (await page.getByRole('heading', { level: 2 }).boundingBox())!
    expect(header.y).toBe(0)
    expect(header.height).toBe(width < 600 ? 56 : 72)
    expect(heading.y).toBeGreaterThanOrEqual(header.height - 1)
    expect(heading.y).toBeLessThan(header.height + 40)

    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
    await expect(question(page)).toBeInViewport()
    await expect(page.getByRole('button', { name: '新しい会話', exact: true })).toBeInViewport()
  })
}

test('生成中から完了まで、顔の位置と寸法は変わらず、注意のない完了では本文も動かない', async ({
  page,
}) => {
  await mockChatApi(page)
  const streams = await useStreamingAnswers(page)
  await page.goto('./')
  await question(page).fill('質問')
  await question(page).press('Enter')
  const exchange = page.getByRole('article')
  const face = exchange.locator('.mascot-image')
  const body = exchange.getByText('本文の段落です。')

  await expect(exchange).toContainText('考えています')
  const faceBox = await face.boundingBox()
  expect(faceBox).toMatchObject({ width: 56, height: 56 })
  // 短い質問の面は、内容の幅で列の右端に寄る。
  const questionBox = (await exchange.getByRole('heading', { level: 2 }).boundingBox())!
  const columnBox = (await exchange.boundingBox())!
  expect(questionBox.x + questionBox.width).toBeCloseTo(columnBox.x + columnBox.width, 0)
  expect(questionBox.width).toBeLessThan(columnBox.width / 2)

  await streams.send(0, deltaFrame('本文の段落です。'))
  await expect(body).toBeVisible()
  const bodyBox = await body.boundingBox()

  await streams.send(0, doneFrame(answered()))
  await expect(page.getByRole('status')).toContainText('回答が完了しました')

  expect(await face.boundingBox()).toEqual(faceBox)
  expect(await body.boundingBox()).toEqual(bodyBox)
})

for (const [name, ending] of [
  ['出典なし', doneFrame(answered({ outcome: 'no_citation', citations: [] }))],
  ['見つからない', doneFrame(answered({ outcome: 'not_found', citations: [] }))],
  ['失敗', errorFrame('search_failed')],
] as const) {
  test(`${name}で終わっても、顔の位置と寸法は変わらない`, async ({ page }) => {
    await mockChatApi(page)
    const streams = await useStreamingAnswers(page)
    await page.goto('./')
    await question(page).fill('質問')
    await question(page).press('Enter')
    const exchange = page.getByRole('article')
    const face = exchange.locator('.mascot-image')
    await streams.send(0, statusFrame('reading'))
    await expect(exchange).toContainText('文書を読んでいます')
    const faceBox = await face.boundingBox()

    await streams.send(0, ending)
    await expect(exchange).not.toContainText('文書を読んでいます')

    expect(await face.boundingBox()).toEqual(faceBox)
  })
}

// 640x360 は、1280x720 を 200% に拡大した相当。
for (const [width, height] of [
  [640, 360],
  [320, 640],
] as const) {
  test(`${width}x${height}: 生成中の話者の行も、完了後の回答も、横にはみ出さない`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height })
    await mockChatApi(page)
    const streams = await useStreamingAnswers(page)
    await page.goto('./')
    // 区切りのない長い質問(URL など)でも、質問の面が列からはみ出さない。
    await question(page).fill(`https://wiki.example.com/${'a'.repeat(200)}`)
    await question(page).press('Enter')
    await streams.send(0, statusFrame('reading'))
    await expect(page.getByRole('article')).toContainText('文書を読んでいます')
    await expectNoHorizontalOverflow(page)

    await streams.send(0, deltaFrame(LONG_ANSWER) + doneFrame(answered()))
    await expect(page.getByRole('status')).toContainText('回答が完了しました')
    await expectNoHorizontalOverflow(page)
  })
}

test('入力欄は行が増えると伸び、8 行で止まる', async ({ page }) => {
  await mockChatApi(page)
  await page.goto('./')
  const heightOf = async () => (await question(page).boundingBox())!.height
  const oneLine = await heightOf()

  await question(page).fill('a\nb\nc')
  await expect.poll(heightOf).toBeGreaterThan(oneLine + 40)
  await question(page).fill(Array(20).fill('a').join('\n'))
  await expect.poll(heightOf).toBeLessThanOrEqual(8 * 24 + 18 + 1)
})

test('Enter で送信しても、同じ入力欄のままでフォーカスが残る', async ({ page }) => {
  await mockChatApi(page, { answers: ['hang'] })
  await page.goto('./')
  await question(page).fill('質問')
  await question(page).press('Enter')

  await expect(page.getByRole('button', { name: '中止' })).toBeVisible()
  await expect(question(page)).toBeFocused()
})

for (const width of [401, 381, 375, 360, 320]) {
  test(`${width}px: 会話中の上部バーは、左右の端からはみ出さない`, async ({ page }) => {
    await page.setViewportSize({ width, height: 640 })
    await mockChatApi(page, { answers: ['hang'] })
    await page.goto('./')
    await question(page).fill('質問')
    await question(page).press('Enter')

    const bar = page.getByRole('banner')
    for (const item of [
      bar.locator('.app-logo'),
      bar.getByRole('link', { name: /文書を検索/ }),
      bar.getByRole('button', { name: '新しい会話', exact: true }),
    ]) {
      const box = (await item.boundingBox())!
      expect(box.x).toBeGreaterThanOrEqual(16)
      expect(box.x + box.width).toBeLessThanOrEqual(width - 16)
    }
    // 基準幅の 375px では、副題と + を隠さない(CV 2.1・7 章)。
    if (width >= 375) {
      await expect(bar.locator('.app-logo__sub')).toBeVisible()
      await expect(bar.locator('.chat-shell__new .v-btn__prepend')).toBeVisible()
    }
  })
}

test('320px: 日本語の表の列は潰れず、囲みの中で横にスクロールする', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 })
  const columns = ['雇用区分', '申請の期限', '承認する人', '支給の時期', '備考']
  const table = [
    `| ${columns.join(' | ')} |`,
    `| ${columns.map(() => '-').join(' | ')} |`,
    `| ${columns.map(() => '毎月の末日までに所属長へ申請する').join(' | ')} |`,
  ].join('\n')
  await mockChatApi(page, {
    answers: [{ events: deltaFrame(table) + doneFrame(answered()) }],
  })
  await page.goto('./')
  await askLongQuestion(page, '表')

  for (const cell of await page.getByRole('cell').all()) {
    expect((await cell.boundingBox())!.width).toBeGreaterThanOrEqual(70)
  }
  const region = page.getByRole('region', { name: '表' })
  expect(await region.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(true)
  await expectNoHorizontalOverflow(page)
})
