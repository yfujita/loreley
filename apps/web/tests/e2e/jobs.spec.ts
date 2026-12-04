// J1 ジョブ一覧・J2 ジョブ詳細と、DLG-3(取消)・DLG-4(再実行)・J2 からの DLG-5(リース切れ版)・削除の再実行の E2E
// (API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。AF-4・5・7・8・9・10 を実ブラウザで確かめる。
// 管理操作の安全性(確認・拒否・結果不明で再試行を出さない)・ダイアログのフォーカス・ページング・絞り込みの URL 同期・ポーリングを確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
  nginxHtmlResponse,
  type MockResponse,
} from '../support/apiErrors'
import { expect, test } from '../support/e2eTest'
import { E2E_BASE_URL } from '../support/e2eServer'
import {
  cancelJobResponses,
  deletion as deletionOf,
  existingJob,
  jobAccepted,
  jobDetail,
  jobDetails,
  jobList,
  jobListItem,
  releaseLockResponses,
} from '../support/fixtures/jobs'
import { dashboard } from '../support/fixtures/dashboard'
import { meta } from '../support/fixtures/meta'
import { sourceDetails, sourceList } from '../support/fixtures/sources'
import type { JobDetailResponse } from '@/admin/api'
import { expectNoHorizontalOverflow } from '../support/layout'
import { mockApi, type ApiRouteKey, type MockApiTable } from '../support/mockApi'

const LIST: ApiRouteKey = 'GET /jobs'
const CANCEL_JOB_3: ApiRouteKey = 'POST /jobs/job-3/cancel'

