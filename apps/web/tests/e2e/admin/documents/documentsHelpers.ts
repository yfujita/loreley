// documents/ の E2E(X1 文書の確認)が共有するヘルパー。2 つ以上の spec が使うものだけを置く。
// 注: ルートのキー定数は、型注釈(: ApiRouteKey)ではなく satisfies ApiRouteKey にしている。import した定数を型注釈つきのまま
// [KEY]: … の計算キーに使うと、キーが index signature に広がり、モック表の文脈型(request の型など)が効かなくなるため。
import type { Page } from '@playwright/test'

import { jsonResponse, type MockResponse } from '../../../support/admin/apiErrors'
import { expect } from '../../../support/shared/e2eTest'
import { documents } from '../../../support/admin/fixtures/documents'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceList } from '../../../support/admin/fixtures/sources'
import {
  mockApi,
  type ApiRouteKey,
  type MockApi,
  type MockApiTable,
} from '../../../support/admin/mockApi'

export const DOCS = 'GET /sources/demo-handbook/documents' satisfies ApiRouteKey

/** タブごとの既定の応答(EP-11)。 */
export function byTab(
  responses: Partial<Record<string, MockResponse>> = {},
): (request: { searchParams: URLSearchParams }) => MockResponse {
  return (request) => {
    const tab = request.searchParams.get('tab') ?? ''
    return (
      responses[tab] ??
      jsonResponse(
        {
          skipped: documents.skipped(),
          extract_failed: documents.extractFailed(),
          oversize: documents.oversize(),
          summary_pending: documents.summaryPending(),
        }[tab],
      )
    )
  }
}

/** X1 を開く。`overrides` で、一覧・データソースの応答を差し替える。 */
export async function openDocuments(
  page: Page,
  overrides: MockApiTable | Record<string, never> = {},
  options: { path?: string; waitForPanel?: boolean } = {},
) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    [DOCS]: byTab(),
    ...overrides,
  })
  await page.goto(options.path ?? 'documents?source=demo-handbook')
  if (options.waitForPanel !== false) await expect(page.getByRole('tabpanel')).toBeVisible()
  return api
}

export const tab = (page: Page, name: RegExp | string) => page.getByRole('tab', { name })
export const sourceSelect = (page: Page) => page.getByRole('combobox', { name: 'データソース' })

export const queryOf = (page: Page) => Object.fromEntries(new URL(page.url()).searchParams)
/** EP-11 に最後に送ったクエリ。 */
export const lastQuery = (api: MockApi) =>
  Object.fromEntries(
    api.requests.filter((r) => r.path.endsWith('/documents')).at(-1)?.searchParams ?? [],
  )
export const documentRequests = (api: MockApi) =>
  api.requests.filter((r) => r.path.endsWith('/documents'))
