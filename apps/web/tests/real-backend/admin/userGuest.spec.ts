// 組み込みの guest の一連の流れ(認証の設計 v0.2 14.3)を実バックエンドで確かめる。未ログインで検索でき、
// 管理者が画面で閲覧範囲を限定すると対象外が見えなくなり、無効にするとログイン画面になること。
import type { Page } from '@playwright/test'

import type { DocumentSearchResponse } from '@/search/api'

import { uniqueSourceId } from '../support/ids'
import { expect, test } from '../support/realBackendTest'
import { createSearchableSource, KEYWORD, SEARCH_PATH } from '../support/searchableSource'

async function searchByKeyword(page: Page): Promise<DocumentSearchResponse> {
  const searchResponse = page.waitForResponse(
    (response) => new URL(response.url()).pathname === SEARCH_PATH,
  )
  await page.getByRole('searchbox').fill(KEYWORD)
  await page.getByRole('searchbox').press('Enter')
  return (await (await searchResponse).json()) as DocumentSearchResponse
}

test('未ログインで検索でき、管理者が範囲を限定すると対象外が見えなくなり、無効にするとログイン画面になる', async ({
  page,
  browser,
  adminApi,
  crawledSource,
  guest,
  realBackend,
}) => {
  // 準備のクロールと、2 人分の画面操作があるので、通常のテストより延ばす。
  test.setTimeout(150_000)
  const allowedSourceId = crawledSource.sourceId
  const hiddenSourceId = uniqueSourceId('guest-hidden')
  await guest.update({ enabled: true, source_access: { mode: 'all', source_ids: [] } })
  await createSearchableSource(adminApi, realBackend.documentsDir, hiddenSourceId, page.request)

  // `browser.newContext` はプロジェクトの `use` を引き継ぐので、管理者の Cookie を空で上書きする。
  const visitorContext = await browser.newContext({
    baseURL: realBackend.origin,
    storageState: { cookies: [], origins: [] },
  })
  const visitorPage = await visitorContext.newPage()
  const visitorPageErrors: string[] = []
  visitorPage.on('pageerror', (error) => visitorPageErrors.push(error.stack ?? error.message))

  const countHiddenDocuments = async (): Promise<number> => {
    const response = await visitorPage.request.get(SEARCH_PATH, {
      params: { q: KEYWORD, source_ids: hiddenSourceId },
    })
    return ((await response.json()) as DocumentSearchResponse).total
  }
  const saveGuest = async (): Promise<void> => {
    await page.getByRole('button', { name: '保存', exact: true }).click()
    await expect(page.getByText('ユーザー「guest」を保存しました')).toBeVisible()
  }

  await test.step('未ログインでも、ログイン画面に移らずに全部のデータソースを検索できる', async () => {
    await visitorPage.goto('/search/')
    await expect(visitorPage).toHaveURL(/\/search\/$/)
    await expect(
      visitorPage.getByRole('button', { name: 'アカウントメニュー(未ログイン)' }),
    ).toBeVisible()
    expect((await searchByKeyword(visitorPage)).total).toBeGreaterThan(0)
    expect(await countHiddenDocuments()).toBeGreaterThan(0)
  })

  await test.step('管理者が画面で、guest の閲覧範囲を 1 つに限定する', async () => {
    await page.goto('users/guest')
    await page.getByRole('radio', { name: '選んだデータソースだけ' }).check()
    await page.getByRole('checkbox', { name: allowedSourceId }).check()
    await saveGuest()
  })

  await test.step('未ログインの検索では、対象外のデータソースが見えない', async () => {
    await visitorPage.goto('/search/')
    const found = await searchByKeyword(visitorPage)
    expect([...new Set(found.items.map((item) => item.source_id))]).toEqual([allowedSourceId])
    expect(await countHiddenDocuments()).toBe(0)

    await visitorPage.getByRole('button', { name: 'データソースを選ぶ' }).click()
    await expect(visitorPage.getByTestId('q1-source-menu').getByRole('checkbox')).toHaveCount(1)
  })

  await test.step('管理者が無効にすると、未ログインの人はログイン画面に移る', async () => {
    await page.goto('users/guest')
    const enabled = page.getByRole('switch', { name: 'ログインなしの利用を有効にする' })
    await enabled.click()
    await expect(enabled).not.toBeChecked()
    await saveGuest()

    await visitorPage.goto('/search/')
    await expect(visitorPage).toHaveURL(/\/account\/login\?next=\/search\/$/)
    const refused = await visitorPage.request.get(SEARCH_PATH, { params: { q: KEYWORD } })
    expect(refused.status()).toBe(401)
  })

  expect(visitorPageErrors, 'ページで未捕捉の例外が起きました').toEqual([])
  await visitorContext.close()
})