/** J1 を開く。`overrides` で、一覧・操作の応答を差し替える。 */
async function openJobs(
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

const jobDetailKey = (jobId: string): ApiRouteKey => `GET /jobs/${jobId}`
/** J2 のソース削除ジョブ(失敗)が、現在のデータソースを確かめる EP-02(demo-handbook) */
const SOURCE_KEY: ApiRouteKey = 'GET /sources/demo-handbook'

/** J2 を開く。 */
async function openJob(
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

const dialog = (page: Page, testid: string) => page.getByTestId(testid)
const snackbar = (page: Page) => page.locator('.v-snackbar__wrapper')
const cancelButton = (page: Page, jobId: string) =>
  page.getByRole('button', { name: `取消(${jobId})` })
const actions = (page: Page) => page.locator('.page-actions')

/** 一覧の URL に載っている条件(クエリ)。 */
const queryOf = (page: Page) => Object.fromEntries(new URL(page.url()).searchParams)
/** `GET /jobs` で最後に送った API のクエリ。 */
const lastListQuery = (api: Awaited<ReturnType<typeof mockApi>>) =>
  Object.fromEntries(api.requests.filter((r) => r.path === '/jobs').at(-1)?.searchParams ?? [])

test.describe('J1 ジョブ一覧', () => {
  test('h1・説明・表(caption・列・行の testid)。開始の降順(aria-sort)。ジョブ ID は J2、データソースは S2 へのリンク。件数と最終更新', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openJobs(page, { 'GET /sources/demo-handbook': jsonResponse(sourceDetails.normal()) })

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('ジョブ')
    await expect(
      page.getByText('クロールとデータソース削除の実行履歴です。ジョブ ID を選ぶと'),
    ).toBeVisible()
    const table = page.getByTestId('j1-jobs-table')
    await expect(table.locator('caption')).toHaveText('ジョブ一覧。開始日時の新しい順')
    await expect(table.locator('thead th')).toHaveText([
      'ジョブ ID',
      'データソース',
      '種別・起動',
      '状態',
      '開始',
      '終了',
      '操作',
    ])
    await expect(table.locator('th[aria-sort]')).toHaveCount(1)
    await expect(table.locator('th[aria-sort="descending"]')).toContainText('開始')
    await expect(page.getByText('5 件', { exact: true })).toBeVisible()
    await expect(page.getByText(/最終更新 \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/)).toBeVisible()

    const row = page.getByTestId('j1-row-job-3')
    await expect(row).toContainText('実行中')
    await expect(page.getByTestId('j1-row-job-2')).toContainText('失敗')
    await expect(page.getByTestId('j1-row-job-4')).toContainText('一部成功')
    await expect(page.getByTestId('j1-row-job-5')).toContainText('取消')
    await row.getByRole('link', { name: 'demo-handbook' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
  })

  test('取消は取消できる行(実行待ち・実行中)だけ。ジョブ ID のリンクで J2 へ', async ({ page }) => {
    await openJobs(page, { 'GET /jobs/job-1': jsonResponse(jobDetails.succeeded()) })

    await expect(page.getByRole('button', { name: /^取消\(/ })).toHaveCount(1)
    await expect(cancelButton(page, 'job-3')).toBeVisible()
    await page.getByTestId('j1-row-job-1').getByRole('link', { name: 'job-1' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\/job-1$/)
  })

  test('ページング: 次のページで page=2(URL・API とも)。件数を変えると 1 ページ目に戻り size が付く。戻るで前のページに戻る', async ({
    page,
  }) => {
    const api = await openJobs(page, { [LIST]: jsonResponse(jobList.manyPages()) })
    await expect(page.getByText('1–25 / 240 件')).toBeVisible()

    await page.getByRole('button', { name: '次のページ' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\?page=2$/)
    await expect.poll(() => lastListQuery(api)).toMatchObject({ page: '2', items_per_page: '25' })

    await page.locator('.v-data-table-footer__items-per-page .v-field').click()
    await page.getByRole('option', { name: '50', exact: true }).click()
    await expect.poll(() => queryOf(page)).toEqual({ size: '50' })
    await expect.poll(() => lastListQuery(api)).toMatchObject({ page: '1', items_per_page: '50' })

    await page.goBack()
    await expect.poll(() => queryOf(page)).toEqual({ page: '2' })
  })

  test('並べ替え: 「開始」の見出しで昇順(sort=queued_at)・降順(既定に戻り sort を外す)。aria-sort が切り替わる', async ({
    page,
  }) => {
    const api = await openJobs(page)
    const header = page.getByRole('columnheader', { name: /開始/ })

    await header.click()
    await expect(header).toHaveAttribute('aria-sort', 'ascending')
    await expect.poll(() => queryOf(page)).toEqual({ sort: 'queued_at' })
    await expect.poll(() => lastListQuery(api)).toMatchObject({ sort: 'queued_at' })

    await header.click()
    await expect(header).toHaveAttribute('aria-sort', 'descending')
    await expect.poll(() => queryOf(page)).toEqual({})
    // 既定の並び(新しい順)に戻る。sort は送らない
    await expect.poll(() => 'sort' in lastListQuery(api)).toBe(false)
  })

  test('絞り込み: データソースと状態は URL(source・status)と同期し、1 ページ目に戻る。再読み込みで再現する', async ({
    page,
  }) => {
    const api = await openJobs(
      page,
      { [LIST]: jsonResponse(jobList.manyPages()) },
      {
        path: 'jobs?page=3',
      },
    )
    await expect(page.getByText('51–75 / 240 件')).toBeVisible()

    await page.getByTestId('j1-filter-status').click()
    await page.getByRole('option', { name: '失敗', exact: true }).click()
    await expect.poll(() => queryOf(page)).toEqual({ status: 'failed' })
    await expect.poll(() => lastListQuery(api)).toMatchObject({ status: 'failed', page: '1' })

    await page.getByTestId('j1-filter-source').click()
    await page.getByRole('option', { name: 'demo-wiki', exact: true }).click()
    await expect.poll(() => queryOf(page)).toEqual({ status: 'failed', source: 'demo-wiki' })
    await expect.poll(() => lastListQuery(api)).toMatchObject({ source_id: 'demo-wiki' })

    await page.reload()
    await expect(page.getByTestId('j1-filter-status')).toContainText('失敗')
    await expect(page.getByTestId('j1-filter-source')).toContainText('demo-wiki')
    expect(lastListQuery(api)).toMatchObject({ status: 'failed', source_id: 'demo-wiki' })
  })

  test('状態の選択肢: すべて・実行待ち・実行中(複合)・実行待ち・実行中・成功・一部成功・失敗・取消', async ({
    page,
  }) => {
    await openJobs(page)

    await page.getByTestId('j1-filter-status').click()
    await expect(page.getByRole('option')).toHaveText([
      'すべて',
      '実行待ち・実行中',
      '実行待ち',
      '実行中',
      '成功',
      '一部成功',
      '失敗',
      '取消',
    ])
  })

  test('S2 の「このデータソースのジョブをすべて表示」から開くと、データソースが絞り込まれた状態になる', async ({
    page,
  }) => {
    const api = await openJobs(page, {}, { path: 'jobs?source=demo-handbook' })

    await expect(page.getByTestId('j1-filter-source')).toContainText('demo-handbook')
    expect(lastListQuery(api)).toMatchObject({ source_id: 'demo-handbook' })
    await expect(page.getByRole('button', { name: '条件を解除' })).toBeVisible()
  })

  test('不正な条件は既定値に直して URL を正規化する(page=0・size=7・sort=-queued_at・status=bogus)', async ({
    page,
  }) => {
    const api = await openJobs(
      page,
      {},
      { path: 'jobs?page=0&size=7&sort=-queued_at&status=bogus' },
    )

    await expect.poll(() => queryOf(page)).toEqual({})
    expect(lastListQuery(api)).toMatchObject({ page: '1', items_per_page: '25' })
  })

  /** 総数 `total` のジョブ一覧。要求された `page`・`items_per_page` の範囲の行だけを返す(範囲外は 0 行)。 */
  const pagedJobs = (total: number) => (request: { searchParams: URLSearchParams }) => {
    const pageNumber = Number(request.searchParams.get('page'))
    const size = Number(request.searchParams.get('items_per_page'))
    const first = (pageNumber - 1) * size
    const count = Math.max(0, Math.min(size, total - first))
    const items = Array.from({ length: count }, (_, index) =>
      jobListItem({ job_id: `job-${first + index + 1}` }),
    )
    return jsonResponse({
      ...jobList.empty(),
      items,
      total,
      page: pageNumber,
      items_per_page: size,
    })
  }

  test('範囲外の page(60 件・25 件ずつで page=9)は、履歴を積まず最終ページ(3)へ置き換わり、表と範囲表示が合う', async ({
    page,
  }) => {
    const api = await openJobs(
      page,
      { [LIST]: pagedJobs(60) },
      { path: 'jobs?page=9', waitForTable: false },
    )

    await expect.poll(() => queryOf(page)).toEqual({ page: '3' })
    await expect(page.getByText('51–60 / 60 件')).toBeVisible()
    await expect(page.getByTestId('j1-jobs-table').locator('tbody tr')).toHaveCount(10)
    await expect(page.getByText('201–60')).toHaveCount(0)
    await expect.poll(() => lastListQuery(api)).toMatchObject({ page: '3' })
    // 置き換えなので、戻っても範囲外の URL には戻らない
    await page.goBack()
    expect(page.url()).not.toContain('page=9')
  })

  test('表示済みの 3 ページ目で「更新」して件数が 40 件に減ると、履歴を積まず 2 ページ目へ置き換わる(戻っても page=3 に戻らない)', async ({
    page,
  }) => {
    const api = await openJobs(
      page,
      { [LIST]: pagedJobs(60) },
      { path: 'jobs?page=3', waitForTable: false },
    )
    await expect(page.getByText('51–60 / 60 件')).toBeVisible()

    api.respond(LIST, pagedJobs(40))
    await page.getByRole('button', { name: '更新', exact: true }).click()

    await expect.poll(() => queryOf(page)).toEqual({ page: '2' })
    await expect(page.getByText('26–40 / 40 件')).toBeVisible()
    await expect(page.getByTestId('j1-jobs-table').locator('tbody tr')).toHaveCount(15)
    await page.goBack()
    expect(page.url()).not.toContain('page=')
    expect(page.url()).not.toContain('/jobs')
  })

  test('キャッシュ(60 件)が残る page=9 へ画面内で移ると、最新の取得(250 件)が返るまで page を直さない(Vuetify の補正を URL に出さない)。ページ送りは通常どおり', async ({
    page,
  }) => {
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    let grown = false
    const api = await openJobs(
      page,
      {
        [LIST]: async (request) => {
          if (!grown) return pagedJobs(60)(request)
          await gate
          return pagedJobs(250)(request)
        },
      },
      { path: 'jobs?page=9', waitForTable: false },
    )
    // 1 回目: 60 件で page=9 は範囲外 → 3 ページ目へ置き換わる(page=9 のキャッシュは 60 件)
    await expect.poll(() => queryOf(page)).toEqual({ page: '3' })
    await expect(page.getByText('51–60 / 60 件')).toBeVisible()

    // 件数が増えたあと、画面を離れずに page=9 へ移る(キャッシュの 60 件を出したまま再取得する)
    grown = true
    const before = api.callCount(LIST)
    const path = new URL('jobs', E2E_BASE_URL).pathname
    await page.evaluate((target) => {
      history.pushState({}, '', `${target}?page=9`)
      window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    }, path)
    await expect.poll(() => api.callCount(LIST)).toBeGreaterThan(before)
    await page.waitForTimeout(300)
    expect(queryOf(page)).toEqual({ page: '9' })

    release()
    await expect(page.getByText('201–225 / 250 件')).toBeVisible()
    expect(queryOf(page)).toEqual({ page: '9' })

    // 通常のページ送りは抑止しない(次のページへ)
    await page.getByRole('button', { name: '次のページ' }).click()
    await expect.poll(() => queryOf(page)).toEqual({ page: '10' })
  })

  test('総数 20 件の page=99 は 1 ページ目(page を外す)。1–20 / 20 件', async ({ page }) => {
    await openJobs(page, { [LIST]: pagedJobs(20) }, { path: 'jobs?page=99', waitForTable: false })

    await expect.poll(() => queryOf(page)).toEqual({})
    await expect(page.getByText('1–20 / 20 件')).toBeVisible()
    await expect(page.getByText('2451–20')).toHaveCount(0)
  })

  test('総数がちょうどページ境界(50 件・25 件ずつ)のとき、page=3 は 2 ページ目(26–50)へ。状態の絞り込み(status=failed)は URL にも要求にも保つ', async ({
    page,
  }) => {
    const api = await openJobs(
      page,
      { [LIST]: pagedJobs(50) },
      { path: 'jobs?status=failed&page=3', waitForTable: false },
    )

    await expect.poll(() => queryOf(page)).toEqual({ status: 'failed', page: '2' })
    await expect(page.getByText('26–50 / 50 件')).toBeVisible()
    expect(lastListQuery(api)).toMatchObject({ status: 'failed', page: '2' })
  })

  test('絞り込みの結果が 0 件: 条件を残したまま「条件に合うジョブがありません」。条件を解除すると戻る', async ({
    page,
  }) => {
    await openJobs(
      page,
      {
        [LIST]: (request) =>
          request.searchParams.get('status') === 'failed'
            ? jsonResponse(jobList.empty())
            : jsonResponse(jobList.normal()),
      },
      { path: 'jobs?status=failed', waitForTable: false },
    )

    await expect(page.getByTestId('j1-state-filtered-empty')).toContainText(
      '条件に合うジョブがありません',
    )
    await expect(page.getByTestId('j1-filter-status')).toContainText('失敗')
    await page
      .getByTestId('j1-state-filtered-empty')
      .getByRole('button', { name: '条件を解除' })
      .click()

    await expect(page.getByTestId('j1-jobs-table')).toBeVisible()
    await expect.poll(() => queryOf(page)).toEqual({})
  })

  test('ジョブが 1 件もない: 空状態のブロックと「データソースへ移動」', async ({ page }) => {
    await openJobs(page, { [LIST]: jsonResponse(jobList.empty()) }, { waitForTable: false })

    await expect(page.getByTestId('j1-state-empty')).toContainText('ジョブはまだありません')
    await expect(page.getByTestId('j1-state-empty')).toContainText(
      'データソースのクロールを起動すると、実行の履歴がここに表示されます。',
    )
    await page.getByRole('link', { name: 'データソースへ移動' }).click()
    await expect(page).toHaveURL(/\/admin\/sources$/)
  })

  test('取得失敗(データなし): エラーブロック+再試行。前回データあり: stale のアラート(実行中の状態が異なる可能性)で、表は残す', async ({
    page,
  }) => {
    const api = await openJobs(
      page,
      {
        // 初回と、自動の再試行(1 回)が失敗する
        [LIST]: [
          apiErrorResponse(503, 'unavailable', { retryable: true }),
          apiErrorResponse(503, 'unavailable', { retryable: true }),
          jsonResponse(jobList.normal()),
        ],
      },
      { waitForTable: false },
    )
    await expect(page.getByTestId('j1-state-error')).toContainText('ジョブ一覧を取得できません')

    await page.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('j1-jobs-table')).toBeVisible()

    api.respond(LIST, apiErrorResponse(500, 'internal_error'))
    await page.getByRole('button', { name: '更新', exact: true }).click()
    await expect(page.getByTestId('j1-state-stale')).toContainText(
      '最新の状態を取得できませんでした',
    )
    await expect(page.getByTestId('j1-state-stale')).toContainText(
      '実行中のジョブの状態が実際と異なる可能性があります。',
    )
    await expect(page.getByTestId('j1-row-job-3')).toBeVisible()
  })

  test('手動の「更新」で再取得する。自動更新はしない', async ({ page }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:00:00Z') })
    const api = await openJobs(page)
    expect(api.callCount(LIST)).toBe(1)

    await page.clock.fastForward(120_000)
    await page.evaluate(() => 0)
    expect(api.callCount(LIST)).toBe(1)

    await page.getByRole('button', { name: '更新', exact: true }).click()
    await expect.poll(() => api.callCount(LIST)).toBe(2)
  })

  test('status=null の行: タグを出さず「—」(読み取れません)。取消も出さない。リース切れの行は「失敗(リース切れ)」+ロック未解放で、取消なし', async ({
    page,
  }) => {
    await openJobs(page, {
      [LIST]: jsonResponse({
        ...jobList.statusNull(),
        items: [...jobList.statusNull().items, ...jobList.stalled().items],
        total: 2,
      }),
    })

    const unreadable = page.getByTestId('j1-row-job-unreadable')
    await expect(unreadable.locator('.status-tag')).toHaveCount(0)
    await expect(unreadable).toContainText('読み取れません')
    await expect(unreadable.getByRole('button')).toHaveCount(0)
    const stalled = page.getByTestId('j1-row-job-stalled')
    await expect(stalled).toContainText('失敗(リース切れ)')
    await expect(stalled).toContainText('ロック未解放')
    await expect(stalled.getByRole('button')).toHaveCount(0)
    await expect(stalled).toContainText('操作はジョブ詳細にあります')
  })

  test('その行だけ stalled を取得できない: 取消を出さず補足を出す。他の行の取消は残る', async ({
    page,
  }) => {
    await openJobs(page, { [LIST]: jsonResponse(jobList.oneRowStalledUnavailable()) })

    await expect(page.getByTestId('j1-row-job-unknown-lease')).toContainText(
      'リース切れの判定を取得できません',
    )
    await expect(cancelButton(page, 'job-unknown-lease')).toHaveCount(0)
    await expect(cancelButton(page, 'job-ok')).toBeVisible()
  })

  test('起動時の指定が「あり」の行: 枠線の小さなタグ(強制削除・再書き込み)。読み上げは正式名', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openJobs(page, {
      [LIST]: jsonResponse({
        ...jobList.empty(),
        items: [
          jobListItem({ job_id: 'job-opts', force_delete: true, rewrite_mode: true }),
          jobListItem({ job_id: 'job-plain' }),
        ],
        total: 2,
      }),
    })

    const row = page.getByTestId('j1-row-job-opts')
    await expect(row).toContainText('強制削除モードあり')
    await expect(row).toContainText('再書き込みモードあり')
    await expect(page.getByTestId('j1-row-job-plain')).not.toContainText('強制削除')
  })

  test('起動時の指定が null(記録にない)の行: 「あり」とも「なし」とも推測せず、タグを出さない。行は壊れず、状態は出る', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openJobs(page, { [LIST]: jsonResponse(jobList.nullFlags()) })

    const row = page.getByTestId('j1-row-job-null-flags')
    await expect(row).toBeVisible()
    await expect(row).toContainText('失敗')
    await expect(row).not.toContainText('強制削除')
    await expect(row).not.toContainText('再書き込み')
  })

  test('件数が窓(10,000)を超える: 件数は実件数(12,345)のまま、「表示できるのは先頭 10,000 件までです」を出す', async ({
    page,
  }) => {
    await openJobs(page, { [LIST]: jsonResponse(jobList.overWindow()) })

    await expect(page.getByText('表示できるのは先頭 10,000 件までです')).toBeVisible()
    await expect(page.getByText('12,345 件')).toBeVisible()
  })

  test('ソース削除ジョブ(実行中)は取消を出さない(取消できない旨を読み上げる)', async ({ page }) => {
    await openJobs(page, {
      [LIST]: jsonResponse({
        ...jobList.empty(),
        items: [
          jobListItem({
            job_id: 'job-del',
            job_type: 'source_delete',
            status: 'running',
            cancellable: false,
          }),
        ],
        total: 1,
      }),
    })

    const row = page.getByTestId('j1-row-job-del')
    await expect(row).toContainText('ソース削除')
    await expect(row.getByRole('button')).toHaveCount(0)
    await expect(row).toContainText('ソース削除ジョブは取消できません')
  })

  test('ジョブ ID・データソースのリンクの操作領域は高さ 24px 以上', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await openJobs(page)

    const row = page.getByTestId('j1-row-job-3')
    for (const name of ['job-3', 'demo-handbook']) {
      const box = await row.getByRole('link', { name }).boundingBox()
      expect(box?.height).toBeGreaterThanOrEqual(24)
    }
  })
})

test.describe('J1 の列の省略(カード幅。実ブラウザ)', () => {
  // カードの幅は viewport からサイドバー 232px と左右の余白 64px を引いた値(1145px 以上)。
  // 全列が収まる幅はフォントで変わる(実測 916px。jobs 1.3)ので、境目の前後では列数ではなく、見切れないことを確かめる。
  // 境目の値そのもの(920px)は Vitest(JobsTable.test.ts)が確かめる。
  for (const [viewport, columns, iconOnly] of [
    [1280, 7, false], // カード 984px: 全列
    [1145, 4, false], // カード 849px: 省略
    [1030, 4, false], // 840〜1144px のカード(viewport - 48 - 232 = 750px)
    [1000, 4, true], // カード 720px 未満: 取消はアイコンのみ
  ] as const) {
    test(`viewport ${viewport}px: ${columns} 列。取消は${iconOnly ? 'アイコンのみ' : '文言つき'}`, async ({
      page,
    }) => {
      await page.setViewportSize({ width: viewport, height: 900 })
      await openJobs(page)

      await expect(page.getByTestId('j1-jobs-table').locator('thead th')).toHaveCount(columns)
      const cancel = cancelButton(page, 'job-3')
      await expect(cancel).toBeVisible()
      if (iconOnly) await expect(cancel).toHaveText('')
      else await expect(cancel).toHaveText('取消')
    })
  }

  // 全列表示に切り替わる境目の前後(viewport 1145〜1219px。1145〜1215px は従来の viewport 基準では操作列が見切れた幅)。
  for (const viewport of [1145, 1180, 1200, 1213, 1215, 1216, 1217, 1218, 1219, 1250]) {
    test(`viewport ${viewport}px: 表内スクロールがなく、取消が見切れない`, async ({ page }) => {
      await page.setViewportSize({ width: viewport, height: 900 })
      await openJobs(page)

      const table = page.getByTestId('j1-jobs-table')
      const cancel = cancelButton(page, 'job-3')
      await expect(cancel).toBeVisible()
      await expect
        .poll(() =>
          table.evaluate((element) => {
            const scroller = element.querySelector('.v-table__wrapper')
            return scroller === null ? 0 : scroller.scrollWidth - scroller.clientWidth
          }),
        )
        .toBeLessThanOrEqual(0)
      const tableBox = await table.boundingBox()
      const cancelBox = await cancel.boundingBox()
      expect((cancelBox?.x ?? 0) + (cancelBox?.width ?? 0)).toBeLessThanOrEqual(
        (tableBox?.x ?? 0) + (tableBox?.width ?? 0),
      )
    })
  }

  test('省略する幅では、ジョブ ID の下に補足行(データソース · 種別(起動))。指定が「あり」のタグも残る', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1100, height: 900 })
    await openJobs(page, {
      [LIST]: jsonResponse({
        ...jobList.empty(),
        items: [jobListItem({ job_id: 'job-opts', force_delete: true, trigger: 'schedule' })],
        total: 1,
      }),
    })

    const row = page.getByTestId('j1-row-job-opts')
    await expect(row.locator('.jobs-table__subline')).toContainText(
      'demo-handbook · クロール(定期)',
    )
    await expect(row.locator('.jobs-table__subline')).toContainText('強制削除モードあり')
  })
})

