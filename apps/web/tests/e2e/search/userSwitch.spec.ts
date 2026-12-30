// 別のタブで利用者が替わったときに、前の利用者の検索語と結果を残さない(認証の設計 11 章)。
import { searchResults } from '../../support/search/fixtures/searchResults'
import { sources } from '../../support/search/fixtures/sources'
import { mockSearchApi } from '../../support/search/mockApi'
import { expect, test } from '../../support/shared/e2eTest'

test('表示し直したときに利用者が替わっていたら、検索語を引き継がずに読み直す', async ({ page }) => {
  await mockSearchApi(page, {
    sources: { body: sources.list() },
    documents: { body: searchResults.page(0, 128) },
    chatStatus: { body: { enabled: true, llm_host: 'llm.example.com', llm_model: 'demo' } },
  })
  await page.goto('./?q=secret')
  await expect(page.getByTestId('user-menu')).toHaveAccessibleName('アカウントメニュー(admin)')
  await expect(page.getByRole('searchbox')).toHaveValue('secret')

  // 別のタブでの切り替えで Cookie が替わり、以降の `me` が別の利用者になった状態。
  await page.route('**/api/auth/v1/me', (route) =>
    route.fulfill({
      json: { username: 'sato', role: 'user', password_change_required: false, is_guest: false },
    }),
  )
  const reloaded = page.waitForEvent('load')
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')))
  await reloaded

  await expect(page.getByTestId('user-menu')).toHaveAccessibleName('アカウントメニュー(sato)')
  await expect(page).toHaveURL(/\/search\/$/)
  await expect(page.getByRole('searchbox')).toHaveValue('')
})
