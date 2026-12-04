// sources/ の E2E(S1 データソース一覧・S2 データソース詳細とダイアログ)が共有するヘルパー。2 つ以上の spec が使うものだけを置く。
// 注: ルートのキー定数は、型注釈(: ApiRouteKey)ではなく satisfies ApiRouteKey にしている。import した定数を型注釈つきのまま
// [KEY]: … の計算キーに使うと、キーが index signature に広がり、モック表の文脈型(request の型など)が効かなくなるため。
import type { Page } from '@playwright/test'

import { jsonResponse } from '../../../support/admin/apiErrors'
import { expect } from '../../../support/shared/e2eTest'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceDetails, sourceList } from '../../../support/admin/fixtures/sources'
import { mockApi, type ApiRouteKey, type MockApiTable } from '../../../support/admin/mockApi'

export const CRAWL_JOBS = 'POST /sources/demo-handbook/crawl-jobs' satisfies ApiRouteKey
export const DELETE_JOBS = 'POST /sources/demo-handbook/delete-jobs' satisfies ApiRouteKey

export const DETAIL = 'GET /sources/demo-handbook' satisfies ApiRouteKey

/** S1 を開く。`overrides` で、一覧・操作の応答を差し替える。 */
export async function openSources(
  page: Page,
  overrides: MockApiTable | Record<string, never> = {},
  options: { waitForTable?: boolean } = {},
) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    ...overrides,
  })
  await page.goto('sources')
  if (options.waitForTable !== false)
    await expect(page.getByTestId('s1-sources-table')).toBeVisible()
  return api
}

/** S2 を開く。 */
export async function openDetail(page: Page, overrides: MockApiTable | Record<string, never> = {}) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    [DETAIL]: jsonResponse(sourceDetails.normal()),
    ...overrides,
  })
  await page.goto('sources/demo-handbook')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/demo-handbook/)
  return api
}

export const crawlButton = (page: Page, id = 'demo-handbook') =>
  page.getByRole('button', { name: `クロール起動(${id})` })
export const rowMenuButton = (page: Page, id = 'demo-handbook') =>
  page.getByRole('button', { name: `その他の操作(${id})` })
export const dialog = (page: Page, testid: string) => page.getByTestId(testid)
export const snackbar = (page: Page) => page.locator('.v-snackbar__wrapper')