test.describe('DLG-3 取消(J1 の行)', () => {
  test('実行中のジョブ: 説明(次の確認点で止まる)・要確認・標準。202 で閉じて、スナックバー。一覧を再取得する。本文なしで 1 回だけ送る', async ({
    page,
  }) => {
    const api = await openJobs(page, {
      [CANCEL_JOB_3]: jsonResponse(cancelJobResponses.requested(), 202),
    })

    await cancelButton(page, 'job-3').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await expect(dlg.getByRole('heading', { name: 'ジョブを取消しますか' })).toBeVisible()
    await expect(dlg).toContainText('実行中のジョブ')
    await expect(dlg).toContainText('次の確認点で止まります')
    await dlg.getByRole('button', { name: '取消を要求' }).click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText(
      '取消を要求しました。完了はこの画面の状態で確認してください',
    )
    await expect.poll(() => api.callCount(LIST)).toBe(2)
    expect(api.callCount(CANCEL_JOB_3)).toBe(1)
    expect(api.requests.find((r) => r.path === '/jobs/job-3/cancel')?.bodyJson).toBeUndefined()
  })

  test('実行待ちのジョブ: すぐに取消される旨。200 で「取消しました」', async ({ page }) => {
    await openJobs(page, {
      [LIST]: jsonResponse({
        ...jobList.empty(),
        items: [
          jobListItem({ job_id: 'job-3', status: 'queued', cancellable: true, started_at: null }),
        ],
        total: 1,
      }),
      [CANCEL_JOB_3]: jsonResponse(cancelJobResponses.cancelled()),
    })

    await cancelButton(page, 'job-3').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await expect(dlg).toContainText('実行待ちのジョブ')
    await expect(dlg).toContainText('すぐに取消されます')
    await dlg.getByRole('button', { name: '取消を要求' }).click()

    await expect(snackbar(page)).toContainText('取消しました')
  })

  test('409 job_already_finished は成功扱い: 閉じて、すでに終了している旨(状態つき)のスナックバー。一覧を再取得する', async ({
    page,
  }) => {
    const api = await openJobs(page, {
      [CANCEL_JOB_3]: apiErrorResponse(409, 'job_already_finished', {
        details: { status: 'succeeded' },
      }),
    })

    await cancelButton(page, 'job-3').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await dlg.getByRole('button', { name: '取消を要求' }).click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText('ジョブはすでに終了しています(状態: 成功)')
    await expect.poll(() => api.callCount(LIST)).toBe(2)
  })

  test('409 job_not_cancellable: 開いたまま error のアラート(フォーカスが移る)。「閉じる」だけ。一覧を再取得する', async ({
    page,
  }) => {
    const api = await openJobs(page, {
      [CANCEL_JOB_3]: apiErrorResponse(409, 'job_not_cancellable'),
    })
    await cancelButton(page, 'job-3').click()
    const dlg = dialog(page, 'dlg-job-cancel')

    await dlg.getByRole('button', { name: '取消を要求' }).click()

    const alert = dlg.getByRole('alert')
    await expect(alert).toContainText('取消を要求できませんでした: 取消できない状態です')
    await expect(alert).toBeFocused()
    await expect(dlg.getByRole('button', { name: '取消を要求' })).toHaveCount(0)
    await expect(snackbar(page)).toHaveCount(0)
    // 状態が食い違っていたので、一覧を取り直す
    await expect.poll(() => api.callCount(LIST)).toBe(2)
    await dlg.getByRole('button', { name: '閉じる' }).click()
    await expect(dlg).toBeHidden()
  })

  for (const [name, response] of [
    ['Nginx の HTML の 502', nginxHtmlResponse(502)],
    ['Nginx の HTML の 504', nginxHtmlResponse(504)],
    ['通信断', networkErrorResponse()],
  ] as const) {
    test(`結果不明(${name}): 再試行を出さず、状態を確認する導線を出す。もう一度は送らない。一覧を再取得する`, async ({
      page,
    }) => {
      const api = await openJobs(page, { [CANCEL_JOB_3]: response })
      await cancelButton(page, 'job-3').click()
      const dlg = dialog(page, 'dlg-job-cancel')

      await dlg.getByRole('button', { name: '取消を要求' }).click()

      await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
      await expect(dlg.getByRole('link', { name: 'ジョブ一覧で確認' })).toBeVisible()
      await expect(dlg.getByRole('button', { name: '取消を要求' })).toHaveCount(0)
      await expect(dlg.getByRole('button', { name: '再試行' })).toHaveCount(0)
      expect(api.callCount(CANCEL_JOB_3)).toBe(1)
      await expect.poll(() => api.callCount(LIST)).toBe(2)
    })
  }

  test('データソースの違う行(J1): 説明と結果不明の導線が、その行のデータソースを指す', async ({
    page,
  }) => {
    await openJobs(page, {
      [LIST]: jsonResponse({
        ...jobList.empty(),
        items: [
          jobListItem({
            job_id: 'job-3',
            source_id: 'demo-wiki',
            status: 'running',
            cancellable: true,
          }),
        ],
        total: 1,
      }),
      [CANCEL_JOB_3]: networkErrorResponse(),
    })
    await cancelButton(page, 'job-3').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await expect(dlg).toContainText('(データソース demo-wiki)の取消を要求します')

    await dlg.getByRole('button', { name: '取消を要求' }).click()

    await expect(dlg.getByRole('link', { name: 'ジョブ一覧で確認' })).toHaveAttribute(
      'href',
      '/admin/jobs?source=demo-wiki',
    )
    await expect(dlg.getByRole('link', { name: 'データソースの詳細で確認' })).toHaveAttribute(
      'href',
      '/admin/sources/demo-wiki',
    )
  })

  test('503 crawler_unavailable(再試行できる): 実行ボタンが「再試行」になって残る。押すともう一度送る', async ({
    page,
  }) => {
    const api = await openJobs(page, {
      [CANCEL_JOB_3]: [
        apiErrorResponse(503, 'crawler_unavailable', { retryable: true }),
        jsonResponse(cancelJobResponses.requested(), 202),
      ],
    })
    await cancelButton(page, 'job-3').click()
    const dlg = dialog(page, 'dlg-job-cancel')

    await dlg.getByRole('button', { name: '取消を要求' }).click()
    await expect(dlg.getByRole('alert')).toContainText('取消を要求できませんでした')
    await dlg.getByRole('button', { name: '再試行' }).click()

    await expect(dlg).toBeHidden()
    expect(api.callCount(CANCEL_JOB_3)).toBe(2)
  })

  test('フォーカス: 初期フォーカスは見出し。Tab はダイアログ内を巡回する。Esc で閉じ、取消ボタンへ戻る', async ({
    page,
  }) => {
    await openJobs(page)
    await cancelButton(page, 'job-3').focus()
    await page.keyboard.press('Enter')
    const dlg = dialog(page, 'dlg-job-cancel')

    await expect(dlg.getByRole('heading', { name: 'ジョブを取消しますか' })).toBeFocused()
    for (let i = 0; i < 12; i++) {
      await page.keyboard.press('Tab')
      expect(await dlg.evaluate((element) => element.contains(document.activeElement))).toBe(true)
    }
    await page.keyboard.press('Escape')

    await expect(dlg).toBeHidden()
    await expect(cancelButton(page, 'job-3')).toBeFocused()
  })

  test('取消ボタンの名前は「取消(ジョブ ID)」。ジョブ ID の違う行の取消を取り違えない', async ({
    page,
  }) => {
    await openJobs(page, {
      [LIST]: jsonResponse({
        ...jobList.empty(),
        items: [
          jobListItem({ job_id: 'job-a', status: 'running', cancellable: true }),
          jobListItem({ job_id: 'job-b', status: 'running', cancellable: true }),
        ],
        total: 2,
      }),
      'POST /jobs/job-b/cancel': jsonResponse({ job_id: 'job-b', status: 'running' }, 202),
    })

    await cancelButton(page, 'job-b').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await expect(dlg).toContainText('job-b')
    await expect(dlg).not.toContainText('job-a')
    await dlg.getByRole('button', { name: '取消を要求' }).click()
    await expect(snackbar(page)).toContainText('取消を要求しました')
  })
})

// ── J2 ──────────────────────────────────────────────────────────────────────────────────────────

/** クロールのジョブの詳細に、削除結果(現在値なし=クロールが終わるまで待つ)を足す。実 API は crawl に常に `deletion` を返す。 */
function crawl(jobId: string, base: JobDetailResponse = jobDetails.succeeded()): JobDetailResponse {
  return {
    ...base,
    job_id: jobId,
    deletion:
      base.deletion ??
      deletionOf({ current_state: 'not_found', current: null, confirmation: null }),
  }
}

const withId = (jobId: string, base: JobDetailResponse): JobDetailResponse => ({
  ...base,
  job_id: jobId,
})

const headerAction = (page: Page, name: string) =>
  actions(page).getByRole('button', { name, exact: true })
const heading2 = (page: Page) => page.getByRole('heading', { level: 2 })

