// J2: 操作の実行直前に最新の状態を確かめる E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。開いてから状態が変わっていたら、送らないことを確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  jsonResponse,
  networkErrorResponse,
  type MockResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobAccepted, jobDetails } from '../../../support/admin/fixtures/jobs'
import { sourceDetails } from '../../../support/admin/fixtures/sources'
import type { JobDetailResponse } from '@/admin/api'
import { mockApi, type ApiRouteKey } from '../../../support/admin/mockApi'
import {
  SOURCE_KEY,
  actions,
  crawl,
  dialog,
  headerAction,
  jobDetailKey,
  openJob,
  withId,
} from './jobsHelpers'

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
