// Search View の Chat View への導線(有効なときだけ出し、後から現れても他の要素を動かさない)。
import type { Page } from '@playwright/test'

import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { mockSearchApi, type MockedResponse } from '../../support/search/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'

const ENABLED: MockedResponse = {
  body: { enabled: true, llm_host: 'llm.example.com', llm_model: 'demo-model' },
}

const link = (page: Page) => page.getByRole('link', { name: 'チャットで質問' })

function mockSearch(page: Page, chatStatus?: MockedResponse) {
  return mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.noMatches() },
    ...(chatStatus && { chatStatus }),
  })
}

for (const [name, status] of [
  ['無効', { body: { enabled: false, llm_host: null, llm_model: null } }],
  ['読み込みに失敗', { status: 502, html: '<html></html>' }],
] as const) {
  test(`${name}なら導線を出さない`, async ({ page }) => {
    await mockSearch(page, status)
    // 応答が届く前は、どの結果でも導線がないので、応答を待ってから確かめる。
    const response = page.waitForResponse((candidate) =>
      candidate.url().endsWith('/api/chat/v1/status'),
    )
    await page.goto('./')
    await (await response).finished()
    await expect(page.getByRole('search')).toBeVisible()

    await expect(link(page)).toHaveCount(0)
  })
}

for (const width of [1440, 1000, 390, 320]) {
  for (const [shape, url] of [
    ['入力前', './'],
    ['結果', './?q=a'],
  ] as const) {
    test(`${width}px の${shape}: 有効なら導線を出し、検索欄の位置を変えず、重ならない`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 800 })
      let release: (response: MockedResponse) => void = () => {}
      const status = new Promise<MockedResponse>((resolve) => (release = resolve))
      await mockSearchApi(page, {
        sources: { body: sources.list() },
        documents: { body: searchResults.noMatches() },
        chatStatus: () => status,
      })
      await page.goto(url)
      const search = page.getByRole('search')
      await expect(search).toBeVisible()
      await expect(link(page)).toHaveCount(0)
      const before = await search.boundingBox()
      release(ENABLED)

      await expect(link(page)).toHaveAttribute('href', '/chat/')
      expect(await search.boundingBox()).toEqual(before)
      const linkBox = (await link(page).boundingBox())!
      // `form` は結果の上部バーで横幅いっぱいになるので、見えている入力欄と「検索」ボタンに重ならないことを確かめる。
      for (const control of [
        page.getByRole('searchbox'),
        search.getByRole('button', { name: '検索', exact: true }),
      ]) {
        const box = (await control.boundingBox())!
        const isAbove = linkBox.y + linkBox.height <= box.y
        const isRight = linkBox.x >= box.x + box.width
        expect(isAbove || isRight).toBe(true)
      }
      // ロゴは、入力前は中央に、結果では導線と同じ上部バーに出る。
      const logo = (await page.locator('.app-logo:visible').boundingBox())!
      const isApartFromLogo =
        linkBox.x >= logo.x + logo.width ||
        linkBox.x + linkBox.width <= logo.x ||
        linkBox.y >= logo.y + logo.height ||
        linkBox.y + linkBox.height <= logo.y
      expect(isApartFromLogo).toBe(true)
      expect(linkBox.x).toBeGreaterThanOrEqual(0)
      expect(linkBox.x + linkBox.width).toBeLessThanOrEqual(width)
      await expectNoHorizontalOverflow(page)
    })
  }
}