test.describe('J2 ジョブ詳細: 状態ごとの見え方', () => {
  test('実行中: 状態タグ・データソースへのリンク・自動更新の表示・「更新」「取消」。概要・登録結果(集計の途中)・削除結果(待ち)', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 1000 })
    await openJob(page, 'job-run', crawl('job-run', jobDetails.running()), {
      'GET /sources/demo-handbook': jsonResponse(sourceDetails.normal()),
    })

    const h1 = page.getByRole('heading', { level: 1 })
    await expect(h1).toContainText('job-run')
    await expect(h1).toContainText('実行中')
    await expect(page.getByText('データソース demo-handbook のクロール')).toBeVisible()
    await expect(page.getByTestId('j2-auto-refresh')).toContainText(
      /自動更新 10 秒ごと · 最終更新 \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/,
    )
    await expect(actions(page).getByRole('button')).toHaveText(['更新', '取消'])
    await expect(heading2(page)).toHaveText(['概要', '登録結果', '削除結果'])

    const summary = page.getByTestId('j2-summary')
    await expect(summary).toContainText('種別')
    await expect(summary).toContainText('クロール')
    await expect(summary).toContainText('手動')
    await expect(summary).toContainText(/強制削除モード:\s*なし\s*\/\s*再書き込みモード:\s*なし/)
    await expect(summary).toContainText(/2026-11-22 10:00 \/ 2026-11-22 10:00 \/ —/)
    await expect(summary).toContainText('リース期限')
    await expect(summary).toContainText('2026-11-22 10:07')
    const registration = page.getByTestId('j2-registration')
    await expect(registration).toContainText('集計の途中')
    await expect(registration).toContainText('120')
    await expect(registration.getByText('新規 2 · 更新 12')).toBeVisible()
    await expect(page.getByTestId('j2-deletion')).toContainText(
      'クロールが完了すると、削除の判断の結果がここに表示されます。',
    )
    await page.getByText('データソース demo-handbook のクロール').getByRole('link').click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
  })

  test('成功: 操作なし・自動更新の表示なし。登録結果は確定。削除結果は削除完了+削除件数', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-ok',
      crawl('job-ok', {
        ...jobDetails.succeeded(),
        deletion: deletionOf({
          confirmation: 'confirmed',
          current: { ...deletionOf().current!, status: 'deleted', deleted_count: 3 },
        }),
      }),
    )

    await expect(page.getByRole('heading', { level: 1 })).toContainText('成功')
    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)
    await expect(page.getByTestId('j2-registration')).toContainText('確定')
    const deletion = page.getByTestId('j2-deletion')
    await expect(deletion).toContainText('削除完了')
    await expect(deletion).toContainText('削除件数')
    await expect(deletion).toContainText('3 件')
    await expect(page.locator('[data-testid^="j2-alert"]')).toHaveCount(0)
  })

  test('失敗(最新のジョブ): error のアラート(理由の見出し・詳細・次の行動)。「再実行」が主操作。取消・更新はない。設定を確認へのリンク', async ({
    page,
  }) => {
    await openJob(page, 'job-fail', crawl('job-fail', jobDetails.failedRerunnable()), {
      'GET /sources/demo-handbook': jsonResponse(sourceDetails.normal()),
    })

    await expect(page.getByRole('heading', { level: 1 })).toContainText('失敗')
    const alert = page.getByTestId('j2-alert-failed')
    await expect(alert).toContainText('設定が正しくありません')
    await expect(alert).toContainText('詳細: root: `/` で始まる絶対パスでない')
    await expect(alert).toContainText('設定を確認してください。')
    await expect(alert).toHaveAttribute('role', 'status')
    await expect(actions(page).getByRole('button')).toHaveText(['再実行'])
    await expect(headerAction(page, '再実行')).toBeEnabled()
    await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)
    await alert.getByRole('link', { name: '設定を確認' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook\/edit$/)
  })

  test('失敗(理由が未知のコード・詳細なし): 「失敗しました(コード)」。次の行動は出さない', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-fail',
      crawl('job-fail', {
        ...jobDetails.failedRerunnable(),
        failure_reason: 'brand_new_reason',
        failure_detail: null,
      }),
    )

    const alert = page.getByTestId('j2-alert-failed')
    await expect(alert).toContainText('失敗しました(brand_new_reason)')
    await expect(alert.locator('p')).toHaveCount(1)
  })

  test('失敗(より新しいジョブがある): 「再実行」は無効で、理由が aria-describedby で結ばれる', async ({
    page,
  }) => {
    await openJob(page, 'job-old', crawl('job-old', jobDetails.failedSuperseded()))

    const rerun = headerAction(page, '再実行')
    await expect(rerun).toBeDisabled()
    const reason =
      '新しいジョブがあるため再実行できません。データソースからクロールを起動してください。'
    await expect(page.getByText(reason)).toBeVisible()
    await expect(rerun).toHaveAccessibleDescription(reason)
  })

  test('失敗(データソースの設定がない=削除済み): 「再実行」を出さず、補足を出す', async ({
    page,
  }) => {
    await openJob(page, 'job-gone', crawl('job-gone', jobDetails.failedSourceMissing()))

    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-action-note')).toContainText(
      'データソースが登録されていないため、再実行できません。',
    )
  })

  test('リース切れ(ロック未解放): 「失敗(リース切れ)」+補足、warning のアラート、「ロックを解放…」が主操作、「再実行」は無効+理由。取消はない。ロック状態カード', async ({
    page,
  }) => {
    await openJob(page, 'job-stalled', crawl('job-stalled', jobDetails.stalledWithLeaseExpiry()))

    const h1 = page.getByRole('heading', { level: 1 })
    await expect(h1).toContainText('失敗(リース切れ)')
    await expect(page.getByText('ロック未解放 · データソース')).toBeVisible()
    const alert = page.getByTestId('j2-alert-stalled')
    await expect(alert).toContainText('このジョブは止まっています(リース切れ)')
    await expect(alert).toContainText('リース期限(2026-11-22 10:03)を過ぎても終了していません。')
    await expect(alert).toContainText(
      'ロックを解放すると、ジョブは「失敗(ロック解放済み)」になります。',
    )
    await expect(actions(page).getByRole('button')).toHaveText(['再実行', 'ロックを解放…'])
    await expect(headerAction(page, '再実行')).toBeDisabled()
    await expect(headerAction(page, '再実行')).toHaveAccessibleDescription(
      'ロックを解放すると再実行できます。',
    )
    await expect(headerAction(page, 'ロックを解放…')).toBeEnabled()
    await expect(page.getByRole('button', { name: '取消', exact: true })).toHaveCount(0)
    await expect(page.getByTestId('j2-summary')).toContainText('2026-11-22 10:03(期限切れ)')
    await expect(page.getByTestId('j2-lock')).toContainText(
      'ロックを保持しています。保存上のジョブの状態は「実行中」のままです。',
    )
    // 自動更新の対象ではない(止まっているため)
    await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)
  })

  test('stalled=true かつ lease_expires_at=null: 「期限を確認できません(期限切れ)」。アラートは日時を書かない', async ({
    page,
  }) => {
    await openJob(page, 'job-stalled', crawl('job-stalled', jobDetails.stalledWithoutLeaseExpiry()))

    await expect(page.getByTestId('j2-summary')).toContainText('期限を確認できません(期限切れ)')
    const alert = page.getByTestId('j2-alert-stalled')
    await expect(alert).toContainText('リース期限を過ぎても終了していません。')
    await expect(alert).not.toContainText('リース期限(')
  })

  test('ロック解放済み(失敗の理由が lock_released): 「失敗(ロック解放済み)」(枠線のみ)。info のアラート。「再実行」が主操作', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-released',
      crawl('job-released', {
        ...jobDetails.failedRerunnable(),
        failure_reason: 'lock_released',
        failure_detail: null,
      }),
    )

    await expect(page.getByRole('heading', { level: 1 })).toContainText('失敗(ロック解放済み)')
    const alert = page.getByTestId('j2-alert-lock-released')
    await expect(alert).toContainText(/^ロックを解放しました\(\d{4}-\d{2}-\d{2} \d{2}:\d{2}\)/)
    await expect(alert).toContainText(
      'ジョブは再起動されません。「再実行」でクロールを起動し直してください。',
    )
    await expect(page.getByTestId('j2-alert-failed')).toHaveCount(0)
    await expect(headerAction(page, '再実行')).toBeEnabled()
    await expect(page.getByTestId('j2-lock')).toHaveCount(0)
  })

  test('警告(AF-8): 概要の上に「警告(N 件)」。日本語の見出し+詳細+コード。未知のコード・code が文字列でない要素も壊れない', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-warn',
      crawl('job-warn', {
        ...jobDetails.warnings(),
        warnings: [
          {
            code: 'invalid_external_id',
            count: 3,
            examples: [{ reason: 'invalid', external_id: 'dummy/file?.txt' }],
          },
          {
            code: 'enumerated_zero_after_nonzero',
            previous_job_id: 'job-prev',
            previous_enumerated_count: 120,
          },
          { code: 'brand_new_warning' },
          { code: 42 },
          { note: 'no code' },
        ],
      }),
      { 'GET /jobs/job-prev': jsonResponse(withId('job-prev', jobDetails.succeeded())) },
    )

    const warnings = page.getByTestId('j2-warnings')
    await expect(warnings.getByRole('heading', { level: 2 })).toHaveText('警告(5 件)')
    await expect(warnings).toContainText('識別子が不正な文書があります(3 件)')
    await expect(warnings).toContainText('例: dummy/file?.txt(切り詰めた表示)')
    await expect(warnings).toContainText('invalid_external_id')
    await expect(warnings).toContainText('列挙が 0 件でした(前回は 120 件)')
    await expect(warnings.getByText('未知の警告')).toBeVisible()
    await expect(warnings.getByText('brand_new_warning', { exact: true })).toHaveCount(1)
    await expect(warnings.getByText('警告があります')).toHaveCount(2)
    // 警告は、概要の上(失敗アラートの下)
    await expect(heading2(page).first()).toHaveText('警告(5 件)')
    await warnings.getByRole('link', { name: '前回のジョブ job-prev' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\/job-prev$/)
  })

  test('登録結果: スキップ・原本サイズ超過・エラーの値は文書の確認(X1)へのリンク。確定前に終わったときは「途中までの値」', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-part',
      crawl('job-part', {
        ...jobDetails.failedRerunnable(),
        registration: {
          ...jobDetails.succeeded().registration!,
          partial: true,
          phase: 'incomplete',
        },
      }),
    )

    const registration = page.getByTestId('j2-registration')
    await expect(registration).toContainText('途中までの値')
    await expect(registration.getByRole('link', { name: '3', exact: true })).toHaveAttribute(
      'href',
      '/admin/documents?source=demo-handbook&tab=skipped',
    )
    await expect(registration.getByRole('link', { name: '1', exact: true })).toHaveAttribute(
      'href',
      '/admin/documents?source=demo-handbook&tab=oversize',
    )
    await expect(registration.getByRole('link', { name: '2', exact: true })).toHaveAttribute(
      'href',
      '/admin/documents?source=demo-handbook&tab=extract-failed',
    )
    await expect(registration.getByRole('link', { name: /文書を確認する/ })).toHaveAttribute(
      'href',
      '/admin/documents?source=demo-handbook',
    )
  })

  test('削除結果: 割合ルールで削除なし(理由・しきい値・割合・0 件・補足)', async ({ page }) => {
    await openJob(
      page,
      'job-ratio',
      crawl('job-ratio', {
        ...jobDetails.succeeded(),
        status: 'partially_succeeded',
        deletion: deletionOf({
          confirmation: 'confirmed',
          current: {
            ...deletionOf().current!,
            status: 'skipped_by_ratio',
            target_count: 45,
            denominator: 210,
            deleted_count: 0,
          },
        }),
      }),
    )

    const deletion = page.getByTestId('j2-deletion')
    await expect(deletion).toContainText('削除なし(割合ルール)')
    await expect(deletion).toContainText(
      '削除対象が割合のしきい値を超えたため、このクロールでは削除しませんでした。',
    )
    await expect(deletion).toContainText('20 %')
    await expect(deletion).toContainText('45 件 / 210 件(21.4 %)')
    await expect(deletion).toContainText('0 件')
    await expect(deletion).toContainText('承認・却下の操作はありません。')
  })

  test('削除結果: 削除なし(失敗)の理由。読み取りに失敗したときは取得できない旨(取得時刻は出さない)', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-del-failed',
      crawl('job-del-failed', {
        ...jobDetails.failedRerunnable(),
        deletion: deletionOf({
          confirmation: 'confirmed',
          current: { ...deletionOf().current!, status: 'failed', reason: 'outcome_failed' },
        }),
      }),
    )
    await expect(page.getByTestId('j2-deletion')).toContainText('削除なし(失敗)')
    await expect(page.getByTestId('j2-deletion')).toContainText(
      'クロールが失敗したため、削除は行われませんでした。',
    )

    await openJob(
      page,
      'job-del-unavailable',
      crawl('job-del-unavailable', {
        ...jobDetails.succeeded(),
        deletion: deletionOf({
          confirmation: 'confirmed',
          current_state: 'unavailable',
          current: null,
        }),
      }),
    )
    await expect(page.getByTestId('j2-deletion')).toContainText('削除結果を取得できませんでした')
    await expect(page.getByTestId('j2-deletion')).not.toContainText('取得時刻')
  })

  test('取消(終了通知の後)+削除結果が結果未確認: 「取消は、削除を止めていません」の info と、Crawler の記録・現在値(取得時刻つき)の併記', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-cancelled',
      crawl('job-cancelled', {
        ...jobDetails.cancelledAfterFinishNotice(),
        deletion: deletionOf({ confirmation: 'unconfirmed' }),
      }),
    )

    await expect(page.getByTestId('j2-alert-cancel-after-finish-notice')).toContainText(
      '取消は、削除を止めていません',
    )
    const deletion = page.getByTestId('j2-deletion')
    await expect(deletion).toContainText('削除の結果を確認できませんでした(結果未確認)')
    await expect(
      deletion.getByRole('rowheader', { name: 'Crawler の記録(確認結果の区分)' }),
    ).toBeVisible()
    await expect(deletion.getByRole('rowheader', { name: '削除結果の現在値' })).toBeVisible()
    await expect(deletion).toContainText('結果未確認')
    await expect(deletion).toContainText(/取得時刻 2026-11-22 10:06/)
    await expect(actions(page)).toHaveCount(0)
  })

  test('結果不明で現在値の記録がない: 現在値は「—」。取得時刻は出さない', async ({ page }) => {
    await openJob(
      page,
      'job-unknown',
      crawl('job-unknown', {
        ...jobDetails.succeeded(),
        deletion: deletionOf({
          confirmation: 'unknown',
          current_state: 'not_found',
          current: null,
        }),
      }),
    )

    const deletion = page.getByTestId('j2-deletion')
    await expect(deletion).toContainText('削除の結果を確認できませんでした(結果不明)')
    await expect(deletion).toContainText('削除結果の記録が見つかりません')
    await expect(deletion).not.toContainText('取得時刻')
  })

  test('ソース削除ジョブ(失敗): 登録結果・削除結果のカードなし。「削除を再実行」が主操作。error のアラート', async ({
    page,
  }) => {
    await openJob(page, 'job-del', jobDetails.sourceDeleteFailed(), {
      [SOURCE_KEY]: jsonResponse(sourceDetails.deletingFailed('job-del')),
    })

    await expect(page.getByText('データソース demo-handbook のソース削除')).toBeVisible()
    await expect(heading2(page)).toHaveText(['概要'])
    await expect(page.getByTestId('j2-alert-failed')).toContainText('削除を完了できませんでした')
    await expect(page.getByTestId('j2-alert-failed')).toContainText(
      '「削除を再実行」で再開してください。ソース削除ジョブは取消できません。',
    )
    await expect(actions(page).getByRole('button')).toHaveText(['削除を再実行'])
    await expect(page.getByTestId('j2-summary')).not.toContainText('起動時の指定')
  })

  test('ソース削除ジョブ(実行中): 取消は出さず、取消できない旨の補足。更新は出す', async ({
    page,
  }) => {
    await openJob(page, 'job-del', { ...jobDetails.sourceDelete(), job_id: 'job-del' })

    await expect(page.getByTestId('j2-action-note')).toContainText(
      'ソース削除ジョブは取消できません。完了を待ってください。',
    )
    await expect(actions(page).getByRole('button')).toHaveText(['更新'])
  })

  test('status=null: タグ・操作を出さない。読めない件数は「—」(取得できません)。partial が読めないので確定・途中のタグも出さない', async ({
    page,
  }) => {
    await openJob(page, 'job-null', crawl('job-null', jobDetails.statusNull()))

    await expect(page.getByRole('heading', { level: 1 }).locator('.status-tag')).toHaveCount(0)
    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-action-note')).toContainText('操作を表示しません')
    const registration = page.getByTestId('j2-registration')
    await expect(registration).toContainText('取得できません')
    await expect(registration.locator('.v-chip')).toHaveCount(0)
  })

  test('stalled・rerunnable・latest_for_source が取得できない: 取消・再実行を出さず、確認できない旨を補足に出す', async ({
    page,
  }) => {
    await openJob(page, 'job-flags', crawl('job-flags', jobDetails.flagsUnavailable()))

    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-action-note')).toHaveText([
      'リース切れかどうかを確認できないため、取消・再実行を表示しません。',
      'データソースの最新のジョブかどうかを確認できないため、再実行を表示しません。',
    ])
  })

  test('見つかりません(404 job_not_found): 「ジョブが見つかりません」+一覧へ戻る。見出しの識別子だけ。操作なし', async ({
    page,
  }) => {
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      'GET /jobs/job-gone': apiErrorResponse(404, 'job_not_found'),
      [LIST]: jsonResponse(jobList.normal()),
      'GET /sources': jsonResponse(sourceList.normal()),
    })
    await page.goto('jobs/job-gone')

    await expect(page.getByTestId('j2-state-notfound')).toContainText('ジョブが見つかりません')
    await expect(page.getByTestId('j2-state-notfound')).toContainText(
      'ジョブ ID job-gone の記録はありません。一覧で確認してください。',
    )
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('job-gone')
    await expect(actions(page)).toHaveCount(0)
    await page.getByRole('link', { name: 'ジョブ一覧へ戻る' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs$/)
  })

  test('取得失敗: エラーブロック+再試行', async ({ page }) => {
    const key = jobDetailKey('job-err')
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      // 500 `internal_error` は再試行できない(retryable=false)ので、1 回で失敗する
      [key]: [
        apiErrorResponse(500, 'internal_error'),
        jsonResponse(crawl('job-err', jobDetails.failedRerunnable())),
      ],
    })
    await page.goto('jobs/job-err')
    await expect(page.getByTestId('j2-state-error')).toContainText('ジョブの詳細を取得できません')
    await expect(page.getByTestId('j2-state-error')).toContainText(
      'code: internal_error / HTTP 500',
    )
    await expect(actions(page)).toHaveCount(0)

    await page.getByRole('button', { name: '再試行' }).click()

    await expect(page.getByTestId('j2-summary')).toBeVisible()
    await expect(page.getByTestId('j2-state-error')).toHaveCount(0)
  })
})

