// J2 の見出しからの DLG-3(取消)・DLG-4(再実行)の E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。管理操作の安全性(確認・拒否・結果不明で再試行を出さない)・ダイアログのフォーカスを確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { existingJob, jobAccepted, jobDetails } from '../../../support/admin/fixtures/jobs'
import type { ApiRouteKey, MockApiTable } from '../../../support/admin/mockApi'
import {
  actions,
  crawl,
  dialog,
  headerAction,
  jobDetailKey,
  openJob,
  snackbar,
  withId,
} from './jobsHelpers'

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
    await expect(dlg).toContainText(
      '最初から実行します。中断したクロールの途中の状態は破棄されます。途中から再開するには、データソースの「クロール起動」を使ってください。',
    )
    // 実行ボタンは、指定がなくても「同じ指定で再実行」(jobs 2.10)
    await dlg.getByRole('button', { name: '同じ指定で再実行', exact: true }).click()

    await expect(page).toHaveURL(new RegExp(`/admin/jobs/${NEW_JOB}$`))
    await expect(page.getByRole('heading', { level: 1 })).toContainText(NEW_JOB)
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: false,
      resume_if_available: false,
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
      resume_if_available: false,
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
      resume_if_available: false,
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
        resume_if_available: false,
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
