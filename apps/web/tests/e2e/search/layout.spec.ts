// 375px と 1280px の配置と、タイトルの色(UI v0.2 4・5・7 章、SFE 9.2)。寸法は CSS で決まるので、実ブラウザで測る。
// 検索欄の横位置と幅が変わらないことは `searchForm.spec.ts`、本文プレビューの全画面は `preview.spec.ts`。
import type { Locator, Page } from '@playwright/test'

import { documentContent } from '../../support/search/fixtures/documentContent'
import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { mockSearchApi } from '../../support/search/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'

const TITLE_BLUE = 'rgb(26, 13, 171)'
// 未入力のロゴの幅の、設計の基準の実測値(px)。600px 未満はロゴが小さくなる。
const IDLE_LOGO_WIDTH = 232.75
const NARROW_IDLE_LOGO_WIDTH = 187.77

const searchField = (page: Page) => page.locator('.v-field')
const keywordInput = (page: Page) => page.getByRole('searchbox', { name: 'キーワード' })
const logo = (page: Page) => page.getByText('Loreley').locator('..')
const mascot = (page: Page) => page.locator('header img')
const sourceFilter = (page: Page) => page.getByTestId('q1-source-filter')
const sourceFilterLabel = (page: Page) =>
  sourceFilter(page).getByText('データソース', { exact: true })
const chooseSources = (page: Page) => page.getByRole('button', { name: 'データソースを選ぶ' })
const sourceMenu = (page: Page) => page.getByTestId('q1-source-menu')
const resultList = (page: Page) => page.getByTestId('q1-results')
const firstRow = (page: Page) => resultList(page).getByRole('article').first()
const title = (row: Locator) => row.getByRole('heading', { level: 3 })
const firstTerm = (row: Locator) => row.locator('dt').first()
const firstDescription = (row: Locator) => row.locator('dd').first()
const previewButton = (row: Locator) => row.getByRole('button', { name: /^本文をプレビュー/ })
const pagination = (page: Page) => page.getByTestId('q1-pagination')
const pageButtons = (page: Page) => pagination(page).getByRole('button')

async function boxOf(locator: Locator) {
  const box = await locator.boundingBox()
  if (box === null) throw new Error('not visible')
  const { x, y, width, height } = box
  return {
    x: Math.round(x),
    y: Math.round(y),
    width: Math.round(width),
    height: Math.round(height),
    right: Math.round(x + width),
    bottom: Math.round(y + height),
    centerX: Math.round(x + width / 2),
  }
}

/** `path` を開き、データソースの一覧まで表示する。結果は 128 件の中の指定の位置。 */
async function openPage(page: Page, path: string) {
  await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: (searchParams) => ({
      body: searchResults.page(Number(searchParams.get('offset') ?? 0), 128),
    }),
    document: { body: documentContent.firstPage() },
  })
  await page.goto(path)
  await expect(chooseSources(page)).toBeEnabled()
}

/**
 * ロゴの幅は本文フォントの字幅で変わる(CI の Linux では、macOS と別のフォントになる)。
 * ロゴとキャラクターの間は、ロゴの幅を固定して、CSS で決めた配置だけを確かめる。
 */
async function fixLogoWidth(page: Page, widthPx: number) {
  await page.addStyleTag({ content: `.search-logo { width: ${widthPx}px }` })
}

