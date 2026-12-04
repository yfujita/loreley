// X1 文書の確認の E2E(API はモック。documents 1〜11 章・E 5.5・5.6)。幅ごとの見え方(横スクロールなし)を確かめる。
import type { Page } from '@playwright/test'

import { expect, test } from '../../../support/shared/e2eTest'
import { openDocuments, tab } from './documentsHelpers'

test.describe('X1: 幅ごとの見え方(documents 10 章)', () => {
  async function horizontalOverflow(page: Page): Promise<boolean> {
    return page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    )
  }

  for (const width of [1280, 1024, 840, 768, 375] as const) {
    test(`${width}px: ページ全体の横スクロールがない(4 つのタブすべてで)`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await openDocuments(page)

      for (const name of [/^スキップ/, /^抽出失敗/, /^原本サイズ超過/, /^要約未生成/]) {
        // 375px はタブの列だけを横にスクロールできる。クリックで選ぶ前に画面内へ寄せる
        await tab(page, name).scrollIntoViewIfNeeded()
        await tab(page, name).click()
        await expect(tab(page, name)).toHaveAttribute('aria-selected', 'true')
        await expect(page.getByRole('tabpanel')).toBeVisible()
        expect(await horizontalOverflow(page)).toBe(false)
      }
    })
  }

  test('1280px(1145px 以上): 表は全列+補足行(文書の下に回数・連続・ジョブ)。サイドバー常時', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page)

    const table = page.getByTestId('x1-table-skipped')
    await expect(table.locator('thead th')).toHaveText([
      '文書',
      '理由',
      '既存・新規',
      '初回 / 直近',
    ])
    const firstRow = table.locator('tbody tr').first()
    await expect(firstRow.locator('.skipped-document-cell__sub')).toContainText(
      '試行 3 回 · 連続 5 回 ·',
    )
    await expect(firstRow).toContainText('初回')
    await expect(page.getByRole('navigation', { name: 'メインメニュー' })).toBeVisible()
  })

  test('1024px(840〜1144px): 見出しは「直近」。初回の行・既存・新規の補足文(見える文言)を省く(読み上げ用に残す)。タブの余白は 10px', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1024, height: 900 })
    await openDocuments(page)

    const table = page.getByTestId('x1-table-skipped')
    await expect(table.locator('thead th')).toHaveText(['文書', '理由', '既存・新規', '直近'])
    const firstRow = table.locator('tbody tr').first()
    await expect(firstRow).not.toContainText('初回')
    await expect(firstRow.locator('.existence-cell__note')).toHaveText('古い内容で検索に残る')
    // 視覚的に隠す(1px 角)。読み上げには残る
    const noteBox = await firstRow.locator('.existence-cell__note').boundingBox()
    expect(noteBox?.width ?? 0).toBeLessThanOrEqual(1)
    expect(await tab(page, /^スキップ/).evaluate((el) => getComputedStyle(el).paddingLeft)).toBe(
      '10px',
    )
  })

  test('1024px: 抽出失敗・要約未生成は形式を文書の補足行へ移す', async ({ page }) => {
    await page.setViewportSize({ width: 1024, height: 900 })
    await openDocuments(page, {}, { path: 'documents?source=demo-handbook&tab=extract-failed' })

    const table = page.getByTestId('x1-table-extract-failed')
    await expect(table.locator('thead th')).toHaveText(['文書', 'サイズ', '更新日', '存在確認日時'])
    await expect(
      table.locator('tbody tr').first().locator('.titled-document-cell__sub'),
    ).toHaveText('application/pdf')
  })

  test('1280px: タブの余白は 16px', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openDocuments(page)

    expect(await tab(page, /^スキップ/).evaluate((el) => getComputedStyle(el).paddingLeft)).toBe(
      '16px',
    )
  })

  test('768px(840px 未満): ナビはドロワー。行を積み、ラベル付きで全項目(回数・ジョブも)を出す。補足行は出さない', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 768, height: 900 })
    await openDocuments(page)

    // 閉じている間のドロワーは inert(フォーカスも読み上げも届かない)
    await expect(page.getByRole('navigation', { name: 'メインメニュー' })).toHaveAttribute(
      'inert',
      '',
    )
    const firstRow = page.getByTestId('x1-table-skipped').locator('tbody tr').first()
    for (const label of ['文書', '理由', '既存・新規', '回数', '初回 / 直近', 'ジョブ']) {
      await expect(firstRow).toContainText(label)
    }
    await expect(firstRow.locator('.skipped-document-cell__sub')).toHaveCount(0)
  })

  test('375px: タブが収まらないため、タブの列だけを横にスクロールできる。操作できる要素は高さ 44px 以上', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openDocuments(page)

    // 末尾のタブへ移る(列が横にスクロールして画面内に入る)
    await tab(page, /^要約未生成/).scrollIntoViewIfNeeded()
    await tab(page, /^要約未生成/).click()
    await expect(tab(page, /^要約未生成/)).toHaveAttribute('aria-selected', 'true')
    const box = await tab(page, /^要約未生成/).boundingBox()
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(44)
    expect(box ? box.x + box.width : 0).toBeLessThanOrEqual(375 + 1)
    const updateButton = await page.getByRole('button', { name: '更新' }).boundingBox()
    expect(updateButton?.height ?? 0).toBeGreaterThanOrEqual(44)
  })
})
