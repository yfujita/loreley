// DLG-2(データソースの削除)と削除の再実行の E2E(API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。管理操作の安全性(確認・拒否・結果不明で再試行を出さない)・操作後の再取得を、実ブラウザで確かめる。
import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  nginxHtmlResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobAccepted } from '../../../support/admin/fixtures/jobs'
import { sourceDetails, sourceList } from '../../../support/admin/fixtures/sources'
import {
  DELETE_JOBS,
  DETAIL,
  dialog,
  openDetail,
  openSources,
  rowMenuButton,
  snackbar,
} from './sourcesHelpers'

test.describe('DLG-2 データソースの削除と削除の再実行', () => {
  test('一致するまで削除できない。一致すると danger のボタンが有効になり、202 で閉じる。本文は送らない', async ({
    page,
  }) => {
    const api = await openSources(page, {
      [DELETE_JOBS]: jsonResponse(jobAccepted.sourceDelete(), 202),
    })
    await rowMenuButton(page).click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')

    await expect(
      dlg.getByRole('heading', { name: 'データソース「demo-handbook」を削除' }),
    ).toBeVisible()
    await expect(dlg).toContainText('索引済みの文書(1,284 件)が検索から消えます。')
    const execute = dlg.getByRole('button', { name: 'データソースを削除' })
    await expect(execute).toBeDisabled()
    await expect(execute).toHaveAccessibleDescription('識別子を入力すると削除できます。')

    await dlg.getByRole('textbox').fill('demo-handbool')
    await expect(dlg.getByText('識別子が一致しません')).toBeVisible()
    await expect(execute).toBeDisabled()
    await dlg.getByRole('textbox').fill(' demo-handbook ')
    await expect(dlg.getByText('識別子が一致しました')).toBeVisible()
    await expect(execute).toBeEnabled()
    await execute.click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText(
      'データソース「demo-handbook」の削除を受け付けました。',
    )
    const request = api.requests.find((r) => r.path.endsWith('/delete-jobs'))
    expect(request?.bodyJson).toBeUndefined()
    // 二重送信しない
    expect(api.callCount(DELETE_JOBS)).toBe(1)
  })

  test('S2 の「⋮」から開いた DLG-2 も、キャンセルで「⋮」のボタンへ戻る', async ({ page }) => {
    await openDetail(page)
    const menuButton = page.getByRole('button', { name: 'demo-handbook のその他の操作' })

    await menuButton.click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')
    await expect(dlg.getByRole('textbox')).toBeFocused()
    await dlg.getByRole('button', { name: 'キャンセル' }).click()

    await expect(dlg).toBeHidden()
    await expect(menuButton).toBeFocused()
  })

  test('S2 の「⋮」のメニューは role=menu・項目は menuitem。キーボード(Enter・↓・Enter)で DLG-2 を開け、キャンセルで「⋮」へ戻る', async ({
    page,
  }) => {
    await openDetail(page)
    const menuButton = page.getByRole('button', { name: 'demo-handbook のその他の操作' })
    await expect(menuButton).toHaveAttribute('aria-haspopup', 'menu')

    await menuButton.focus()
    await page.keyboard.press('Enter')
    // メニューのアクセシブルネームは、ボタンと同じ(対象の識別子を含む)
    const menu = page.getByRole('menu', { name: 'demo-handbook のその他の操作' })
    await expect(menu).toBeVisible()
    await expect(menu.getByRole('menuitem')).toHaveText(['削除…'])
    await expect(page.getByRole('listitem').filter({ hasText: '削除…' })).toHaveCount(0)

    // 開く遷移の途中のキーは取りこぼされることがあるので、項目にフォーカスが着くまで ↓ を押し直す
    const item = menu.getByRole('menuitem', { name: '削除…' })
    await expect
      .poll(async () => {
        if (await item.evaluate((element) => element === document.activeElement)) return 'focused'
        await page.keyboard.press('ArrowDown')
        return 'moving'
      })
      .toBe('focused')
    await page.keyboard.press('Enter')
    const dlg = dialog(page, 'dlg-source-delete')
    await expect(dlg.getByRole('textbox')).toBeFocused()
    await dlg.getByRole('button', { name: 'キャンセル' }).click()
    await expect(dlg).toBeHidden()
    await expect(menuButton).toBeFocused()
  })

  test('409 lock_held(別のジョブ=削除ジョブが保持): 開いたまま、既存ジョブを案内する。送るのは 1 回', async ({
    page,
  }) => {
    const api = await openSources(page, { [DELETE_JOBS]: lockRefusals.heldDelete() })
    await rowMenuButton(page).click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')
    await dlg.getByRole('textbox').fill('demo-handbook')

    await dlg.getByRole('button', { name: 'データソースを削除' }).click()

    await expect(dlg.getByRole('alert')).toContainText(
      '削除を受け付けられませんでした: 別のジョブが実行中です',
    )
    await expect(dlg.getByRole('alert').getByRole('link', { name: 'ジョブを表示' })).toBeVisible()
    await expect(dlg).toBeVisible()
    expect(api.callCount(DELETE_JOBS)).toBe(1)
  })

  test('Enter では、識別子が一致するまで削除しない', async ({ page }) => {
    const api = await openSources(page, {
      [DELETE_JOBS]: jsonResponse(jobAccepted.sourceDelete(), 202),
    })
    await rowMenuButton(page).click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')

    await dlg.getByRole('textbox').fill('demo')
    await page.keyboard.press('Enter')
    await expect(dlg).toBeVisible()
    expect(api.callCount(DELETE_JOBS)).toBe(0)

    await dlg.getByRole('textbox').fill('demo-handbook')
    await page.keyboard.press('Enter')
    await expect(dlg).toBeHidden()
    expect(api.callCount(DELETE_JOBS)).toBe(1)
  })

  test('S2 から削除を受け付けると、S2 を再取得し、ロック状態が「削除ジョブがロックを保持」になる(held_delete)', async ({
    page,
  }) => {
    const api = await openDetail(page, {
      [DETAIL]: [jsonResponse(sourceDetails.normal()), jsonResponse(sourceDetails.deleting())],
      [DELETE_JOBS]: jsonResponse(jobAccepted.sourceDelete(), 202),
    })
    await expect(page.getByTestId('s2-lock-card')).toContainText('ロックはありません')

    await page.getByRole('button', { name: 'demo-handbook のその他の操作' }).click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')
    await dlg.getByRole('textbox').fill('demo-handbook')
    await dlg.getByRole('button', { name: 'データソースを削除' }).click()

    await expect(dlg).toBeHidden()
    await expect(page.getByTestId('s2-lock-card')).toContainText(
      '削除ジョブがロックを保持しています',
    )
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
    // 削除中: 起動・編集・削除を出さない
    await expect(page.getByRole('button', { name: 'クロール起動' })).toHaveCount(0)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('削除中')
  })

  test('メンテナンス中は、削除を受け付けられない旨を内側のアラートに出す', async ({ page }) => {
    await openSources(page, { [DELETE_JOBS]: apiErrorResponse(409, 'maintenance_enabled') })
    await rowMenuButton(page).click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')
    await dlg.getByRole('textbox').fill('demo-handbook')

    await dlg.getByRole('button', { name: 'データソースを削除' }).click()

    await expect(dlg.getByRole('alert')).toContainText(
      '削除を受け付けられませんでした: メンテナンス中です',
    )
    await expect(dlg.getByRole('button', { name: 'データソースを削除' })).toHaveCount(0)
  })

  test('結果不明(504): 削除の再送を出さない', async ({ page }) => {
    const api = await openSources(page, { [DELETE_JOBS]: nginxHtmlResponse(504) })
    await rowMenuButton(page).click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')
    await dlg.getByRole('textbox').fill('demo-handbook')
    await dlg.getByRole('button', { name: 'データソースを削除' }).click()

    await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
    await expect(dlg.getByRole('button', { name: 'データソースを削除' })).toHaveCount(0)
    expect(api.callCount(DELETE_JOBS)).toBe(1)
  })

  test('削除の再実行(S1): 削除ジョブが失敗した行から。要確認・標準で、202 で閉じる', async ({
    page,
  }) => {
    const api = await openSources(page, {
      'GET /sources': jsonResponse(sourceList.deleting()),
      'POST /sources/source-deleting-failed/delete-jobs': jsonResponse(
        jobAccepted.sourceDelete({ source_id: 'source-deleting-failed' }),
        202,
      ),
    })
    await page.getByRole('button', { name: /削除を再実行/ }).click()
    const dlg = dialog(page, 'dlg-source-delete-rerun')

    await expect(
      dlg.getByRole('heading', { name: 'データソースの削除を再実行しますか' }),
    ).toBeVisible()
    await dlg.getByRole('button', { name: '削除を再実行' }).click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText('削除の再実行を受け付けました')
    expect(api.callCount('POST /sources/source-deleting-failed/delete-jobs')).toBe(1)
    // 行に出ている削除ジョブの ID を rerun_of で送る(サーバーが「この削除ジョブの再実行か」を確かめる)
    const sent = api.requests.find((r) => r.method === 'POST')
    expect(sent?.searchParams.get('rerun_of')).toBe('job-del-2')
  })

  test('削除の再実行(S1): 状態が変わっていて 409 のとき、開いたまま理由を出す。「再読み込み」で一覧を取り直す', async ({
    page,
  }) => {
    const api = await openSources(page, {
      'GET /sources': jsonResponse(sourceList.deleting()),
      'POST /sources/source-deleting-failed/delete-jobs': apiErrorResponse(
        409,
        'delete_rerun_not_allowed',
      ),
    })
    await page.getByRole('button', { name: /削除を再実行/ }).click()
    const dlg = dialog(page, 'dlg-source-delete-rerun')
    await dlg.getByRole('button', { name: '削除を再実行' }).click()

    const alert = dlg.getByRole('alert')
    await expect(alert).toContainText('削除を受け付けられませんでした: 状態が変わっています')
    await expect(alert).toContainText('この削除ジョブは再実行できません')
    await expect(alert).toContainText('削除は実行されていません。')
    await expect(dlg.getByRole('button', { name: '削除を再実行' })).toHaveCount(0)
    await expect(dlg.getByRole('button', { name: '再試行' })).toHaveCount(0)
    expect(api.callCount('GET /sources')).toBe(1)

    await alert.getByRole('button', { name: '再読み込み' }).click()

    await expect.poll(() => api.callCount('GET /sources')).toBe(2)
    expect(api.callCount('POST /sources/source-deleting-failed/delete-jobs')).toBe(1)
  })
})
