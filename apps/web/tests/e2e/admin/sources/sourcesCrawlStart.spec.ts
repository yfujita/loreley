// DLG-1(クロール起動)の E2E(API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。管理操作の安全性(確認・拒否・結果不明で再試行を出さない)・操作後の再取得を、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { existingJob, jobAccepted, jobDetail } from '../../../support/admin/fixtures/jobs'
import { CRAWL_JOBS, crawlButton, dialog, openSources, snackbar } from './sourcesHelpers'

/** 起動オプションの確認チェックまで含めて、強制削除モードで起動する手前まで進める。 */
async function chooseForceDelete(page: Page) {
  const dlg = dialog(page, 'dlg-crawl-start')
  await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()
  await dlg
    .getByRole('checkbox', { name: '割合ルールを無視して削除されることを理解しました' })
    .check()
}

test.describe('DLG-1 クロール起動', () => {
  test('受付(202): 全項目 false を明示して送り、閉じて、スナックバー(ジョブ ID・ジョブを表示)。一覧を再取得する', async ({
    page,
  }) => {
    const api = await openSources(page, {
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl(), 202),
      // 「ジョブを表示」で移る先(J2)
      [`GET /jobs/${jobAccepted.crawl().job_id}`]: jsonResponse(
        jobDetail({ job_id: jobAccepted.crawl().job_id, status: 'queued', registration: null }),
      ),
    })

    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await expect(dlg).toBeVisible()
    await expect(dlg.getByRole('heading', { name: 'クロールを起動' })).toBeVisible()
    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText(
      'クロールを受け付けました(ジョブ ID: job-20261122T020000Z-cccc0003)',
    )
    expect(
      api.requests.find((r) => r.path === '/sources/demo-handbook/crawl-jobs')?.bodyJson,
    ).toEqual({
      force_delete: false,
      rewrite_mode: false,
      resume_if_available: false,
    })
    await expect.poll(() => api.callCount('GET /sources')).toBe(2)
    // 二重送信しない
    expect(api.callCount(CRAWL_JOBS)).toBe(1)
    await snackbar(page).getByRole('button', { name: 'ジョブを表示' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\/job-20261122T020000Z-cccc0003$/)
  })

  test('強制削除モード: 確認するまで実行できない(理由を出す)。送る本文は force_delete=true', async ({
    page,
  }) => {
    const api = await openSources(page, {
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl({ force_delete: true }), 202),
    })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()
    const execute = dlg.getByRole('button', { name: '強制削除モードで起動' })
    await expect(execute).toBeDisabled()
    await expect(dlg.getByText('確認にチェックすると起動できます。')).toBeVisible()
    await expect(execute).toHaveAccessibleDescription('確認にチェックすると起動できます。')

    await dlg
      .getByRole('checkbox', { name: '割合ルールを無視して削除されることを理解しました' })
      .check()
    await execute.click()

    await expect(dlg).toBeHidden()
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: true,
      rewrite_mode: false,
      resume_if_available: false,
    })
  })

  test('再書き込みモード(AF-3): 確認するまで実行できない(理由を出す)。送る本文は rewrite_mode=true だけ(強制削除は false のまま)', async ({
    page,
  }) => {
    const api = await openSources(page, {
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl({ rewrite_mode: true }), 202),
    })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('checkbox', { name: /再書き込みモード/ }).check()
    const execute = dlg.getByRole('button', { name: '再書き込みモードで起動' })
    await expect(execute).toBeDisabled()
    await expect(execute).toHaveAccessibleDescription('確認にチェックすると起動できます。')

    await dlg.getByRole('checkbox', { name: '上記を確認しました' }).check()
    await execute.click()

    await expect(dlg).toBeHidden()
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: true,
      resume_if_available: false,
    })
  })

  test('途中から再開: 既定はオフ。オンにしても水準・ボタンは変わらず、確認なしで実行できる。送る本文は resume_if_available=true', async ({
    page,
  }) => {
    const api = await openSources(page, {
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl({ resume_if_available: true }), 202),
    })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    const resume = dlg.getByRole('checkbox', { name: /中断したクロールがあれば途中から再開する/ })
    await expect(resume).not.toBeChecked()

    await resume.check()

    await expect(dlg.getByTestId('crawl-option-resume').getByRole('checkbox')).toHaveCount(1)
    await expect(dlg.locator('.confirm-dialog--warning')).toHaveCount(0)
    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg).toBeHidden()
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: false,
      resume_if_available: true,
    })
  })

  test('途中から再開を指定して 409 lock_held: 指定が反映されていない旨に含める', async ({
    page,
  }) => {
    await openSources(page, { [CRAWL_JOBS]: lockRefusals.heldCrawl() })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('checkbox', { name: /中断したクロールがあれば途中から再開する/ }).check()

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText(
      '指定した途中からの再開は反映されていません。',
    )
  })

  test('409 lock_held: 開いたまま、error のアラート(フォーカスが移る)。指定が反映されていない旨・既存ジョブ・「閉じる」', async ({
    page,
  }) => {
    await openSources(page, {
      [CRAWL_JOBS]: lockRefusals.heldCrawl(),
      // 「ジョブを表示」で移る先(J2)
      [`GET /jobs/${existingJob().job_id}`]: jsonResponse(
        jobDetail({ job_id: existingJob().job_id, status: 'running' }),
      ),
    })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await chooseForceDelete(page)

    await dlg.getByRole('button', { name: '強制削除モードで起動' }).click()

    const alert = dlg.getByRole('alert')
    await expect(alert).toContainText('起動できませんでした: 別のジョブが実行中です')
    await expect(alert).toContainText('指定した強制削除モードは反映されていません。')
    await expect(alert).toContainText('job-20261122T010000Z-bbbb0002')
    await expect(alert).toBeFocused()
    await expect(dlg.getByRole('button', { name: '強制削除モードで起動' })).toHaveCount(0)
    await expect(snackbar(page)).toHaveCount(0)

    await alert.getByRole('link', { name: 'ジョブを表示' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\/job-20261122T010000Z-bbbb0002$/)
  })

  test('375px の 409 lock_held: 既存ジョブの値が読める幅で表示される(1 文字ずつ縦に並ばない)', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openSources(page, { [CRAWL_JOBS]: lockRefusals.heldCrawl() })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    const jobId = dlg.getByRole('alert').getByText('job-20261122T010000Z-bbbb0002')
    await expect(jobId).toBeVisible()
    const box = await jobId.boundingBox()
    expect(box?.width).toBeGreaterThanOrEqual(150)
  })

  test('メンテナンス中: error。次の行動なし。「閉じる」で戻る', async ({ page }) => {
    await openSources(page, { [CRAWL_JOBS]: apiErrorResponse(409, 'maintenance_enabled') })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText('起動できませんでした: メンテナンス中です')
    await expect(dlg.getByRole('alert').getByRole('link')).toHaveCount(0)
    await dlg.getByRole('button', { name: '閉じる' }).click()
    await expect(dlg).toBeHidden()
  })

  // `lock_state` と `existing_job` の組み合わせごとの拒否(AF-6。fixtures の lockRefusals)。理由を断定せず、次の行動へ導く
  for (const [name, response, title, linkName, extra] of [
    [
      'held_crawl・実行待ち',
      lockRefusals.heldCrawlQueued(),
      '別のジョブが実行中です',
      'ジョブを表示',
      '期限なし(実行待ち)',
    ],
    [
      'lease_expired・リース期限が読めない(番兵)',
      lockRefusals.leaseExpiredSentinel(),
      '止まったジョブのロックが残っています',
      'ジョブ詳細でロックを解放',
      '期限切れ',
    ],
    [
      'just_acquired(取得直後)',
      lockRefusals.justAcquired(),
      'ロックを取得した直後です',
      'データソースの詳細を確認',
      null,
    ],
    [
      'unknown(状態を読めない)',
      lockRefusals.unknown(),
      'ロックの状態を確認できません',
      'ロック状態を確認',
      null,
    ],
    [
      'orphan(孤児ロック)',
      lockRefusals.orphan(),
      '動いているジョブのないロックが残っています',
      'ロック状態を確認',
      null,
    ],
    [
      'existing_job の status が未知の値',
      lockRefusals.existingJobUnknownStatus(),
      '別のジョブが実行中です',
      'ロック状態を確認',
      '状態を確認できません',
    ],
  ] as const) {
    test(`409 lock_held(${name}): 開いたまま、理由に合う次の行動(${linkName})だけを出す。送るのは 1 回`, async ({
      page,
    }) => {
      const api = await openSources(page, { [CRAWL_JOBS]: response })
      await crawlButton(page).click()
      const dlg = dialog(page, 'dlg-crawl-start')

      await dlg.getByRole('button', { name: 'クロールを起動' }).click()

      const alert = dlg.getByRole('alert')
      await expect(alert).toContainText(`起動できませんでした: ${title}`)
      if (extra !== null) await expect(alert).toContainText(extra)
      await expect(alert.getByRole('link')).toHaveText([linkName])
      await expect(dlg).toBeVisible()
      expect(api.callCount(CRAWL_JOBS)).toBe(1)
    })
  }

  test('削除中(409 source_deleting。AF-6 の 3 つ目の拒否理由): error。次の行動なし。「閉じる」で戻る', async ({
    page,
  }) => {
    const api = await openSources(page, { [CRAWL_JOBS]: apiErrorResponse(409, 'source_deleting') })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText('このデータソースは削除中です')
    await expect(dlg.getByRole('alert').getByRole('link')).toHaveCount(0)
    expect(api.callCount(CRAWL_JOBS)).toBe(1)
    await dlg.getByRole('button', { name: '閉じる' }).click()
    await expect(dlg).toBeHidden()
  })

  test('リース切れのロック(warning): 「ジョブ詳細でロックを解放」へ導く', async ({ page }) => {
    await openSources(page, { [CRAWL_JOBS]: lockRefusals.leaseExpired() })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText('止まったジョブのロックが残っています')
    await expect(dlg.getByRole('alert')).toContainText('成功扱いにはなっていません')
    await expect(dlg.getByRole('link', { name: 'ジョブ詳細でロックを解放' })).toBeVisible()
  })

  for (const [name, response] of [
    ['Nginx の HTML の 502', nginxHtmlResponse(502)],
    ['Nginx の HTML の 504', nginxHtmlResponse(504)],
    ['通信断', networkErrorResponse()],
  ] as const) {
    test(`結果不明(${name}): 再試行を出さず、状態を確認する導線を出す。もう一度は送らない`, async ({
      page,
    }) => {
      const api = await openSources(page, { [CRAWL_JOBS]: response })
      await crawlButton(page).click()
      const dlg = dialog(page, 'dlg-crawl-start')

      await dlg.getByRole('button', { name: 'クロールを起動' }).click()

      await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
      await expect(dlg.getByRole('link', { name: 'ジョブ一覧で確認' })).toBeVisible()
      await expect(dlg.getByRole('button', { name: 'クロールを起動' })).toHaveCount(0)
      await expect(dlg.getByRole('button', { name: '再試行' })).toHaveCount(0)
      expect(api.callCount(CRAWL_JOBS)).toBe(1)
    })
  }
})
