// X1 文書の確認の E2E(API はモック。documents 1〜11 章・E 5.5・5.6)。データソースの選択と、404 でタブと件数を残さないことを確かめる。
import type { Page } from '@playwright/test'

import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { documents } from '../../../support/admin/fixtures/documents'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceListItem, sourceListOf, sourceList } from '../../../support/admin/fixtures/sources'
import { mockApi } from '../../../support/admin/mockApi'
import {
  DOCS,
  byTab,
  documentRequests,
  openDocuments,
  queryOf,
  sourceSelect,
  tab,
} from './documentsHelpers'

/** セレクトを開く操作の対象(入力そのものは、見た目の枠に覆われていてクリックできない) */
const sourceField = (page: Page) => page.locator('.filter-bar .v-field')

test.describe('X1: データソースの選択(documents 2 章)', () => {
  test('選択肢に登録済みのデータソース。変更すると、タブは保ったまま 1 ページ目に戻って再取得し、URL を更新する', async ({
    page,
  }) => {
    const api = await openDocuments(
      page,
      {
        'GET /sources/demo-wiki/documents': byTab({
          oversize: jsonResponse(documents.oversize()),
        }),
      },
      { path: 'documents?source=demo-handbook&tab=oversize&page=2&size=50' },
    )
    await expect(sourceSelect(page)).toHaveValue('demo-handbook')

    await sourceField(page).click()
    await expect(page.getByRole('option')).toHaveText(['demo-handbook', 'demo-wiki'])
    await page.getByRole('option', { name: 'demo-wiki', exact: true }).click()

    await expect
      .poll(() => queryOf(page))
      .toEqual({
        source: 'demo-wiki',
        tab: 'oversize',
        size: '50',
      })
    await expect(tab(page, /^原本サイズ超過/)).toHaveAttribute('aria-selected', 'true')
    expect(api.requests.some((r) => r.path === '/sources/demo-wiki/documents')).toBe(true)
    await expect(page.getByTestId('x1-table-oversize').locator('caption')).toContainText(
      'demo-wiki',
    )
  })

  test('削除中のデータソースは「(削除中)」を添え、選べない', async ({ page }) => {
    await openDocuments(page, {
      'GET /sources': jsonResponse(
        sourceListOf([
          sourceListItem({ source_id: 'demo-handbook' }),
          sourceListItem({ source_id: 'demo-old', status: 'deleting' }),
        ]),
      ),
    })

    await sourceField(page).click()
    const deleting = page.getByRole('option', { name: 'demo-old(削除中)' })
    await expect(deleting).toBeVisible()
    await expect(deleting).toHaveClass(/v-list-item--disabled/)
    await deleting.click({ force: true })
    await expect(page).toHaveURL(/source=demo-handbook/)
  })

  test('未選択(ナビから開く・登録 2 件以上): 「データソースを選んでください」+選択肢のリスト(識別子のリンク+登録文書数)。選ぶと表示する', async ({
    page,
  }) => {
    const api = await openDocuments(page, {}, { path: 'documents', waitForPanel: false })

    const state = page.getByTestId('x1-state-no-source')
    await expect(state).toContainText('データソースを選んでください')
    const list = state.getByRole('list', { name: 'データソースの選択' })
    await expect(list.getByRole('listitem')).toHaveCount(2)
    await expect(list.getByRole('listitem').first()).toContainText('1,284 件')
    await expect(page.getByRole('tab')).toHaveCount(0)
    expect(documentRequests(api)).toHaveLength(0)

    await list.getByRole('link', { name: 'demo-handbook' }).click()
    await expect(page).toHaveURL(/\/admin\/documents\?source=demo-handbook$/)
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
  })

  test('未選択でも、セレクトから選べる', async ({ page }) => {
    await openDocuments(
      page,
      { 'GET /sources/demo-wiki/documents': byTab() },
      { path: 'documents', waitForPanel: false },
    )

    await sourceField(page).click()
    await page.getByRole('option', { name: 'demo-wiki', exact: true }).click()
    await expect(page).toHaveURL(/source=demo-wiki/)
  })

  test('登録が 1 件だけ: そのデータソースを自動で選ぶ(履歴を積まない。戻るで文書の確認の前の画面に戻る)', async ({
    page,
  }) => {
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      'GET /sources': jsonResponse(sourceListOf([sourceListItem({ source_id: 'demo-handbook' })])),
      [DOCS]: byTab(),
    })
    await page.goto('sources')
    await page.getByRole('link', { name: '文書の確認' }).click()

    await expect(page).toHaveURL(/\/admin\/documents\?source=demo-handbook$/)
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
    await page.goBack()
    await expect(page).toHaveURL(/\/admin\/sources$/)
  })

  test('登録が 0 件: 「データソースがまだ登録されていません」+「データソースを登録」(S3 へ)', async ({
    page,
  }) => {
    await openDocuments(
      page,
      { 'GET /sources': jsonResponse(sourceList.empty()) },
      {
        path: 'documents',
        waitForPanel: false,
      },
    )

    const state = page.getByTestId('x1-state-no-sources')
    await expect(state).toContainText('データソースがまだ登録されていません')
    await state.getByRole('link', { name: 'データソースを登録' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/new$/)
  })

  test('データソース一覧の取得に失敗(未選択): エラーブロック+再試行', async ({ page }) => {
    let failing = true
    await openDocuments(
      page,
      {
        'GET /sources': () =>
          failing
            ? apiErrorResponse(503, 'unavailable', { retryable: true })
            : jsonResponse(sourceList.normal()),
      },
      { path: 'documents', waitForPanel: false },
    )

    const error = page.getByTestId('x1-state-error')
    await expect(error).toContainText('データソースを取得できません')
    failing = false
    await error.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('x1-state-no-source')).toBeVisible()
  })

  test('データソース一覧の取得に失敗(選択済み): 一覧は出し、選択中の値を選択肢に残す', async ({
    page,
  }) => {
    await openDocuments(page, {
      'GET /sources': apiErrorResponse(503, 'unavailable', { retryable: true }),
    })

    await expect(sourceSelect(page)).toHaveValue('demo-handbook')
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
  })
})

