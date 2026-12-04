// J1 ジョブ一覧の E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。表示・ページング・絞り込みの URL 同期と、カード幅での列の省略(実ブラウザ)を確かめる。
import type { Page } from '@playwright/test'

import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { E2E_BASE_URL } from '../../../support/shared/e2eServer'
import { jobDetails, jobList, jobListItem } from '../../../support/admin/fixtures/jobs'
import { sourceDetails } from '../../../support/admin/fixtures/sources'
import { mockApi } from '../../../support/admin/mockApi'
import { LIST, cancelButton, openJobs } from './jobsHelpers'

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
