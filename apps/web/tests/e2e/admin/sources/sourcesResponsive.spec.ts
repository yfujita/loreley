// stale・レスポンシブの E2E(API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。実ブラウザで確かめる。
import { apiErrorResponse, jsonResponse, lockRefusals } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobAccepted } from '../../../support/admin/fixtures/jobs'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceDetails, sourceList, sourceListOf } from '../../../support/admin/fixtures/sources'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import { mockApi } from '../../../support/admin/mockApi'
import { CRAWL_JOBS, DETAIL, crawlButton, dialog, openDetail } from './sourcesHelpers'

test.describe('stale・レスポンシブ(実ブラウザ)', () => {
  test('S2 の stale(操作後の再取得の失敗): 警告のアラートを出し、前回のデータと操作は残す', async ({
    page,
  }) => {
    await openDetail(page, {
      [DETAIL]: [jsonResponse(sourceDetails.normal()), apiErrorResponse(500, 'internal_error')],
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl(), 202),
    })
    await page.getByRole('button', { name: 'クロール起動' }).click()
    await dialog(page, 'dlg-crawl-start').getByRole('button', { name: 'クロールを起動' }).click()

    await expect(page.getByTestId('s2-state-stale')).toContainText(
      '最新の状態を取得できませんでした',
    )
    await expect(page.getByTestId('s2-lock-card')).toBeVisible()
    await expect(page.getByRole('button', { name: 'クロール起動' })).toBeEnabled()
  })

  // ページ全体の横スクロール(S1・S2。5 幅)。ダイアログ(両方のオプション+拒否のアラート。最も背が高く幅も要る)は、
  // 最も狭い 375px と基準の 1280px だけで開く。
  for (const width of [375, 768, 840, 1024, 1280]) {
    test(`幅 ${width}px: S1・S2${width === 375 || width === 1280 ? '・ダイアログ' : ''}でページ全体の横スクロールがない`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 800 })
      await mockApi(page, {
        'GET /meta': jsonResponse(meta.noDashboards()),
        'GET /sources': jsonResponse(
          sourceListOf([...sourceList.normal().items, ...sourceList.deleting().items]),
        ),
        [DETAIL]: jsonResponse(sourceDetails.withPatterns()),
        [CRAWL_JOBS]: lockRefusals.heldCrawl(),
      })
      await page.goto('sources')
      await expect(page.getByTestId('s1-sources-table')).toBeVisible()
      await expectNoHorizontalOverflow(page, 'S1')

      if (width === 375 || width === 1280) {
        await crawlButton(page).first().click()
        const dlg = dialog(page, 'dlg-crawl-start')
        await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()
        await dlg.getByRole('checkbox', { name: /再書き込みモード/ }).check()
        await dlg
          .getByRole('checkbox', { name: '割合ルールを無視して削除されることを理解しました' })
          .check()
        await dlg.getByRole('checkbox', { name: '上記を確認しました' }).check()
        await dlg.getByRole('button', { name: '強制削除・再書き込みモードで起動' }).click()
        await expect(dlg.getByRole('alert')).toBeVisible()
        await expectNoHorizontalOverflow(page, 'S1 のダイアログ')
        const box = await dlg.locator('.confirm-dialog').boundingBox()
        expect((box?.x ?? -1) >= 0 && (box?.x ?? 0) + (box?.width ?? 0) <= width).toBe(true)
        await dlg.getByRole('button', { name: '閉じる' }).click()
      }

      await page.goto('sources/demo-handbook')
      await expect(page.getByTestId('s2-lock-card')).toBeVisible()
      await expectNoHorizontalOverflow(page, 'S2')
    })
  }
})
