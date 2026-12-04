// J2 からの DLG-5(リース切れ版)と、ソース削除ジョブの「削除を再実行」の E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
  type MockResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobAccepted, jobDetails, releaseLockResponses } from '../../../support/admin/fixtures/jobs'
import { sourceDetails } from '../../../support/admin/fixtures/sources'
import type { ApiRouteKey } from '../../../support/admin/mockApi'
import {
  SOURCE_KEY,
  actions,
  crawl,
  dialog,
  headerAction,
  jobDetailKey,
  openJob,
  snackbar,
} from './jobsHelpers'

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