test.describe('J2 のポーリング(Playwright の時計。FARC-U-8)', () => {
  const KEY = jobDetailKey('job-poll')
  const running = () => crawl('job-poll', jobDetails.running())
  const succeeded = () => crawl('job-poll', jobDetails.succeeded())

  test('実行中は 10 秒ごとに取り直し、終端(成功)で止まる。タグ・操作・自動更新の表示が追従する', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:00:00Z') })
    const api = await openJob(page, 'job-poll', running(), {
      [KEY]: [jsonResponse(running()), jsonResponse(running()), jsonResponse(succeeded())],
    })
    expect(api.callCount(KEY)).toBe(1)

    await page.clock.fastForward(9_000)
    await page.evaluate(() => 0)
    expect(api.callCount(KEY)).toBe(1)
    await page.clock.fastForward(2_000)
    await expect.poll(() => api.callCount(KEY)).toBe(2)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('実行中')

    // 次のタイマーは、直前の取得が終わってから作り直される。3 回目が成功(終端)で、増えるまで 10 秒ずつ進める。
    await expect
      .poll(
        async () => {
          await page.clock.fastForward(10_000)
          return api.callCount(KEY)
        },
        { intervals: [200] },
      )
      .toBe(3)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('成功')
    await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)
    await expect(actions(page)).toHaveCount(0)

    // 終端になったら止まる
    await page.clock.fastForward(120_000)
    await page.evaluate(() => 0)
    expect(api.callCount(KEY)).toBe(3)
  })

  test('失敗(終端)のジョブは、最初から取り直さない', async ({ page }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:00:00Z') })
    const api = await openJob(page, 'job-poll', crawl('job-poll', jobDetails.failedRerunnable()))

    await page.clock.fastForward(60_000)
    await page.evaluate(() => 0)
    expect(api.callCount(KEY)).toBe(1)
  })

  test('取消を要求した後も、終端になるまで続ける。202 の直後は実行中のまま、次の取得で取消になる', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:00:00Z') })
    const cancelled = () =>
      crawl('job-poll', { ...jobDetails.running(), status: 'cancelled', cancellable: false })
    const api = await openJob(page, 'job-poll', running(), {
      [KEY]: [jsonResponse(running()), jsonResponse(running()), jsonResponse(cancelled())],
      'POST /jobs/job-poll/cancel': jsonResponse({ job_id: 'job-poll', status: 'running' }, 202),
    })

    await headerAction(page, '取消').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await dlg.getByRole('button', { name: '取消を要求' }).click()
    await expect(snackbar(page)).toContainText('取消を要求しました')
    // 受付の直後の再取得(invalidate)。まだ実行中
    await expect.poll(() => api.callCount(KEY)).toBe(2)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('実行中')

    await expect
      .poll(
        async () => {
          await page.clock.fastForward(10_000)
          return api.callCount(KEY)
        },
        { intervals: [200] },
      )
      .toBe(3)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('取消')
    await expect(actions(page)).toHaveCount(0)
  })

  test('取り直しが失敗しても前回の表示を残し(stale)、一時的な障害ではポーリングを続ける。回復すれば stale が消える', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:00:00Z') })
    const api = await openJob(page, 'job-poll', running(), {
      [KEY]: [
        jsonResponse(running()),
        apiErrorResponse(500, 'internal_error'),
        jsonResponse(running()),
      ],
    })

    await page.clock.fastForward(11_000)
    await expect(page.getByTestId('j2-state-stale')).toContainText(
      '最新の状態を取得できませんでした',
    )
    await expect(headerAction(page, '取消')).toBeEnabled()
    await expect(page.getByTestId('j2-summary')).toBeVisible()
    await expect
      .poll(
        async () => {
          await page.clock.fastForward(10_000)
          return api.callCount(KEY)
        },
        { intervals: [200] },
      )
      .toBeGreaterThanOrEqual(3)
    await expect(page.getByTestId('j2-state-stale')).toHaveCount(0)
  })

  test('再取得が 404 job_not_found になったら「見つかりません」に切り替え、前回のデータに基づく操作・状態タグを残さない。ポーリングも止まる', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:00:00Z') })
    const api = await openJob(page, 'job-poll', running(), {
      [KEY]: [jsonResponse(running()), apiErrorResponse(404, 'job_not_found')],
    })
    await expect(headerAction(page, '取消')).toBeVisible()

    await page.clock.fastForward(11_000)

    await expect(page.getByTestId('j2-state-notfound')).toBeVisible()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('job-poll')
    await expect(page.getByRole('button', { name: '取消', exact: true })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '更新', exact: true })).toHaveCount(0)
    await expect(page.getByTestId('j2-summary')).toHaveCount(0)
    await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)
    const calls = api.callCount(KEY)
    await page.clock.fastForward(60_000)
    await page.evaluate(() => 0)
    expect(api.callCount(KEY)).toBe(calls)
  })

  test('「更新」で手動でも取り直せる', async ({ page }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:00:00Z') })
    const api = await openJob(page, 'job-poll', running())

    await headerAction(page, '更新').click()

    await expect.poll(() => api.callCount(KEY)).toBe(2)
  })
})

test.describe('FARC-U-2・FMOD-U-9: `.`・`..` のパス値の正規化(実ブラウザ)', () => {
  for (const path of ['jobs/.', 'jobs/%2e', 'jobs/%2E']) {
    test(`/${path} はブラウザが /jobs/ に正規化する(J1 が開き、J2 の EP は呼ばれない)`, async ({
      page,
    }) => {
      const api = await openJobs(page, {}, { path, waitForTable: false })

      await expect(page.getByRole('heading', { level: 1 })).toHaveText('ジョブ')
      expect(new URL(page.url()).pathname).toMatch(/^\/admin\/jobs\/?$/)
      expect(api.requests.filter((r) => r.path.startsWith('/jobs/'))).toEqual([])
    })
  }

  for (const path of ['jobs/..', 'jobs/%2e%2e', 'jobs/%2E%2E', 'jobs/.%2e', 'jobs/%2e.']) {
    test(`/${path} はブラウザが 1 階層上(/admin/)に正規化する。J2 の EP は呼ばれない`, async ({
      page,
    }) => {
      const api = await mockApi(page, {
        'GET /meta': jsonResponse(meta.noDashboards()),
        // 1 階層上(/admin/)は D1
        'GET /dashboard': jsonResponse(dashboard.allNormal()),
      })
      await page.goto(path)

      expect(new URL(page.url()).pathname).toBe('/admin/')
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      expect(api.requests.filter((r) => r.path.startsWith('/jobs'))).toEqual([])
    })
  }

  test('アプリ内のリンクで job_id が `..` の J2 へ移っても、取得せず「見つかりません」(別の EP に化けさせない)', async ({
    page,
  }) => {
    const api = await openJobs(page, {
      [LIST]: jsonResponse({
        ...jobList.empty(),
        items: [jobListItem({ job_id: '..' }), jobListItem({ job_id: '.' })],
        total: 2,
      }),
    })

    await page
      .getByTestId('j1-row-..')
      .getByRole('link', { name: '..', exact: true })
      .first()
      .click()

    await expect(page.getByTestId('j2-state-notfound')).toBeVisible()
    expect(api.requests.filter((r) => r.path !== '/jobs' && r.path.startsWith('/jobs'))).toEqual([])
    // 一覧の EP(`/jobs`)も、この遷移では再び呼ばれない
    expect(api.callCount(LIST)).toBe(1)
  })

  test('`a.b`・`my.job`・`..a` のように `.` を含むだけの job_id は、そのまま取得できる', async ({
    page,
  }) => {
    await openJob(page, 'my.job', crawl('my.job', jobDetails.succeeded()))

    await expect(page.getByTestId('j2-summary')).toBeVisible()
  })
})

test.describe('DLG-3 取消(J2 の見出し)', () => {
  const KEY = jobDetailKey('job-run')
  const CANCEL: ApiRouteKey = 'POST /jobs/job-run/cancel'
  const running = () => crawl('job-run', jobDetails.running())

  test('実行中のジョブを取消す: 202 でスナックバー。J2 を再取得する。ダイアログを開いた「取消」へフォーカスが戻り、見出しの操作が残る', async ({
    page,
  }) => {
    const api = await openJob(page, 'job-run', running(), {
      [CANCEL]: jsonResponse({ job_id: 'job-run', status: 'running' }, 202),
    })

    await headerAction(page, '取消').focus()
    await page.keyboard.press('Enter')
    const dlg = dialog(page, 'dlg-job-cancel')
    await expect(dlg).toContainText('実行中のジョブ')
    await expect(dlg).toContainText('job-run')
    await dlg.getByRole('button', { name: '取消を要求' }).click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText(
      '取消を要求しました。完了はこの画面の状態で確認してください',
    )
    await expect.poll(() => api.callCount(KEY)).toBe(2)
    expect(api.callCount(CANCEL)).toBe(1)
    await expect(headerAction(page, '取消')).toBeVisible()
    await expect(headerAction(page, '取消')).toBeFocused()
  })

  test('実行待ちのジョブを取消す: すぐに取消される旨。200 で「取消しました」。J2 を再取得して取消の状態に追従する(状態を画面から渡している)', async ({
    page,
  }) => {
    const queued = () => crawl('job-run', jobDetails.queued())
    const cancelled = () => ({ ...queued(), status: 'cancelled' as const, cancellable: false })
    const api = await openJob(page, 'job-run', queued(), {
      [KEY]: [jsonResponse(queued()), jsonResponse(cancelled())],
      [CANCEL]: jsonResponse({ job_id: 'job-run', status: 'cancelled' }),
    })

    await headerAction(page, '取消').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await expect(dlg).toContainText('実行待ちのジョブ')
    await expect(dlg).toContainText('すぐに取消されます')
    await expect(dlg).not.toContainText('次の確認点で止まります')
    await dlg.getByRole('button', { name: '取消を要求' }).click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText('取消しました')
    await expect.poll(() => api.callCount(KEY)).toBe(2)
    await expect(page.getByRole('button', { name: '取消', exact: true })).toHaveCount(0)
    expect(api.callCount(CANCEL)).toBe(1)
  })

  test('データソースの違うジョブ(J2): 説明と結果不明の導線が、そのジョブのデータソースを指す', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-run',
      { ...running(), source_id: 'demo-wiki' },
      {
        [CANCEL]: networkErrorResponse(),
      },
    )
    await headerAction(page, '取消').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await expect(dlg).toContainText('(データソース demo-wiki)の取消を要求します')

    await dlg.getByRole('button', { name: '取消を要求' }).click()

    await expect(dlg.getByRole('link', { name: 'ジョブ一覧で確認' })).toHaveAttribute(
      'href',
      '/admin/jobs?source=demo-wiki',
    )
    await expect(dlg.getByRole('link', { name: 'データソースの詳細で確認' })).toHaveAttribute(
      'href',
      '/admin/sources/demo-wiki',
    )
  })

  test('409 job_already_finished: 成功扱い。J2 を再取得して終端の状態に追従する', async ({
    page,
  }) => {
    const api = await openJob(page, 'job-run', running(), {
      [KEY]: [jsonResponse(running()), jsonResponse(crawl('job-run', jobDetails.succeeded()))],
      [CANCEL]: apiErrorResponse(409, 'job_already_finished', { details: { status: 'succeeded' } }),
    })

    await headerAction(page, '取消').click()
    await dialog(page, 'dlg-job-cancel').getByRole('button', { name: '取消を要求' }).click()

    await expect(snackbar(page)).toContainText('ジョブはすでに終了しています(状態: 成功)')
    await expect(page.getByRole('heading', { level: 1 })).toContainText('成功')
    await expect(page.getByRole('button', { name: '取消', exact: true })).toHaveCount(0)
    expect(api.callCount(KEY)).toBe(2)
  })

  test('結果不明(通信断): 再試行を出さず、状態を確認する導線。J2 を取り直す', async ({ page }) => {
    const api = await openJob(page, 'job-run', running(), { [CANCEL]: networkErrorResponse() })

    await headerAction(page, '取消').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await dlg.getByRole('button', { name: '取消を要求' }).click()

    await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
    await expect(dlg.getByRole('button', { name: '再試行' })).toHaveCount(0)
    await expect(dlg.getByRole('button', { name: '取消を要求' })).toHaveCount(0)
    expect(api.callCount(CANCEL)).toBe(1)
    await expect.poll(() => api.callCount(KEY)).toBe(2)
  })

  test('取消を要求した後の再取得が 404 なら、「見つかりません」に切り替わり、見出しの操作が消える', async ({
    page,
  }) => {
    await openJob(page, 'job-run', running(), {
      [KEY]: [jsonResponse(running()), apiErrorResponse(404, 'job_not_found')],
      [CANCEL]: apiErrorResponse(404, 'job_not_found'),
    })

    await headerAction(page, '取消').click()
    const dlg = dialog(page, 'dlg-job-cancel')
    await dlg.getByRole('button', { name: '取消を要求' }).click()
    await expect(dlg.getByRole('alert')).toContainText('ジョブが見つかりません')

    await expect(page.getByTestId('j2-state-notfound')).toBeVisible()
    await expect(actions(page)).toHaveCount(0)
  })

  test('Esc で閉じると、見出しの「取消」へフォーカスが戻る', async ({ page }) => {
    await openJob(page, 'job-run', running())
    await headerAction(page, '取消').focus()
    await page.keyboard.press('Enter')
    const dlg = dialog(page, 'dlg-job-cancel')
    await expect(dlg.getByRole('heading', { name: 'ジョブを取消しますか' })).toBeFocused()

    await page.keyboard.press('Escape')

    await expect(dlg).toBeHidden()
    await expect(headerAction(page, '取消')).toBeFocused()
  })
})

