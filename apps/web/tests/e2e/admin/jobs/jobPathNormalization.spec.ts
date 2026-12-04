// FARC-U-2・FMOD-U-9: `.`・`..` のパス値の正規化の E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。実ブラウザで確かめる。
import { jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobDetails, jobList, jobListItem } from '../../../support/admin/fixtures/jobs'
import { dashboard } from '../../../support/admin/fixtures/dashboard'
import { meta } from '../../../support/admin/fixtures/meta'
import { mockApi } from '../../../support/admin/mockApi'
import { LIST, crawl, openJob, openJobs } from './jobsHelpers'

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