test.describe('X1: 見つかりません(0013 4 章・FMOD-U-9)', () => {
  test('存在しないデータソース(404 source_config_not_found): 「データソースが見つかりません」。タブ・登録文書数を出さず、セレクトで選び直せる', async ({
    page,
  }) => {
    await openDocuments(
      page,
      {
        'GET /sources/ghost/documents': apiErrorResponse(404, 'source_config_not_found'),
      },
      { path: 'documents?source=ghost', waitForPanel: false },
    )

    await expect(page.getByTestId('x1-state-notfound')).toContainText(
      'データソースが見つかりません',
    )
    await expect(page.getByRole('tab')).toHaveCount(0)
    await expect(page.getByRole('tablist')).toHaveCount(0)
    await expect(page.getByTestId('x1-card')).not.toContainText('登録文書数')
    await sourceField(page).click()
    await page.getByRole('option', { name: 'demo-handbook', exact: true }).click()
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
  })

  test('一度表示できたあと、再取得が 404 になったら、前回のタブ・件数・表を残さない(S2・J2 と同じ)', async ({
    page,
  }) => {
    let gone = false
    await openDocuments(page, {
      [DOCS]: (request) =>
        gone ? apiErrorResponse(404, 'source_config_not_found') : byTab()(request),
    })
    await expect(tab(page, /^スキップ/)).toContainText('2')

    gone = true
    await page.getByRole('button', { name: '更新' }).click()

    await expect(page.getByTestId('x1-state-notfound')).toBeVisible()
    await expect(page.getByRole('tab')).toHaveCount(0)
    await expect(page.getByTestId('x1-table-skipped')).toHaveCount(0)
    await expect(page.getByTestId('x1-card')).not.toContainText('登録文書数')
    await expect(page.getByTestId('x1-card')).not.toContainText('データソースの詳細')
  })

  test('source が `.`・`..`(パス値として不正): 取得せず「見つかりません」。別の EP を呼ばない', async ({
    page,
  }) => {
    for (const source of ['..', '.']) {
      const api = await openDocuments(
        page,
        {},
        { path: `documents?source=${source}`, waitForPanel: false },
      )

      await expect(page.getByTestId('x1-state-notfound')).toBeVisible()
      expect(documentRequests(api)).toHaveLength(0)
      expect(api.requests.map((r) => r.path)).not.toContain('/sources/documents')
    }
  })
})