test.describe('DLG-4 再実行(J2 の見出し)', () => {
  const NEW_JOB = jobAccepted.crawl().job_id
  const CRAWL: ApiRouteKey = 'POST /sources/demo-handbook/crawl-jobs'
  const EXISTING_JOB_ID = existingJob().job_id

  /** 新しいジョブの J2(再実行の成功後に移る先)の応答を足す。 */
  const newJob = (): MockApiTable => ({
    [jobDetailKey(NEW_JOB)]: jsonResponse(
      withId(NEW_JOB, { ...jobDetails.queued(), source_id: 'demo-handbook' }),
    ),
  })

  const rerunDialog = (page: Page) => dialog(page, 'dlg-job-rerun')

  test('指定がどちらも「なし」: 要確認・標準。確認チェックなしで「同じ指定で再実行」。両方 false を明示して送り、新しいジョブの J2 へ移る', async ({
    page,
  }) => {
    const detail = crawl('job-fail', {
      ...jobDetails.failedRerunnable(),
      force_delete: false,
      rewrite_mode: false,
    })
    const api = await openJob(page, 'job-fail', detail, {
      [CRAWL]: jsonResponse(jobAccepted.crawl(), 202),
      ...newJob(),
    })

    await headerAction(page, '再実行').click()
    const dlg = rerunDialog(page)
    await expect(dlg.getByRole('heading', { name: 'ジョブを再実行しますか' })).toBeFocused()
    await expect(dlg).toContainText(
      'データソース demo-handbook の失敗したジョブ job-fail を、同じ指定で新しいジョブとして起動します',
    )
    await expect(dlg.getByRole('checkbox')).toHaveCount(0)
    // 実行ボタンは、指定がなくても「同じ指定で再実行」(jobs 2.10)
    await dlg.getByRole('button', { name: '同じ指定で再実行', exact: true }).click()

    await expect(page).toHaveURL(new RegExp(`/admin/jobs/${NEW_JOB}$`))
    await expect(page.getByRole('heading', { level: 1 })).toContainText(NEW_JOB)
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: false,
    })
    // 二重送信しない
    expect(api.callCount(CRAWL)).toBe(1)
  })

  test('強制削除・再書き込みを引き継ぐ: 読み取り専用で提示。確認するまで実行できない(理由つき)。送る本文は元の指定のまま', async ({
    page,
  }) => {
    const api = await openJob(
      page,
      'job-fail',
      crawl('job-fail', {
        ...jobDetails.failedRerunnable(),
        force_delete: true,
        rewrite_mode: true,
      }),
      {
        [CRAWL]: jsonResponse(jobAccepted.crawl({ force_delete: true, rewrite_mode: true }), 202),
        ...newJob(),
      },
    )

    await headerAction(page, '再実行').click()
    const dlg = rerunDialog(page)
    await expect(dlg).toContainText('引き継ぐ指定')
    await expect(dlg).toContainText(/強制削除モード:\s*あり/)
    await expect(dlg).toContainText(/再書き込みモード:\s*あり/)
    await expect(dlg).toContainText('削除対象が割合のしきい値を超えていても削除されます。')
    await expect(dlg).toContainText('全文書を書き直すため、時間がかかります。')
    // 指定のオン・オフはできない(チェックボックスは確認の 1 つだけ)
    await expect(dlg.getByRole('checkbox')).toHaveCount(1)
    const execute = dlg.getByRole('button', { name: '同じ指定で再実行' })
    await expect(execute).toBeDisabled()
    await expect(dlg.getByText('確認にチェックすると再実行できます。')).toBeVisible()
    await expect(execute).toHaveAccessibleDescription('確認にチェックすると再実行できます。')

    await dlg.getByRole('checkbox', { name: '引き継がれる指定とその影響を確認しました' }).check()
    await execute.click()

    await expect(page).toHaveURL(new RegExp(`/admin/jobs/${NEW_JOB}$`))
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: true,
      rewrite_mode: true,
    })
  })

  test('指定が記録にない(null): 「記録なし(なしとして実行)」と表示し、false で送る。強制削除を推測で付けない', async ({
    page,
  }) => {
    const api = await openJob(
      page,
      'job-null-flags',
      crawl('job-null-flags', jobDetails.failedNullFlags()),
      {
        [CRAWL]: jsonResponse(jobAccepted.crawl(), 202),
        ...newJob(),
      },
    )

    await headerAction(page, '再実行').click()
    const dlg = rerunDialog(page)
    await expect(dlg.getByText('記録なし(なしとして実行)')).toHaveCount(2)
    await expect(dlg.getByRole('checkbox')).toHaveCount(0)
    await dlg.getByRole('button', { name: '同じ指定で再実行' }).click()

    await expect(page).toHaveURL(new RegExp(`/admin/jobs/${NEW_JOB}$`))
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: false,
    })
  })

  // 強制削除と再書き込みを取り違えない(両方 true では取り違えを区別できない)。
  for (const [name, flags, shown] of [
    [
      '強制削除のみ',
      { forceDelete: true, rewriteMode: false },
      [/強制削除モード:\s*あり/, /再書き込みモード:\s*なし/],
    ],
    [
      '再書き込みのみ',
      { forceDelete: false, rewriteMode: true },
      [/強制削除モード:\s*なし/, /再書き込みモード:\s*あり/],
    ],
  ] as const) {
    test(`${name}を引き継ぐ: 提示と送る本文が、元の指定と同じ(強制削除と再書き込みを取り違えない)`, async ({
      page,
    }) => {
      const api = await openJob(
        page,
        'job-fail',
        crawl('job-fail', {
          ...jobDetails.failedRerunnable(),
          force_delete: flags.forceDelete,
          rewrite_mode: flags.rewriteMode,
        }),
        {
          [CRAWL]: jsonResponse(
            jobAccepted.crawl({ force_delete: flags.forceDelete, rewrite_mode: flags.rewriteMode }),
            202,
          ),
          ...newJob(),
        },
      )

      await headerAction(page, '再実行').click()
      const dlg = rerunDialog(page)
      for (const pattern of shown) await expect(dlg).toContainText(pattern)
      await dlg.getByRole('checkbox', { name: '引き継がれる指定とその影響を確認しました' }).check()
      await dlg.getByRole('button', { name: '同じ指定で再実行' }).click()

      await expect(page).toHaveURL(new RegExp(`/admin/jobs/${NEW_JOB}$`))
      expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
        force_delete: flags.forceDelete,
        rewrite_mode: flags.rewriteMode,
      })
    })
  }

  test('警告つき(強制削除・再書き込み)は、Esc・背面クリックでは閉じない。初期フォーカスは確認チェック。キャンセルで閉じ、「再実行」へフォーカスが戻る', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-fail',
      crawl('job-fail', { ...jobDetails.failedRerunnable(), force_delete: true }),
    )
    await headerAction(page, '再実行').focus()
    await page.keyboard.press('Enter')
    const dlg = rerunDialog(page)

    await expect(
      dlg.getByRole('checkbox', { name: '引き継がれる指定とその影響を確認しました' }),
    ).toBeFocused()
    for (let i = 0; i < 12; i++) {
      await page.keyboard.press('Tab')
      expect(await dlg.evaluate((element) => element.contains(document.activeElement))).toBe(true)
    }
    await page.keyboard.press('Escape')
    await expect(dlg).toBeVisible()
    await page.mouse.click(5, 5)
    await expect(dlg).toBeVisible()

    await dlg.getByRole('button', { name: 'キャンセル' }).click()
    await expect(dlg).toBeHidden()
    await expect(headerAction(page, '再実行')).toBeFocused()
  })

  test('409 lock_held(別のジョブが実行中): 移動せず、開いたまま error のアラート。引き継ぐ指定が反映されていない旨。「ジョブを表示」', async ({
    page,
  }) => {
    const api = await openJob(
      page,
      'job-fail',
      crawl('job-fail', { ...jobDetails.failedRerunnable(), force_delete: true }),
      {
        [CRAWL]: lockRefusals.heldCrawl(),
        // 「ジョブを表示」で移る先(ロックを保持している既存のジョブ)
        [jobDetailKey(EXISTING_JOB_ID)]: jsonResponse(
          withId(EXISTING_JOB_ID, jobDetails.running()),
        ),
      },
    )
    await headerAction(page, '再実行').click()
    const dlg = rerunDialog(page)
    await dlg.getByRole('checkbox', { name: '引き継がれる指定とその影響を確認しました' }).check()

    await dlg.getByRole('button', { name: '同じ指定で再実行' }).click()

    const alert = dlg.getByRole('alert')
    await expect(alert).toContainText('再実行できませんでした: 別のジョブが実行中です')
    await expect(alert).toContainText('指定した強制削除モードは反映されていません。')
    await expect(alert).toBeFocused()
    await expect(dlg.getByRole('button', { name: '同じ指定で再実行' })).toHaveCount(0)
    await expect(page).toHaveURL(/\/admin\/jobs\/job-fail$/)
    await alert.getByRole('link', { name: 'ジョブを表示' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\/job-20261122T010000Z-bbbb0002$/)
    expect(api.callCount(CRAWL)).toBe(1)
  })

  for (const [name, response] of [
    ['Nginx の HTML の 502', nginxHtmlResponse(502)],
    ['Nginx の HTML の 504', nginxHtmlResponse(504)],
    ['通信断', networkErrorResponse()],
  ] as const) {
    test(`結果不明(${name}): 再試行を出さず、状態を確認する導線(そのジョブのデータソース)。もう一度は送らない。移動しない。J2 を取り直す`, async ({
      page,
    }) => {
      const wikiCrawl: ApiRouteKey = 'POST /sources/demo-wiki/crawl-jobs'
      const api = await openJob(
        page,
        'job-fail',
        {
          ...crawl('job-fail', {
            ...jobDetails.failedRerunnable(),
            force_delete: false,
            rewrite_mode: false,
          }),
          source_id: 'demo-wiki',
        },
        { [wikiCrawl]: response },
      )
      await headerAction(page, '再実行').click()
      const dlg = rerunDialog(page)
      await expect(dlg).toContainText('データソース demo-wiki の失敗したジョブ job-fail')

      await dlg.getByRole('button', { name: '同じ指定で再実行' }).click()

      await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
      await expect(dlg.getByRole('link', { name: 'ジョブ一覧で確認' })).toHaveAttribute(
        'href',
        '/admin/jobs?source=demo-wiki',
      )
      await expect(dlg.getByRole('link', { name: 'データソースの詳細で確認' })).toHaveAttribute(
        'href',
        '/admin/sources/demo-wiki',
      )
      await expect(dlg.getByRole('button', { name: '同じ指定で再実行' })).toHaveCount(0)
      await expect(dlg.getByRole('button', { name: '再試行' })).toHaveCount(0)
      expect(api.callCount(wikiCrawl)).toBe(1)
      await expect(page).toHaveURL(/\/admin\/jobs\/job-fail$/)
      // 開いたとき・実行直前の再確認・(実行されたか分からないので)状態を確かめる取り直し
      await expect.poll(() => api.callCount(jobDetailKey('job-fail'))).toBe(3)
    })
  }

  test('メンテナンス中(409 maintenance_enabled): 開いたまま。「閉じる」だけ', async ({ page }) => {
    await openJob(
      page,
      'job-fail',
      crawl('job-fail', {
        ...jobDetails.failedRerunnable(),
        force_delete: false,
        rewrite_mode: false,
      }),
      { [CRAWL]: apiErrorResponse(409, 'maintenance_enabled') },
    )
    await headerAction(page, '再実行').click()
    const dlg = rerunDialog(page)

    await dlg.getByRole('button', { name: '同じ指定で再実行' }).click()

    await expect(dlg.getByRole('alert')).toContainText('再実行できませんでした: メンテナンス中です')
    await dlg.getByRole('button', { name: '閉じる' }).click()
    await expect(dlg).toBeHidden()
  })

  test('再実行の後に別のジョブが起動されていた(再取得でより新しいジョブがある): 再実行は無効+理由に変わる', async ({
    page,
  }) => {
    const key = jobDetailKey('job-fail')
    // 開いたとき・実行直前の再確認(まだ再実行できる)・送って拒否された後の取り直し(より新しいジョブがある)
    await openJob(page, 'job-fail', crawl('job-fail', jobDetails.failedRerunnable()), {
      [key]: [
        jsonResponse(crawl('job-fail', jobDetails.failedRerunnable())),
        jsonResponse(crawl('job-fail', jobDetails.failedRerunnable())),
        jsonResponse(crawl('job-fail', jobDetails.failedSuperseded())),
      ],
      [CRAWL]: lockRefusals.heldCrawl(),
    })
    await headerAction(page, '再実行').click()
    const dlg = rerunDialog(page)
    await dlg.getByRole('checkbox', { name: '引き継がれる指定とその影響を確認しました' }).check()
    await dlg.getByRole('button', { name: '同じ指定で再実行' }).click()
    await expect(dlg.getByRole('alert')).toBeVisible()
    await dlg.getByRole('button', { name: '閉じる' }).click()

    // 拒否(ロック・既存ジョブ)は画面の状態の食い違いなので、J2 を取り直す
    await expect(headerAction(page, '再実行')).toBeDisabled()
  })
})

