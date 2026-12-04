// dev サーバーが Admin View(/admin/)を配信し、SPA が描画されることの確認。シェル・ルーティングの E2E は admin/shell/shell.spec.ts。
// 基盤そのもの(タイムゾーン・未モックの /api/ の検出)の確認は infrastructure/smoke.spec.ts。
import { jsonResponse } from '../../../support/admin/apiErrors'
import { dashboard } from '../../../support/admin/fixtures/dashboard'
import { meta } from '../../../support/admin/fixtures/meta'
import { mockApi } from '../../../support/admin/mockApi'
import { expect, test } from '../../../support/shared/e2eTest'

test('dev サーバーが /admin/ を配信し、SPA(シェルとダッシュボードの見出し)が描画される', async ({
  page,
}) => {
  // シェルは GET /meta(EP-14)を取る。未モックの /api/ は失敗になるので、モックする。
  await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /dashboard': jsonResponse(dashboard.allNormal()),
  })

  await page.goto('./')

  await expect(page).toHaveTitle('ダッシュボード - Loreley 管理')
  await expect(page.getByRole('navigation', { name: 'メインメニュー' })).toBeVisible()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('ダッシュボード')
})
