// クロールの起動(AF-3)と、J2 での完了の確認(AF-8)を実バックエンドで確かめる。S2 の「クロール起動」(DLG-1)から
// 実際の Crawler にジョブを受け付けさせ、J2 で終端の「成功」になるまで見届ける。
// ジョブは数秒で終わり、J2 を開いた時点で「成功」のこともあるため、自動更新(10 秒ごと)を通ったかは保証しない
// (通ったかは、最初に見えた状態を annotations に残して後から確かめられるようにする)。
import { fileSystemSourceBody, POLL_INTERVALS_MS, READ_LAG_TIMEOUT_MS } from '../support/adminApi'
import { createSourceDirectory } from '../support/documentsDir'
import { uniqueSourceId } from '../support/ids'
import { expect, test } from '../support/realBackendTest'
import { CRAWL_TEST_DOCUMENTS } from '../support/seedDocuments'

// J2 の自動更新(10 秒ごと)で終端になるのを、画面で待つ上限。ジョブ自体は実測 3〜4 秒で終わる。
const UI_JOB_FINISH_TIMEOUT_MS = 60_000

test('S2 からクロールを起動すると、J2 で「成功」になり、S2 の直近のジョブも成功になる', async ({
  page,
  adminApi,
  realBackend,
}) => {
  // 画面で終端を待つ(60 秒)ので、通常のテスト(90 秒)より延ばす。
  test.setTimeout(150_000)
  const sourceId = uniqueSourceId('crawl')
  const directory = createSourceDirectory(realBackend.documentsDir, sourceId, CRAWL_TEST_DOCUMENTS)
  await adminApi.registerSource(fileSystemSourceBody(sourceId, directory.containerRoot))
  await expect
    .poll(() => adminApi.fetchSourceStatus(sourceId), {
      timeout: READ_LAG_TIMEOUT_MS,
      intervals: POLL_INTERVALS_MS,
    })
    .toBe(200)

  await page.goto(`sources/${sourceId}`)
  await expect(page.getByTestId('s2-last-job-card')).toContainText('まだクロールしていません')

  const crawlResponse = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      response.url().endsWith(`/api/admin/v1/sources/${sourceId}/crawl-jobs`),
  )
  await page.getByRole('button', { name: 'クロール起動' }).click()
  await page.getByTestId('dlg-crawl-start').getByRole('button', { name: 'クロールを起動' }).click()
  const response = await crawlResponse
  expect(response.status()).toBe(202)
  const jobId = ((await response.json()) as { job_id: string }).job_id

  const snackbar = page.locator('.v-snackbar__wrapper')
  await expect(snackbar).toContainText(`クロールを受け付けました(ジョブ ID: ${jobId})`)
  await snackbar.getByRole('button', { name: 'ジョブを表示' }).click()
  await expect(page).toHaveURL(new RegExp(`/admin/jobs/${jobId}$`))

  // 状態タグの文言を完全一致で確かめる(見出し全体の部分一致では「一部成功」も「成功」として通ってしまう)。
  const j2StatusTag = page.getByRole('heading', { level: 1 }).locator('.status-tag')
  // ジョブは数秒で終わるので、開いた時点の状態は 3 つのどれでもありうる。
  await expect(j2StatusTag).toHaveText(/^(実行待ち|実行中|成功)$/)
  test.info().annotations.push({
    type: 'J2 を開いた時点の状態',
    description: (await j2StatusTag.textContent())?.trim() ?? '',
  })
  await expect(j2StatusTag).toHaveText('成功', { timeout: UI_JOB_FINISH_TIMEOUT_MS })
  await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)

  const job = await adminApi.waitForJobToFinish(jobId)
  expect(job.status).toBe('succeeded')

  // S2 の「直近のジョブ」は、API に反映された後に開き直して確かめる(S2 は自動更新しない)。
  await expect
    .poll(
      async () => {
        const detail = await adminApi.fetchSource(sourceId)
        return [detail.last_crawl?.job_id, detail.last_crawl?.status]
      },
      { timeout: READ_LAG_TIMEOUT_MS, intervals: POLL_INTERVALS_MS },
    )
    .toEqual([jobId, 'succeeded'])
  await page.goto(`sources/${sourceId}`)
  const lastJob = page.getByTestId('s2-last-job-card')
  await expect(lastJob).toContainText(jobId)
  await expect(lastJob.locator('.status-tag')).toHaveText('成功')
  await expect(page.getByRole('heading', { level: 1 }).locator('.status-tag')).toHaveText('成功')
})