test.describe('J2 からの DLG-5(リース切れ版)と削除の再実行', () => {
  const KEY = jobDetailKey('job-stalled')
  const RELEASE: ApiRouteKey = 'DELETE /sources/demo-handbook/lock'
  const stalled = () => crawl('job-stalled', jobDetails.stalledWithLeaseExpiry())
  const released = () =>
    crawl('job-stalled', {
      ...jobDetails.failedRerunnable(),
      force_delete: false,
      rewrite_mode: false,
      failure_reason: 'lock_released',
      failure_detail: null,
    })

  test('「ロックを解放…」: 警告つき。ジョブ ID・リース期限と、「失敗(ロック解放済み)」になる旨。確認チェックまで解放できない。解放後、J2 が「失敗(ロック解放済み)」+再実行できる状態に追従する', async ({
    page,
  }) => {
    const api = await openJob(page, 'job-stalled', stalled(), {
      [KEY]: [jsonResponse(stalled()), jsonResponse(released())],
      [RELEASE]: jsonResponse(releaseLockResponses.released()),
    })

    await headerAction(page, 'ロックを解放…').click()
    const dlg = dialog(page, 'dlg-lock-release')
    await expect(dlg.getByRole('heading', { name: 'ロックを解放しますか' })).toBeVisible()
    await expect(dlg).toContainText('job-stalled')
    await expect(dlg).toContainText('リース期限(2026-11-22 10:03)を過ぎて止まっています')
    await expect(dlg).toContainText('ジョブは「失敗(ロック解放済み)」になります')
    await expect(
      dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }),
    ).toBeFocused()
    const execute = dlg.getByRole('button', { name: 'ロックを解放' })
    await expect(execute).toBeDisabled()
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()
    await execute.click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText('ロックを解放しました')
    await expect.poll(() => api.callCount(KEY)).toBe(2)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('失敗(ロック解放済み)')
    await expect(page.getByTestId('j2-alert-lock-released')).toBeVisible()
    await expect(page.getByTestId('j2-lock')).toHaveCount(0)
    await expect(headerAction(page, '再実行')).toBeEnabled()
    await expect(headerAction(page, 'ロックを解放…')).toHaveCount(0)
    expect(api.callCount(RELEASE)).toBe(1)
  })

  test('released=false: 成功の文言にしない。閉じずに info のアラート。J2 を取り直す', async ({
    page,
  }) => {
    const api = await openJob(page, 'job-stalled', stalled(), {
      [RELEASE]: jsonResponse(releaseLockResponses.notReleased()),
    })
    await headerAction(page, 'ロックを解放…').click()
    const dlg = dialog(page, 'dlg-lock-release')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

    await dlg.getByRole('button', { name: 'ロックを解放' }).click()

    await expect(dlg.getByRole('alert')).toContainText('解放するロックがありませんでした')
    await expect(snackbar(page)).toHaveCount(0)
    await expect.poll(() => api.callCount(KEY)).toBe(2)
  })

  test('409 lock_in_use(リース期限内の実行中): 開いたまま理由と次の行動。結果不明(通信断)は再送を出さない', async ({
    page,
  }) => {
    await openJob(page, 'job-stalled', stalled(), {
      [RELEASE]: [lockRefusals.releaseInUseRunning(), networkErrorResponse()],
    })
    await headerAction(page, 'ロックを解放…').click()
    const dlg = dialog(page, 'dlg-lock-release')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()
    await dlg.getByRole('button', { name: 'ロックを解放' }).click()
    await expect(dlg.getByRole('alert')).toContainText('解放できませんでした: ジョブが実行中です')
    await dlg.getByRole('button', { name: '閉じる' }).click()

    await headerAction(page, 'ロックを解放…').click()
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()
    await dlg.getByRole('button', { name: 'ロックを解放' }).click()

    await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
    await expect(dlg.getByRole('button', { name: 'ロックを解放' })).toHaveCount(0)
  })

  test('期限を確認できないリース切れ(lease_expires_at=null): ダイアログは日時を書かず「リース期限を過ぎて」とだけ書く', async ({
    page,
  }) => {
    await openJob(page, 'job-stalled', crawl('job-stalled', jobDetails.stalledWithoutLeaseExpiry()))
    await headerAction(page, 'ロックを解放…').click()

    await expect(dialog(page, 'dlg-lock-release')).toContainText(
      'は、リース期限を過ぎて止まっています。',
    )
  })

  test('削除の再実行(ソース削除ジョブの失敗): 要確認・標準。EP-05 を 1 回だけ呼び、スナックバー。J2 を再取得する', async ({
    page,
  }) => {
    const delKey = jobDetailKey('job-del')
    const api = await openJob(page, 'job-del', jobDetails.sourceDeleteFailed(), {
      [SOURCE_KEY]: jsonResponse(sourceDetails.deletingFailed('job-del')),
      'POST /sources/demo-handbook/delete-jobs': jsonResponse(jobAccepted.sourceDelete(), 202),
    })

    await headerAction(page, '削除を再実行').click()
    const dlg = dialog(page, 'dlg-source-delete-rerun')
    await expect(
      dlg.getByRole('heading', { name: 'データソースの削除を再実行しますか' }),
    ).toBeVisible()
    await dlg.getByRole('button', { name: '削除を再実行' }).click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText('削除の再実行を受け付けました')
    await expect.poll(() => api.callCount(delKey)).toBe(2)
    expect(api.callCount('POST /sources/demo-handbook/delete-jobs')).toBe(1)
    // 再実行する削除ジョブ(この J2 のジョブ)の ID を rerun_of で送る
    const sent = api.requests.find((r) => r.method === 'POST')
    expect(sent?.searchParams.get('rerun_of')).toBe('job-del')
    // 送る前に、現在のデータソースを取り直している(開いたときの 1 回に加えて、実行直前の 1 回)
    const requested = api.requests.map((r) => `${r.method} ${r.path}`)
    const beforePost = requested.slice(
      0,
      requested.indexOf('POST /sources/demo-handbook/delete-jobs'),
    )
    expect(beforePost.filter((request) => request === SOURCE_KEY)).toHaveLength(2)
  })
})

test.describe('J2: ソース削除ジョブの「削除を再実行」は、現在のデータソース(EP-02)で確かめる', () => {
  const RERUN_ADVICE = '「削除を再実行」で再開してください。'
  const openDeleteJob = (page: Page, source: MockResponse) =>
    openJob(page, 'job-del', jobDetails.sourceDeleteFailed(), { [SOURCE_KEY]: source })

  test('削除中で、削除ジョブがこのジョブかつ失敗: 「削除を再実行」が主操作。補足なし。アラートが再実行を案内する', async ({
    page,
  }) => {
    await openDeleteJob(page, jsonResponse(sourceDetails.deletingFailed('job-del')))

    await expect(actions(page).getByRole('button')).toHaveText(['削除を再実行'])
    await expect(page.getByTestId('j2-action-note')).toHaveCount(0)
    await expect(page.getByTestId('j2-alert-failed')).toContainText(RERUN_ADVICE)
  })

  const NOT_SHOWN: [string, MockResponse, string][] = [
    [
      '削除が完了して同じ ID で再登録された(active)',
      jsonResponse(sourceDetails.normal()),
      '現在のデータソースの状態では再実行できません。データソースの詳細で確認してください。',
    ],
    [
      '別の削除ジョブが delete_job',
      jsonResponse(sourceDetails.deletingFailed('job-del-newer')),
      '現在のデータソースの状態では再実行できません。データソースの詳細で確認してください。',
    ],
    [
      'データソースがない(404)',
      apiErrorResponse(404, 'source_config_not_found'),
      'データソースは既に削除されています。',
    ],
    [
      '取得に失敗(500)',
      apiErrorResponse(500, 'internal_error'),
      'データソースの状態を確認できないため、削除の再実行を表示できません。',
    ],
  ]
  for (const [name, source, note] of NOT_SHOWN) {
    test(`${name}: 「削除を再実行」を出さず、理由を補足に出す。アラートも再実行を案内しない`, async ({
      page,
    }) => {
      await openDeleteJob(page, source)

      await expect(page.getByTestId('j2-action-note')).toHaveText(note)
      await expect(actions(page)).toHaveCount(0)
      const alert = page.getByTestId('j2-alert-failed')
      await expect(alert).toContainText('削除を完了できませんでした')
      await expect(alert).toContainText('ソース削除ジョブは取消できません。')
      await expect(alert).not.toContainText('削除を再実行')
    })
  }

  test('取得中(EP-02 が返らない): 「削除を再実行」も補足も出さない(確認できてから出す)', async ({
    page,
  }) => {
    await openDeleteJob(page, { kind: 'hang' })

    await expect(page.getByTestId('j2-alert-failed')).toBeVisible()
    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-action-note')).toHaveCount(0)
  })

  test('実行中のソース削除ジョブでは、データソースを取得しない(未モックの EP-02 を呼ばない)', async ({
    page,
  }) => {
    const api = await openJob(page, 'job-del', { ...jobDetails.sourceDelete(), job_id: 'job-del' })

    await expect(actions(page).getByRole('button')).toHaveText(['更新'])
    expect(api.callCount(SOURCE_KEY)).toBe(0)
  })
})

