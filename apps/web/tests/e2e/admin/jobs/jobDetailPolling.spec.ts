// J2 のポーリングの E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。Playwright の時計で確かめる(FARC-U-8)。
import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobDetails } from '../../../support/admin/fixtures/jobs'
import {
  actions,
  crawl,
  dialog,
  headerAction,
  jobDetailKey,
  openJob,
  snackbar,
} from './jobsHelpers'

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
