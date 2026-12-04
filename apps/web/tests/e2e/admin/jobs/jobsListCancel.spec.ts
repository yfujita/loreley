// J1 の行からの DLG-3(取消)の E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。管理操作の安全性(確認・拒否・結果不明で再試行を出さない)・ダイアログのフォーカスを確かめる。
import {
  apiErrorResponse,
  jsonResponse,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { cancelJobResponses, jobList, jobListItem } from '../../../support/admin/fixtures/jobs'
import { CANCEL_JOB_3, LIST, cancelButton, dialog, openJobs, snackbar } from './jobsHelpers'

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