test.describe('J2: 操作の実行直前に最新の状態を確かめる(開いてから状態が変わっていたら、送らない)', () => {
  const DELETE: ApiRouteKey = 'POST /sources/demo-handbook/delete-jobs'
  const CRAWL: ApiRouteKey = 'POST /sources/demo-handbook/crawl-jobs'
  const writes = (api: Awaited<ReturnType<typeof mockApi>>) =>
    api.requests.filter((r) => r.method === 'POST')

  // 書き込みの EP(DELETE・CRAWL)は表に載せない。呼ばれたら、未モックの API としてテストが失敗する。
  test.describe('削除の再実行(EP-05)', () => {
    const dlgId = 'dlg-source-delete-rerun'

    const openRerun = async (page: Page, sources: MockResponse[]) => {
      const api = await openJob(page, 'job-del', jobDetails.sourceDeleteFailed(), {
        [SOURCE_KEY]: [jsonResponse(sourceDetails.deletingFailed('job-del')), ...sources],
      })
      await headerAction(page, '削除を再実行').click()
      const dlg = dialog(page, dlgId)
      await dlg.getByRole('button', { name: '削除を再実行', exact: true }).click()
      return { api, dlg }
    }

    for (const [name, source] of [
      ['再登録された(active)', jsonResponse(sourceDetails.normal())],
      ['別の削除ジョブが delete_job', jsonResponse(sourceDetails.deletingFailed('job-del-newer'))],
    ] as const) {
      test(`ダイアログを開いたあとに${name}: EP-05 を送らず、理由を出す。画面は最新の状態に追従する`, async ({
        page,
      }) => {
        const { api, dlg } = await openRerun(page, [source])

        const alert = dlg.getByRole('alert')
        await expect(alert).toContainText('削除を受け付けられませんでした: 状態が変わっています')
        await expect(alert).toContainText('何も送っていません')
        await expect(dlg.getByRole('button', { name: '削除を再実行', exact: true })).toHaveCount(0)
        expect(writes(api)).toEqual([])
        expect(api.callCount(DELETE)).toBe(0)

        await dlg.getByRole('button', { name: '閉じる' }).click()
        await expect(dlg).toBeHidden()
        await expect(actions(page)).toHaveCount(0)
        await expect(page.getByTestId('j2-action-note')).toContainText(
          '現在のデータソースの状態では再実行できません',
        )
      })
    }

    test('確認のあとに状態が変わった(EP-05 が 409): 理由を出し、「再読み込み」で J2 を取り直す。再試行は出さない', async ({
      page,
    }) => {
      const delKey = jobDetailKey('job-del')
      const api = await openJob(page, 'job-del', jobDetails.sourceDeleteFailed(), {
        [SOURCE_KEY]: jsonResponse(sourceDetails.deletingFailed('job-del')),
        [DELETE]: apiErrorResponse(409, 'delete_rerun_not_allowed'),
      })
      await headerAction(page, '削除を再実行').click()
      const dlg = dialog(page, dlgId)
      await dlg.getByRole('button', { name: '削除を再実行', exact: true }).click()

      const alert = dlg.getByRole('alert')
      await expect(alert).toContainText('削除を受け付けられませんでした: 状態が変わっています')
      await expect(alert).toContainText('削除は実行されていません。')
      await expect(dlg.getByRole('button', { name: '削除を再実行', exact: true })).toHaveCount(0)
      await expect(dlg.getByRole('button', { name: '再試行' })).toHaveCount(0)
      expect(api.callCount(DELETE)).toBe(1)
      expect(api.callCount(delKey)).toBe(1)

      await alert.getByRole('button', { name: '再読み込み' }).click()

      await expect.poll(() => api.callCount(delKey)).toBe(2)
    })

    test('ダイアログを開いたあとにデータソースが削除された(404): 送らず、削除済みの旨。画面も追従する', async ({
      page,
    }) => {
      const { api, dlg } = await openRerun(page, [apiErrorResponse(404, 'source_config_not_found')])

      await expect(dlg.getByRole('alert')).toContainText('データソースは既に削除されています。')
      expect(writes(api)).toEqual([])
      await dlg.getByRole('button', { name: '閉じる' }).click()
      await expect(page.getByTestId('j2-action-note')).toHaveText(
        'データソースは既に削除されています。',
      )
    })

    test('実行直前の取得に失敗: 送らず、「再試行」で取り直す。条件を満たしていれば、そのとき送る', async ({
      page,
    }) => {
      const { api, dlg } = await openRerun(page, [
        apiErrorResponse(500, 'internal_error'),
        jsonResponse(sourceDetails.deletingFailed('job-del')),
      ])

      await expect(dlg.getByRole('alert')).toContainText('最新の状態を確認できません')
      expect(writes(api)).toEqual([])

      // EP-05 はここで初めて必要になる
      await api.respond(DELETE, jsonResponse(jobAccepted.sourceDelete(), 202))
      await dlg.getByRole('button', { name: '再試行' }).click()

      await expect(dlg).toBeHidden()
      expect(api.callCount(DELETE)).toBe(1)
    })
  })

  test.describe('クロールの再実行(DLG-4。EP-06)', () => {
    const dlgId = 'dlg-job-rerun'
    const noFlags = (overrides: Partial<JobDetailResponse> = {}) =>
      crawl('job-fail', {
        ...jobDetails.failedRerunnable(),
        force_delete: false,
        rewrite_mode: false,
        ...overrides,
      })

    const openRerun = async (page: Page, latest: MockResponse) => {
      const api = await openJob(page, 'job-fail', noFlags(), {
        [jobDetailKey('job-fail')]: [jsonResponse(noFlags()), latest],
      })
      await headerAction(page, '再実行').click()
      const dlg = dialog(page, dlgId)
      await dlg.getByRole('button', { name: '同じ指定で再実行', exact: true }).click()
      return { api, dlg }
    }

    test('ダイアログを開いたあとに、別のクロールが起動された(superseded): EP-06 を送らず、理由を出す。画面の「再実行」は無効に追従する', async ({
      page,
    }) => {
      const { api, dlg } = await openRerun(
        page,
        jsonResponse(crawl('job-fail', jobDetails.failedSuperseded())),
      )

      const alert = dlg.getByRole('alert')
      await expect(alert).toContainText('再実行できませんでした: 状態が変わっています')
      await expect(alert).toContainText(
        '新しいジョブがあるため再実行できません。データソースからクロールを起動してください。',
      )
      await expect(dlg.getByRole('button', { name: '同じ指定で再実行' })).toHaveCount(0)
      expect(writes(api)).toEqual([])
      expect(api.callCount(CRAWL)).toBe(0)

      await dlg.getByRole('button', { name: '閉じる' }).click()
      await expect(headerAction(page, '再実行')).toBeDisabled()
    })

    test('ダイアログを開いたあとに、ロックが残った(stalled): 送らず、「ロックを解放すると再実行できます。」', async ({
      page,
    }) => {
      const { api, dlg } = await openRerun(
        page,
        jsonResponse(
          noFlags({ rerunnable: false, rerun_blocked_reason: 'stalled', status: 'failed' }),
        ),
      )

      await expect(dlg.getByRole('alert')).toContainText('ロックを解放すると再実行できます。')
      expect(writes(api)).toEqual([])
    })

    test('実行直前の再取得で rerunnable が確認できない(null): 送らない', async ({ page }) => {
      const { api, dlg } = await openRerun(
        page,
        jsonResponse(noFlags({ rerunnable: null, rerun_blocked_reason: null })),
      )

      await expect(dlg.getByRole('alert')).toContainText('再実行できない状態になっています')
      expect(writes(api)).toEqual([])
    })

    test('表示している指定と、取り直した記録の指定が食い違う: 送らず、開き直すよう促す', async ({
      page,
    }) => {
      const { api, dlg } = await openRerun(page, jsonResponse(noFlags({ force_delete: true })))

      await expect(dlg.getByRole('alert')).toContainText(
        '引き継ぐ指定が、ジョブの最新の記録と異なります',
      )
      expect(writes(api)).toEqual([])
    })

    test('実行直前の取得に失敗(通信断): 送らず、「再試行」を出す。再試行で取り直し、再実行できれば送って新しいジョブへ移る', async ({
      page,
    }) => {
      const newJobId = jobAccepted.crawl().job_id
      const key = jobDetailKey('job-fail')
      const api = await openJob(page, 'job-fail', noFlags(), {
        [key]: [jsonResponse(noFlags()), networkErrorResponse(), jsonResponse(noFlags())],
        [jobDetailKey(newJobId)]: jsonResponse(
          withId(newJobId, { ...jobDetails.queued(), source_id: 'demo-handbook' }),
        ),
      })
      await headerAction(page, '再実行').click()
      const dlg = dialog(page, dlgId)
      await dlg.getByRole('button', { name: '同じ指定で再実行', exact: true }).click()

      await expect(dlg.getByRole('alert')).toContainText('最新の状態を確認できません')
      expect(writes(api)).toEqual([])

      await api.respond(CRAWL, jsonResponse(jobAccepted.crawl(), 202))
      await dlg.getByRole('button', { name: '再試行' }).click()

      await expect(page).toHaveURL(new RegExp(`/admin/jobs/${newJobId}$`))
      expect(api.callCount(CRAWL)).toBe(1)
    })
  })
})

test.describe('J2: 失敗アラートの次の行動は、画面に出ている操作と食い違わない', () => {
  test('より新しいジョブがある(「再実行」は無効): 理由の見出し・詳細は出すが、「しばらくしてから再実行してください」は案内しない', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-old',
      crawl('job-old', {
        ...jobDetails.failedSuperseded(),
        failure_reason: 'indexer_unavailable',
        failure_detail: 'indexer 503',
      }),
    )

    await expect(headerAction(page, '再実行')).toBeDisabled()
    await expect(page.getByText('新しいジョブがあるため再実行できません。')).toBeVisible()
    const alert = page.getByTestId('j2-alert-failed')
    await expect(alert).toContainText('詳細: indexer 503')
    await expect(alert).not.toContainText('再実行')
  })

  test('再実行できる(最新のジョブ): 同じ理由で、再実行を案内する', async ({ page }) => {
    await openJob(
      page,
      'job-fail',
      crawl('job-fail', {
        ...jobDetails.failedRerunnable(),
        failure_reason: 'indexer_unavailable',
      }),
    )

    await expect(headerAction(page, '再実行')).toBeEnabled()
    await expect(page.getByTestId('j2-alert-failed')).toContainText(
      'しばらくしてから再実行してください。',
    )
  })

  for (const [name, base] of [
    ['データソースがない(source_missing)', jobDetails.failedSourceMissing()],
    [
      'データソースが削除中(source_deleting)',
      jobDetail({ status: 'failed', rerunnable: false, rerun_blocked_reason: 'source_deleting' }),
    ],
  ] as const) {
    test(`${name}: 「再実行」を出さない。アラートも再実行を案内しない(設定へのリンクは残る)`, async ({
      page,
    }) => {
      await openJob(
        page,
        'job-gone',
        crawl('job-gone', { ...base, failure_reason: 'config_invalid' }),
      )

      await expect(actions(page)).toHaveCount(0)
      const alert = page.getByTestId('j2-alert-failed')
      await expect(alert).toContainText('設定を確認してください。')
      await expect(alert.getByRole('link', { name: '設定を確認' })).toBeVisible()
      await expect(alert).not.toContainText('再実行')
    })
  }

  test('リース切れ: ロック解放後の再実行を約束しない。解放済み(再実行できない状態)も「再実行」を案内しない', async ({
    page,
  }) => {
    await openJob(page, 'job-stalled', crawl('job-stalled', jobDetails.stalledWithLeaseExpiry()))
    await expect(page.getByTestId('j2-alert-stalled')).not.toContainText('再実行')
  })

  test('ロック解放済みで、より新しいジョブがある: 「再実行でクロールを起動し直して」を案内しない', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-released',
      crawl('job-released', { ...jobDetails.failedSuperseded(), failure_reason: 'lock_released' }),
    )

    const alert = page.getByTestId('j2-alert-lock-released')
    await expect(alert).toContainText('ジョブは再起動されません。')
    await expect(alert).not.toContainText('再実行')
  })
})

test.describe('J2・ダイアログのレスポンシブ(実ブラウザ)', () => {
  const LONG = (): JobDetailResponse =>
    crawl('job-wide', {
      ...jobDetails.failedRerunnable(),
      force_delete: true,
      rewrite_mode: true,
      failure_detail: 'root: /very/long/path/'.padEnd(200, 'x'),
      warnings: [
        {
          code: 'invalid_external_id',
          count: 3,
          examples: [{ reason: 'bad', external_id: 'dummy/'.padEnd(120, 'y') }],
        },
      ],
      deletion: deletionOf({ confirmation: 'unconfirmed' }),
    })

  for (const width of [375, 768, 840, 1024, 1280]) {
    test(`幅 ${width}px: J1・J2${width === 375 || width === 1280 ? '・DLG-3・DLG-4' : ''}でページ全体の横スクロールがない`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 800 })
      await mockApi(page, {
        'GET /meta': jsonResponse(meta.noDashboards()),
        'GET /sources': jsonResponse(sourceList.normal()),
        [LIST]: jsonResponse({
          ...jobList.normal(),
          items: [
            ...jobList.normal().items,
            ...jobList.stalled().items,
            jobListItem({
              job_id: 'job-with-a-very-long-identifier-for-wrapping-0123456789',
              force_delete: true,
              rewrite_mode: true,
            }),
          ],
          total: 7,
        }),
        [jobDetailKey('job-wide')]: jsonResponse(LONG()),
        'POST /sources/demo-handbook/crawl-jobs': lockRefusals.heldCrawl(),
        [CANCEL_JOB_3]: apiErrorResponse(409, 'job_not_cancellable'),
      })
      await page.goto('jobs')
      await expect(page.getByTestId('j1-jobs-table')).toBeVisible()
      await expectNoHorizontalOverflow(page, 'J1')

      if (width === 375 || width === 1280) {
        await cancelButton(page, 'job-3').click()
        const cancelDlg = dialog(page, 'dlg-job-cancel')
        await cancelDlg.getByRole('button', { name: '取消を要求' }).click()
        await expect(cancelDlg.getByRole('alert')).toBeVisible()
        await expectNoHorizontalOverflow(page, 'DLG-3')
        await cancelDlg.getByRole('button', { name: '閉じる' }).click()
      }

      await page.goto('jobs/job-wide')
      await expect(page.getByTestId('j2-summary')).toBeVisible()
      await expectNoHorizontalOverflow(page, 'J2')

      if (width === 375 || width === 1280) {
        await headerAction(page, '再実行').click()
        const dlg = dialog(page, 'dlg-job-rerun')
        await dlg
          .getByRole('checkbox', { name: '引き継がれる指定とその影響を確認しました' })
          .check()
        await dlg.getByRole('button', { name: '同じ指定で再実行' }).click()
        await expect(dlg.getByRole('alert')).toBeVisible()
        await expectNoHorizontalOverflow(page, 'DLG-4')
        const box = await dlg.locator('.confirm-dialog').boundingBox()
        expect((box?.x ?? -1) >= 0 && (box?.x ?? 0) + (box?.width ?? 0) <= width).toBe(true)
        await expect(dlg.getByRole('button', { name: '閉じる' })).toBeInViewport()
      }
    })
  }
})
