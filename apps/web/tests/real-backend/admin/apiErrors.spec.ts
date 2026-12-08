// 実 API のエラー応答の表示(admin-api 2.3〜2.5)を実バックエンドで確かめる。存在しない ID の 404、登録済みの識別子の
// 409、Crawler の検証で拒否される入力の 400 を、実際の api・Crawler に返させ、画面がそれぞれの表示にすること。
import type { Page, Response } from '@playwright/test'

import type { ErrorResponse } from '@/admin/api'

import { fileSystemSourceBody, POLL_INTERVALS_MS, READ_LAG_TIMEOUT_MS } from '../support/adminApi'
import { uniqueSourceId } from '../support/ids'
import { expect, test } from '../support/realBackendTest'

/** Admin API の `pathname`(`/api/admin/v1/...`)と method が一致する応答を待つ。 */
function waitForAdminApiResponse(page: Page, method: string, path: string): Promise<Response> {
  return page.waitForResponse(
    (response) =>
      response.request().method() === method &&
      new URL(response.url()).pathname === `/api/admin/v1/${path}`,
  )
}

async function readError(response: Response): Promise<ErrorResponse['error']> {
  return ((await response.json()) as ErrorResponse).error
}

/** S3 の必須項目を埋める(取得元のパスは、登録だけでクロールしないので実在しなくてよい)。 */
async function fillSourceForm(
  page: Page,
  values: { sourceId: string; description: string; scheduleCron?: string },
): Promise<void> {
  await page.getByLabel('識別子(source_id)').fill(values.sourceId)
  await page.getByLabel('説明', { exact: true }).fill(values.description)
  await page.getByLabel('取得元のパス').fill(`/data/documents/${values.sourceId}`)
  await page.getByLabel('TTL').fill('30')
  await page.getByLabel('削除の割合しきい値').fill('20')
  await page.getByLabel('最小件数').fill('10')
  if (values.scheduleCron !== undefined) await page.getByLabel('cron 式').fill(values.scheduleCron)
}

test('実 API のエラー応答(404・409・400)が、それぞれの画面の表示になる', async ({
  page,
  adminApi,
}) => {
  await test.step('存在しないジョブ: J2 が 404 job_not_found で「ジョブが見つかりません」', async () => {
    const jobId = `job-${uniqueSourceId('missing')}`
    const responsePromise = waitForAdminApiResponse(page, 'GET', `jobs/${jobId}`)
    await page.goto(`jobs/${jobId}`)

    const response = await responsePromise
    expect(response.status()).toBe(404)
    expect((await readError(response)).code).toBe('job_not_found')
    await expect(page.getByTestId('j2-state-notfound')).toContainText('ジョブが見つかりません')
  })

  await test.step('存在しないデータソース: S2 が 404 source_config_not_found で「データソースが見つかりません」', async () => {
    const sourceId = uniqueSourceId('missing')
    const responsePromise = waitForAdminApiResponse(page, 'GET', `sources/${sourceId}`)
    await page.goto(`sources/${sourceId}`)

    const response = await responsePromise
    expect(response.status()).toBe(404)
    expect((await readError(response)).code).toBe('source_config_not_found')
    await expect(page.getByTestId('s2-state-notfound')).toContainText(
      'データソースが見つかりません',
    )
  })

  await test.step('登録済みの識別子を違う内容で登録: 409 source_already_exists が識別子の項目に出る', async () => {
    // EP-03 は冪等で、同じ ID・同じ内容なら 200 になる。409 にするため、説明だけを変えて送る。
    const sourceId = uniqueSourceId('dup')
    await adminApi.registerSource(
      fileSystemSourceBody(sourceId, `/data/documents/${sourceId}`, {
        description: 'Admin API で先に登録したデータソース',
      }),
    )
    await expect
      .poll(() => adminApi.fetchSourceStatus(sourceId), {
        timeout: READ_LAG_TIMEOUT_MS,
        intervals: POLL_INTERVALS_MS,
      })
      .toBe(200)

    await page.goto('sources/new')
    await fillSourceForm(page, { sourceId, description: '画面から同じ識別子で登録する' })
    const responsePromise = waitForAdminApiResponse(page, 'POST', 'sources')
    await page.getByRole('button', { name: '登録', exact: true }).click()

    const response = await responsePromise
    expect(response.status()).toBe(409)
    expect((await readError(response)).code).toBe('source_already_exists')
    await expect(page.locator('#source-form-source-id-error')).toContainText(
      'この識別子は既に登録されています',
    )
    await expect(page).toHaveURL(/\/admin\/sources\/new$/)
  })

  await test.step('画面の検証は通るが Crawler が拒否する cron: 400 の項目別エラーが cron 式の項目に出る', async () => {
    // 画面は cron の書式を検証しない(Crawler に任せる。E 7.2)。分の 61 は範囲外で、Crawler が format で拒否する。
    const sourceId = uniqueSourceId('invalid')
    await page.goto('sources/new')
    await fillSourceForm(page, {
      sourceId,
      description: '不正な cron で登録する',
      scheduleCron: '61 * * * *',
    })
    const responsePromise = waitForAdminApiResponse(page, 'POST', 'sources')
    await page.getByRole('button', { name: '登録', exact: true }).click()

    const response = await responsePromise
    expect(response.status()).toBe(400)
    const error = await readError(response)
    expect(error.code).toBe('invalid_request')
    expect(error.details?.errors).toEqual([
      expect.objectContaining({ field: 'schedule_cron', reason: 'format' }),
    ])
    await expect(page.locator('#source-form-schedule-cron-error')).toContainText(
      '5 項目の cron 式で入力してください(例: 0 3 * * *)',
    )
    await expect(page.getByLabel('cron 式')).toHaveAttribute('aria-invalid', 'true')
    await expect(page).toHaveURL(/\/admin\/sources\/new$/)
    // 補助的な確認。作られていないことは 400 の応答が示している。反映の遅れがあると 404 は作られた場合も返りうるので、
    // これだけでは保証にならないが、誤って失敗することはないので残す。
    expect(await adminApi.fetchSourceStatus(sourceId)).toBe(404)
  })
})
