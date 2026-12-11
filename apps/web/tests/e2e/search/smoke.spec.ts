// Search View の E2E の土台の確認(dev サーバー・プロジェクト search-chromium・入口・ルーター)。
// 検索の画面の振る舞いの E2E は Search View の実装タスクで足す(SFE 9.2)。
import { E2E_SEARCH_BASE_URL } from '../../support/shared/e2eServer'
import { expect, test } from '../../support/shared/e2eTest'

test('画面が開き、視覚的に隠した h1「文書を検索」を Playwright は表示と見なす', async ({
  page,
}) => {
  await page.goto('./')

  // .sr-only は 1px の大きさを持つので、toBeVisible が通る(SFE-U-11。globalSetup はこの h1 を待つ)。
  await expect(page.getByRole('heading', { level: 1, name: '文書を検索' })).toBeVisible()
})

test('未知のパスは、クエリを残して /search/ に置き換わる(履歴に残らない)', async ({ page }) => {
  await page.goto('./')
  await page.goto('foo/bar?x=1&source=a&source=b')

  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?x=1&source=a&source=b`)
  await expect(page.getByRole('heading', { level: 1, name: '文書を検索' })).toBeVisible()

  // push なら「戻る」で /search/foo/bar に戻り、再び置き換わる。replace なら 1 つ前の /search/ に戻る。
  await page.goBack()

  await expect(page).toHaveURL(E2E_SEARCH_BASE_URL)
})
