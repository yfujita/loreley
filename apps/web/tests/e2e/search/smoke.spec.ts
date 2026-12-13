// Search View の E2E の土台の確認(dev サーバー・プロジェクト search-chromium・入口・ルーター)。
import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { mockSearchApi } from '../../support/search/mockApi'
import { E2E_SEARCH_BASE_URL } from '../../support/shared/e2eServer'
import { expect, test } from '../../support/shared/e2eTest'

test.beforeEach(async ({ page }) => {
  await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.noMatches() },
  })
})

test('画面が開き、視覚的に隠した h1「文書を検索」を Playwright は表示と見なす', async ({
  page,
}) => {
  await page.goto('./')

  // .sr-only は 1px の大きさを持つので、toBeVisible が通る(SFE-U-11。globalSetup はこの h1 を待つ)。
  await expect(page.getByRole('heading', { level: 1, name: '文書を検索' })).toBeVisible()
})

test('未知のパスは、条件を残して /search/ に置き換わる(履歴に残らない)', async ({ page }) => {
  await page.goto('./')
  await page.goto('foo/bar?x=1&source=a&source=b')

  // 条件でないパラメータ(`x`)は、条件の正規化で落ちる(SFE 5.6)。
  await expect(page).toHaveURL(`${E2E_SEARCH_BASE_URL}?source=a&source=b`)
  await expect(page.getByRole('heading', { level: 1, name: '文書を検索' })).toBeVisible()

  // push なら「戻る」で /search/foo/bar に戻り、再び置き換わる。replace なら 1 つ前の /search/ に戻る。
  await page.goBack()

  await expect(page).toHaveURL(E2E_SEARCH_BASE_URL)
})
