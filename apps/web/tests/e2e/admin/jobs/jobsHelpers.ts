// jobs/ の E2E(J1 ジョブ一覧・J2 ジョブ詳細)が共有するヘルパー。2 つ以上の spec が使うものだけを置く。
// jobs/ の spec 全体で、AF-4・5・7・8・9・10 を実ブラウザで確かめる(再編前の jobs.spec.ts のヘッダーから引き継ぐ)。
// 注: ルートのキー定数は、型注釈(: ApiRouteKey)ではなく satisfies ApiRouteKey にしている。import した定数を型注釈つきのまま
// [KEY]: … の計算キーに使うと、キーが index signature に広がり、モック表の文脈型(request の型など)が効かなくなるため。
import type { Page } from '@playwright/test'

import { jsonResponse } from '../../../support/admin/apiErrors'
import { expect } from '../../../support/shared/e2eTest'
import { deletion as deletionOf, jobDetails, jobList } from '../../../support/admin/fixtures/jobs'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceList } from '../../../support/admin/fixtures/sources'
import type { JobDetailResponse } from '@/admin/api'
import { mockApi, type ApiRouteKey, type MockApiTable } from '../../../support/admin/mockApi'

export const LIST = 'GET /jobs' satisfies ApiRouteKey
export const CANCEL_JOB_3 = 'POST /jobs/job-3/cancel' satisfies ApiRouteKey

/** J1 を開く。`overrides` で、一覧・操作の応答を差し替える。 */
export async function openJobs(
  page: Page,
  overrides: MockApiTable | Record<string, never> = {},
  options: { path?: string; waitForTable?: boolean } = {},
) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    [LIST]: jsonResponse(jobList.normal()),
    ...overrides,
  })
  await page.goto(options.path ?? 'jobs')
  if (options.waitForTable !== false) await expect(page.getByTestId('j1-jobs-table')).toBeVisible()
  return api
}

export const jobDetailKey = (jobId: string): ApiRouteKey => `GET /jobs/${jobId}`
/** J2 のソース削除ジョブ(失敗)が、現在のデータソースを確かめる EP-02(demo-handbook) */
export const SOURCE_KEY = 'GET /sources/demo-handbook' satisfies ApiRouteKey

/** J2 を開く。 */
export async function openJob(
  page: Page,
  jobId: string,
  detail: unknown,
  overrides: MockApiTable | Record<string, never> = {},
) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    [jobDetailKey(jobId)]: jsonResponse(detail),
    ...overrides,
  })
  await page.goto(`jobs/${jobId}`)
  await expect(page.getByRole('heading', { level: 1 })).toContainText(jobId)
  return api
}

export const dialog = (page: Page, testid: string) => page.getByTestId(testid)
export const snackbar = (page: Page) => page.locator('.v-snackbar__wrapper')
export const cancelButton = (page: Page, jobId: string) =>
  page.getByRole('button', { name: `取消(${jobId})` })
export const actions = (page: Page) => page.locator('.page-actions')

/** クロールのジョブの詳細に、削除結果(現在値なし=クロールが終わるまで待つ)を足す。実 API は crawl に常に `deletion` を返す。 */
export function crawl(
  jobId: string,
  base: JobDetailResponse = jobDetails.succeeded(),
): JobDetailResponse {
  return {
    ...base,
    job_id: jobId,
    deletion:
      base.deletion ??
      deletionOf({ current_state: 'not_found', current: null, confirmation: null }),
  }
}

export const withId = (jobId: string, base: JobDetailResponse): JobDetailResponse => ({
  ...base,
  job_id: jobId,
})

export const headerAction = (page: Page, name: string) =>
  actions(page).getByRole('button', { name, exact: true })