test.describe('1280px', () => {
  test.use({ viewport: { width: 1280, height: 800 } })

  test('未入力は、ロゴ・検索欄・データソースの行を中央に並べ、キャラクターを検索欄の右端の上に置く', async ({
    page,
  }) => {
    await openPage(page, './')

    const field = await boxOf(searchField(page))
    expect(field).toMatchObject({ centerX: 640, width: 640, height: 56 })
    const logoBox = await boxOf(logo(page))
    expect(logoBox.centerX).toBeCloseTo(640, -1)
    expect(logoBox.bottom).toBeLessThan(field.y)
    const label = await boxOf(sourceFilterLabel(page))
    const button = await boxOf(chooseSources(page))
    expect(Math.abs((label.x + button.right) / 2 - 640)).toBeLessThanOrEqual(1)
    // 下端は検索欄に 6px 重なり、右端は検索欄の 8px 内側。
    expect(await boxOf(mascot(page))).toMatchObject({
      height: 176,
      right: field.right - 8,
      bottom: field.y + 6,
    })
  })

  test('検索後は、72px の 1 段の上部バーと、中央の 720px の列に揃える', async ({ page }) => {
    await openPage(page, './?q=a')
    const row = firstRow(page)
    await expect(row).toBeVisible()

    expect(await boxOf(searchField(page))).toMatchObject({ centerX: 640, height: 48, y: 12 })
    const logoBox = await boxOf(logo(page))
    expect(logoBox.x).toBe(32)
    expect(logoBox.y + logoBox.height / 2).toBeCloseTo(36, 0)

    const column = { x: 280, width: 720, right: 1000 }
    for (const part of [sourceFilter(page), resultList(page), pagination(page)]) {
      expect(await boxOf(part)).toMatchObject(column)
    }

    // 項目名の列は 88px(間 16px)で、プレビューのボタンは内容の列に揃う。スコアと更新日は列の右端。
    const term = await boxOf(firstTerm(row))
    const description = await boxOf(firstDescription(row))
    expect(term).toMatchObject({ x: column.x, width: 88 })
    expect(description.x).toBe(column.x + 104)
    expect((await boxOf(previewButton(row))).x).toBe(description.x)
    expect((await boxOf(row.getByText('スコア'))).right).toBe(column.right)
    expect((await boxOf(row.getByText('更新'))).right).toBe(column.right)

    // ページ番号は 36px の 1 行で、右端に寄る。
    const buttons = await Promise.all((await pageButtons(page).all()).map(boxOf))
    expect(new Set(buttons.map((button) => button.y)).size).toBe(1)
    expect(new Set(buttons.map((button) => button.height))).toEqual(new Set([36]))
    expect(Math.max(...buttons.map((button) => button.right))).toBe(column.right)
  })

  test('データソースのメニューは、起動ボタンの真下に出る', async ({ page }) => {
    await openPage(page, './?q=a')
    const button = await boxOf(chooseSources(page))

    await chooseSources(page).click()

    await expect(sourceMenu(page)).toBeVisible()
    await expect
      .poll(() => boxOf(sourceMenu(page)))
      .toMatchObject({
        x: button.x,
        y: button.bottom + 4,
        width: 440,
      })
  })

  test('本文プレビューは、幅 880px のカードを中央に出す', async ({ page }) => {
    await openPage(page, './?q=a')

    await previewButton(firstRow(page)).click()

    const card = page.getByTestId('dlg-preview').locator('.v-card')
    await expect.poll(() => boxOf(card)).toMatchObject({ x: 200, width: 880 })
  })
})

test.describe('1024px', () => {
  test.use({ viewport: { width: 1024, height: 800 } })

  test('検索後の上部バーは、ロゴの段と中央の検索欄の段の 2 段になる', async ({ page }) => {
    await openPage(page, './?q=a')

    const field = await boxOf(searchField(page))
    expect(field).toMatchObject({ centerX: 512, width: 640, y: 48, height: 48 })
    const logoBox = await boxOf(logo(page))
    expect(logoBox.x).toBe(24)
    expect(logoBox.bottom).toBeLessThanOrEqual(field.y)
    // バーの帯は 112px。データソースの行は、その 16px 下。
    expect((await boxOf(sourceFilter(page))).y).toBeGreaterThanOrEqual(112 + 16)
    await expectNoHorizontalOverflow(page)
  })
})

test.describe('375px', () => {
  test.use({ viewport: { width: 375, height: 667 } })

  const content = { x: 16, width: 343, right: 359 }

  test('未入力は、ロゴとデータソースの行を左に寄せ、検索欄を幅いっぱいにする', async ({ page }) => {
    await openPage(page, './')

    const field = await boxOf(searchField(page))
    expect(field).toMatchObject({ ...content, height: 52 })
    expect((await boxOf(logo(page))).x).toBe(content.x)
    expect((await boxOf(sourceFilterLabel(page))).x).toBe(content.x)
    expect(await boxOf(page.getByRole('button', { name: '検索', exact: true }))).toMatchObject({
      height: 44,
    })
    expect((await boxOf(chooseSources(page))).height).toBe(44)
    expect(await boxOf(mascot(page))).toMatchObject({ height: 120, right: field.right - 8 })
    await expectNoHorizontalOverflow(page)
  })

  test('検索後は、2 段の上部バーにし、結果の項目とページングを縦に積む', async ({ page }) => {
    await openPage(page, './?q=a&page=5')
    const row = firstRow(page)
    await expect(row).toBeVisible()

    const field = await boxOf(searchField(page))
    expect(field).toMatchObject({ ...content, y: 48, height: 52 })
    expect((await boxOf(logo(page))).bottom).toBeLessThanOrEqual(field.y)
    for (const part of [sourceFilter(page), resultList(page), pagination(page)]) {
      expect(await boxOf(part)).toMatchObject(content)
    }

    // スコアはタイトルの下の行、項目名は内容の上、出典の所在はタグの下の行。
    const titleBox = await boxOf(title(row))
    expect((await boxOf(row.getByText('スコア'))).y).toBeGreaterThanOrEqual(titleBox.bottom)
    const term = await boxOf(firstTerm(row))
    const description = await boxOf(firstDescription(row))
    expect(term.x).toBe(content.x)
    expect(description.x).toBe(content.x)
    expect(description.y).toBeGreaterThanOrEqual(term.bottom)
    const sourceTag = await boxOf(row.getByText('demo-handbook'))
    expect((await boxOf(row.getByText('/handbook/'))).y).toBeGreaterThanOrEqual(sourceTag.bottom)
    expect(await boxOf(previewButton(row))).toMatchObject({ x: content.x, height: 44 })

    // 中間のページでも、番号(3 個と省略)と前後のボタンは 44px の 1 行に収まる。
    const buttons = await Promise.all((await pageButtons(page).all()).map(boxOf))
    expect(new Set(buttons.map((button) => button.y)).size).toBe(1)
    for (const button of buttons) expect(button).toMatchObject({ width: 44, height: 44 })
    await expectNoHorizontalOverflow(page)
  })

  test('出典の行は、タグと所在が短くても縦に積む', async ({ page }) => {
    const response = searchResults.page(0, 1)
    const items = response.items.map((item) => ({ ...item, source_id: 'wiki', path: '/a.md' }))
    await mockSearchApi(page, {
      sources: { body: sources.list() },
      documents: { body: { ...response, items } },
    })
    await page.goto('./?q=a')
    const row = firstRow(page)

    const sourceTag = await boxOf(row.getByText('wiki', { exact: true }))
    const location = await boxOf(row.getByText('/a.md'))
    const updated = await boxOf(row.getByText('更新'))
    expect(location.x).toBe(content.x)
    expect(location.y).toBeGreaterThanOrEqual(sourceTag.bottom)
    expect(updated.x).toBe(content.x)
    expect(updated.y).toBeGreaterThanOrEqual(location.bottom)
  })

  test('データソースのメニューは、画面幅 −32px で、画面の中に収まる', async ({ page }) => {
    await openPage(page, './?q=a')

    await chooseSources(page).click()

    await expect(sourceMenu(page)).toBeVisible()
    await expect.poll(async () => (await boxOf(sourceMenu(page))).width).toBe(content.width)
    const menu = await boxOf(sourceMenu(page))
    expect(menu.x).toBeGreaterThanOrEqual(0)
    expect(menu.right).toBeLessThanOrEqual(375)
  })
})

