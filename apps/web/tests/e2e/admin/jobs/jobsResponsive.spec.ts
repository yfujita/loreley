// J2・ダイアログのレスポンシブの E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。実ブラウザで確かめる。
import { apiErrorResponse, jsonResponse, lockRefusals } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import {
  deletion as deletionOf,
  jobDetails,
  jobList,
  jobListItem,
} from '../../../support/admin/fixtures/jobs'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceList } from '../../../support/admin/fixtures/sources'
import type { JobDetailResponse } from '@/admin/api'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import { mockApi } from '../../../support/admin/mockApi'
import {
  CANCEL_JOB_3,
  LIST,
  cancelButton,
  crawl,
  dialog,
  headerAction,
  jobDetailKey,
} from './jobsHelpers'

test.describe('J2・ダイアログのレスポンシブ(実ブラウザ)', () => {
  const LONG = (): JobDetailResponse =>
    crawl('job-wide', {
      ...jobDetails.failedRerunnable(),
      force_delete: true,
      rewrite_mode: true,
      failure_detail: 'root: /very/long/path/'.padEnd(200, 'x'),
      warnings: [
        {
          code: 'invalid_external_id',
          count: 3,
          examples: [{ reason: 'bad', external_id: 'dummy/'.padEnd(120, 'y') }],
        },
        { code: 'page_limit_reached', max_pages: 100000 },
      ],
      deletion: deletionOf({ confirmation: 'unconfirmed' }),
    })

  for (const width of [375, 768, 840, 1024, 1280]) {
    test(`幅 ${width}px: J1・J2${width === 375 || width === 1280 ? '・DLG-3・DLG-4' : ''}でページ全体の横スクロールがない`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 800 })
      await mockApi(page, {
        'GET /meta': jsonResponse(meta.noDashboards()),
        'GET /sources': jsonResponse(sourceList.normal()),
        [LIST]: jsonResponse({
          ...jobList.normal(),
          items: [
            ...jobList.normal().items,
            ...jobList.stalled().items,
            jobListItem({
              job_id: 'job-with-a-very-long-identifier-for-wrapping-0123456789',
              force_delete: true,
              rewrite_mode: true,
            }),
          ],
          total: 7,
        }),
        [jobDetailKey('job-wide')]: jsonResponse(LONG()),
        'POST /sources/demo-handbook/crawl-jobs': lockRefusals.heldCrawl(),
        [CANCEL_JOB_3]: apiErrorResponse(409, 'job_not_cancellable'),
      })
      await page.goto('jobs')
      await expect(page.getByTestId('j1-jobs-table')).toBeVisible()
      await expectNoHorizontalOverflow(page, 'J1')

      if (width === 375 || width === 1280) {
        await cancelButton(page, 'job-3').click()
        const cancelDlg = dialog(page, 'dlg-job-cancel')
        await cancelDlg.getByRole('button', { name: '取消を要求' }).click()
        await expect(cancelDlg.getByRole('alert')).toBeVisible()
        await expectNoHorizontalOverflow(page, 'DLG-3')
        await cancelDlg.getByRole('button', { name: '閉じる' }).click()
      }

      await page.goto('jobs/job-wide')
      await expect(page.getByTestId('j2-summary')).toBeVisible()
      await expectNoHorizontalOverflow(page, 'J2')

      if (width === 375 || width === 1280) {
        await headerAction(page, '再実行').click()
        const dlg = dialog(page, 'dlg-job-rerun')
        await dlg
          .getByRole('checkbox', { name: '引き継がれる指定とその影響を確認しました' })
          .check()
        await dlg.getByRole('button', { name: '同じ指定で再実行' }).click()
        await expect(dlg.getByRole('alert')).toBeVisible()
        await expectNoHorizontalOverflow(page, 'DLG-4')
        const box = await dlg.locator('.confirm-dialog').boundingBox()
        expect((box?.x ?? -1) >= 0 && (box?.x ?? 0) + (box?.width ?? 0) <= width).toBe(true)
        await expect(dlg.getByRole('button', { name: '閉じる' })).toBeInViewport()
      }
    })
  }
})
