// J2 から X1 への遷移(登録結果のリンク)の E2E(API はモック。documents 1〜11 章・E 5.5・5.6)。
import { jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobDetail } from '../../../support/admin/fixtures/jobs'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceList } from '../../../support/admin/fixtures/sources'
import { mockApi } from '../../../support/admin/mockApi'
import { DOCS, byTab, lastQuery, tab } from './documentsHelpers'

test.describe('J2 から X1 への遷移(登録結果のリンク。jobs 2 章・documents 2 章)', () => {
  const JOB = 'GET /jobs/job-1'

  for (const [label, tabId, apiTab, tabName] of [
    ['スキップ', 'skipped', 'skipped', /^スキップ/],
    ['原本サイズ超過', 'oversize', 'oversize', /^原本サイズ超過/],
    ['エラー(抽出失敗)', 'extract-failed', 'extract_failed', /^抽出失敗/],
  ] as const) {
    test(`登録結果の「${label}」の件数 → 文書の確認(tab=${tabId})。そのタブが選ばれ、API に ${apiTab} で要求する`, async ({
      page,
    }) => {
      const api = await mockApi(page, {
        'GET /meta': jsonResponse(meta.noDashboards()),
        'GET /sources': jsonResponse(sourceList.normal()),
        [JOB]: jsonResponse(jobDetail({ job_id: 'job-1', source_id: 'demo-handbook' })),
        [DOCS]: byTab(),
      })
      await page.goto('jobs/job-1')

      await page.getByTestId('j2-registration').locator(`a[href$="tab=${tabId}"]`).click()

      // スキップは既定のタブなので、URL の正規化で tab が外れる
      await expect(page).toHaveURL(
        tabId === 'skipped'
          ? /\/admin\/documents\?source=demo-handbook$/
          : new RegExp(`/admin/documents\\?source=demo-handbook&tab=${tabId}$`),
      )
      await expect(tab(page, tabName)).toHaveAttribute('aria-selected', 'true')
      await expect.poll(() => lastQuery(api)).toMatchObject({ tab: apiTab })
    })
  }

  test('登録結果の「文書の確認」リンク(タブ指定なし)は、スキップのタブを開く', async ({ page }) => {
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      'GET /sources': jsonResponse(sourceList.normal()),
      [JOB]: jsonResponse(jobDetail({ job_id: 'job-1', source_id: 'demo-handbook' })),
      [DOCS]: byTab(),
    })
    await page.goto('jobs/job-1')

    await page.getByRole('link', { name: /文書の確認\)$/ }).click()
    await expect(page).toHaveURL(/\/admin\/documents\?source=demo-handbook$/)
    await expect(tab(page, /^スキップ/)).toHaveAttribute('aria-selected', 'true')
  })
})