// ロゴは中央、キャラクターは検索欄の右端にあるので、600px に近いほど間が詰まる。
for (const { width, height } of [
  { width: 600, height: 120 },
  { width: 667, height: 120 },
  { width: 668, height: 176 },
]) {
  test.describe(`${width}px`, () => {
    test.use({ viewport: { width, height: 800 } })

    test(`未入力は、ロゴと ${height}px のキャラクターの間を 40px 以上空ける`, async ({ page }) => {
      await openPage(page, './')
      await fixLogoWidth(page, IDLE_LOGO_WIDTH)

      const logoBox = await boxOf(logo(page))
      const mascotBox = await boxOf(mascot(page))
      expect(mascotBox.height).toBe(height)
      expect(mascotBox.x - logoBox.right).toBeGreaterThanOrEqual(40)
      expect(mascotBox.bottom).toBe((await boxOf(searchField(page))).y + 6)
      // 上の余白は 176px のキャラクターの値のままにして、大きさで検索欄の位置を変えない。
      await expect(page.locator('header')).toHaveCSS('padding-top', '136px')
    })
  })
}

// 600px 未満はロゴを左に寄せる。キャラクターは、重ならない幅でだけ出す。
for (const width of [360, 375]) {
  test.describe(`${width}px のロゴとキャラクター`, () => {
    test.use({ viewport: { width, height: 667 } })

    test('未入力は、キャラクターをロゴに重ねない', async ({ page }) => {
      await openPage(page, './')
      await fixLogoWidth(page, NARROW_IDLE_LOGO_WIDTH)

      expect((await boxOf(mascot(page))).x).toBeGreaterThanOrEqual((await boxOf(logo(page))).right)
    })
  })
}

test.describe('359px', () => {
  test.use({ viewport: { width: 359, height: 667 } })

  test('未入力は、キャラクターを出さない', async ({ page }) => {
    await openPage(page, './')

    await expect(mascot(page)).toBeAttached()
    await expect(mascot(page)).toBeHidden()
  })
})

test.describe('320px', () => {
  test.use({ viewport: { width: 320, height: 640 } })

  test('キャラクターを出さず、ページ番号が折り返しても横にはみ出さない', async ({ page }) => {
    await openPage(page, './')
    await expect(mascot(page)).toBeHidden()

    await keywordInput(page).fill('a')
    await keywordInput(page).press('Enter')

    await expect(pagination(page)).toBeVisible()
    await expectNoHorizontalOverflow(page)
  })
})

test('一覧のタイトルは、リンクでもテキストでも同じ青', async ({ page }) => {
  await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.mixed() },
  })

  await page.goto('./?q=a')

  await expect(title(firstRow(page)).getByRole('link')).toHaveCSS('color', TITLE_BLUE)
  const rows = await resultList(page).getByRole('article').all()
  expect(rows).toHaveLength(4)
  for (const row of rows) await expect(title(row)).toHaveCSS('color', TITLE_BLUE)
})
