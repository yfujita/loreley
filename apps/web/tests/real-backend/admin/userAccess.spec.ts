// 認証と閲覧権限の一連の流れ(認証の設計 14.3)を実バックエンドで確かめる。管理者が画面で利用者を作り、その利用者が
// ログインして初回のパスワード変更を済ませると、検索では許可されたデータソースの文書だけが見え、管理画面は 403 になること。
import type { DocumentSearchResponse } from '@/search/api'

import { fileSystemSourceBody, POLL_INTERVALS_MS, READ_LAG_TIMEOUT_MS } from '../support/adminApi'
import { createSourceDirectory } from '../support/documentsDir'
import { uniqueSourceId } from '../support/ids'
import { expect, test } from '../support/realBackendTest'
import { CRAWL_TEST_DOCUMENTS } from '../support/seedDocuments'

// 共有のデータソース(crawledSource)と、下で作るデータソースの両方の本文にある語。
const KEYWORD = '実バックエンドのスモークテスト用の文書'
const SEARCH_PATH = '/api/search/v1/documents'

test('管理者が作った利用者は、初回のパスワード変更の後、許可されたデータソースだけを検索でき、管理画面は 403 になる', async ({
  page,
  browser,
  adminApi,
  crawledSource,
  realBackend,
}) => {
  // 準備のクロールと、2 人分の画面操作があるので、通常のテストより延ばす。
  test.setTimeout(150_000)
  const allowedSourceId = crawledSource.sourceId
  const hiddenSourceId = uniqueSourceId('hidden')
  const username = uniqueSourceId('user')
  const temporaryPassword = 'smoke-temporary-password'
  const newPassword = 'smoke-changed-password'

  await test.step('許可しないデータソースを用意し、管理者の検索では見えることを確かめる', async () => {
    const directory = createSourceDirectory(
      realBackend.documentsDir,
      hiddenSourceId,
      CRAWL_TEST_DOCUMENTS,
    )
    await adminApi.registerSource(fileSystemSourceBody(hiddenSourceId, directory.containerRoot))
    const accepted = await adminApi.startCrawl(hiddenSourceId)
    const job = await adminApi.waitForJobToFinish(accepted.job_id)
    expect(job.status).toBe('succeeded')

    await expect
      .poll(
        async () => {
          const response = await page.request.get(SEARCH_PATH, {
            params: { q: KEYWORD, source_ids: hiddenSourceId },
          })
          return ((await response.json()) as DocumentSearchResponse).total
        },
        { timeout: READ_LAG_TIMEOUT_MS, intervals: POLL_INTERVALS_MS },
      )
      .toBe(CRAWL_TEST_DOCUMENTS.length)
  })

  await test.step('管理者が画面で、閲覧範囲を 1 つに絞った利用者を登録する', async () => {
    await page.goto('users/new')
    await page.getByRole('textbox', { name: 'ユーザー名' }).fill(username)
    await page.getByRole('textbox', { name: '仮パスワード' }).fill(temporaryPassword)
    await page.getByRole('checkbox', { name: allowedSourceId }).check()
    await page.getByRole('button', { name: '登録', exact: true }).click()

    await expect(page.getByText(`ユーザー「${username}」を登録しました`)).toBeVisible()
  })

  // `browser.newContext` はプロジェクトの `use` を引き継ぐので、管理者の Cookie を空で上書きする。
  const userContext = await browser.newContext({
    baseURL: realBackend.origin,
    storageState: { cookies: [], origins: [] },
  })
  const userPage = await userContext.newPage()
  const userPageErrors: string[] = []
  userPage.on('pageerror', (error) => userPageErrors.push(error.stack ?? error.message))

  await test.step('利用者は、ログインと初回のパスワード変更の後で検索画面に移る', async () => {
    await userPage.goto('/search/')
    await expect(userPage).toHaveURL(/\/account\/login\?next=\/search\/$/)
    await userPage.getByRole('textbox', { name: 'ユーザー名' }).fill(username)
    await userPage.getByLabel('パスワード', { exact: true }).fill(temporaryPassword)
    await userPage.getByRole('button', { name: 'ログイン' }).click()

    await expect(userPage).toHaveURL(/\/account\/password\?next=\/search\/$/)
    await userPage.getByLabel('現在のパスワード').fill(temporaryPassword)
    await userPage.getByLabel('新しいパスワード', { exact: true }).fill(newPassword)
    await userPage.getByLabel('新しいパスワード(確認)').fill(newPassword)
    await userPage.getByRole('button', { name: '変更する' }).click()

    await expect(userPage).toHaveURL(/\/search\/$/)
  })

  await test.step('検索では、許可されたデータソースの文書だけが見える', async () => {
    const searchResponse = userPage.waitForResponse(
      (response) => new URL(response.url()).pathname === SEARCH_PATH,
    )
    await userPage.getByRole('searchbox').fill(KEYWORD)
    await userPage.getByRole('searchbox').press('Enter')
    const found = (await (await searchResponse).json()) as DocumentSearchResponse
    expect(found.total).toBeGreaterThan(0)
    expect([...new Set(found.items.map((item) => item.source_id))]).toEqual([allowedSourceId])
    await expect(userPage.getByTestId('q1-results').getByRole('article')).toHaveCount(
      found.items.length,
    )

    // 許可されていない ID を指定しても、存在しない ID と同じく 0 件になる。
    const hidden = await userPage.request.get(SEARCH_PATH, {
      params: { q: KEYWORD, source_ids: hiddenSourceId },
    })
    expect(((await hidden.json()) as DocumentSearchResponse).total).toBe(0)

    await userPage.getByRole('button', { name: 'データソースを選ぶ' }).click()
    const menu = userPage.getByTestId('q1-source-menu')
    await expect(menu.getByTestId(`q1-source-option-${allowedSourceId}`)).toBeVisible()
    await expect(menu.getByRole('checkbox')).toHaveCount(1)
  })

  await test.step('管理画面は 403 のページになる', async () => {
    const response = await userPage.goto('/admin/')
    expect(response?.status()).toBe(403)
    await expect(userPage.getByRole('heading', { level: 1 })).toHaveText(
      '管理画面を開く権限がありません',
    )
  })

  expect(userPageErrors, 'ページで未捕捉の例外が起きました').toEqual([])
  await userContext.close()
})
