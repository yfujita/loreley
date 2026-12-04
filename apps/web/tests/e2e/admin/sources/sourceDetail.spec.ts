// S2 データソース詳細の E2E(API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。
import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobAccepted } from '../../../support/admin/fixtures/jobs'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceDetail, sourceDetails } from '../../../support/admin/fixtures/sources'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import { mockApi } from '../../../support/admin/mockApi'
import { CRAWL_JOBS, DELETE_JOBS, DETAIL, dialog, openDetail, snackbar } from './sourcesHelpers'

test.describe('S2 データソース詳細', () => {
  test('4 つのカード(設定値・ロック状態・直近のジョブ・インデックス)と、見出しの操作(編集・クロール起動・⋮)。各項目の値の組み立ては models の単体テスト', async ({
    page,
  }) => {
    await openDetail(page)

    await expect(page.getByRole('heading', { level: 2 })).toHaveText([
      '設定値',
      'ロック状態',
      '直近のジョブ',
      'インデックス',
    ])
    await expect(page.getByTestId('s2-settings-card')).toContainText('/data/handbook')
    const actions = page.locator('.page-actions')
    await expect(actions.getByRole('button')).toHaveText(['更新', '編集', 'クロール起動', ''])
    await expect(
      page.getByRole('link', { name: 'このデータソースのジョブをすべて表示' }),
    ).toHaveAttribute('href', /\/admin\/jobs\?source=demo-handbook$/)
  })

  test('説明: 改行・空行を保って表示し、HTML として解釈しない。長い連続文字列でもカードの幅を広げない(375px)', async ({
    page,
  }) => {
    const html = '<b>太字ではない</b>\n\n<img src=x onerror="window.__xss = 1">'
    await page.setViewportSize({ width: 375, height: 800 })
    await openDetail(page, {
      [DETAIL]: jsonResponse(
        sourceDetail({ description: `1 行目\n\n3 行目\n${html}\n${'a'.repeat(1000)}` }),
      ),
    })
    const description = page.getByTestId('s2-description')

    await expect(description).toBeVisible()
    // 改行・空行を保つ(`pre-wrap`)。タグは要素にならず、文字のまま
    await expect(description).toHaveCSS('white-space', 'pre-wrap')
    await expect(description).toHaveCSS('overflow-wrap', 'anywhere')
    await expect(description.locator('b, img')).toHaveCount(0)
    await expect(description).toContainText('<b>太字ではない</b>')
    expect(await page.evaluate(() => (window as { __xss?: number }).__xss)).toBeUndefined()
    // 「1 行目」「(空行)」「3 行目」で、描画の高さが 1 行の 3 倍近くある(改行が見える)
    const lineHeight = await description.evaluate((element) =>
      Number.parseFloat(getComputedStyle(element).lineHeight),
    )
    const box = await description.boundingBox()
    expect(box?.height ?? 0).toBeGreaterThan(lineHeight * 3)
    await expectNoHorizontalOverflow(page, 'S2(説明が長い)')
    const card = await page.getByTestId('s2-settings-card').boundingBox()
    expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(
      (card?.x ?? 0) + (card?.width ?? 0),
    )
  })

  test('説明が未設定なら補助色の「未設定」、読めないなら「—」と補足(種別と取得元のパスの間の行)', async ({
    page,
  }) => {
    await openDetail(page)
    const card = page.getByTestId('s2-settings-card')

    await expect(card.locator('dt')).toHaveText([
      '識別子',
      '種別',
      '説明',
      '取得元のパス',
      '追加で対象にするパターン',
      '除外するパターン',
      'シンボリックリンクをたどる',
      '隠しファイルを対象にする',
      '実行周期',
      'TTL',
      '削除の割合しきい値',
      '最小件数',
    ])
    const unset = card.locator('dd').nth(2)
    await expect(unset).toHaveText('未設定')
    await expect(unset.locator('.text-on-surface-variant')).toHaveText('未設定')

    const other = await page.context().newPage()
    await mockApi(other, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      [DETAIL]: jsonResponse(sourceDetails.malformedDescription()),
    })
    await other.goto('sources/demo-handbook')
    const unreadable = other.getByTestId('s2-settings-card').locator('dd').nth(2)
    await expect(unreadable).toContainText('—')
    await expect(unreadable).toContainText('保存されている値を読めません')
    await expect(unreadable).not.toContainText('未設定')
    await other.close()
  })

  test('S2 のクロール起動は S1 と同じダイアログ。受付後に S2 を再取得する', async ({ page }) => {
    const api = await openDetail(page, { [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl(), 202) })

    await page.getByRole('button', { name: 'クロール起動' }).click()
    await dialog(page, 'dlg-crawl-start').getByRole('button', { name: 'クロールを起動' }).click()

    await expect(snackbar(page)).toContainText('クロールを受け付けました')
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
  })

  test('未実行(直近のジョブなし): 直近のジョブカードは「まだクロールしていません」。ロック状態は通常どおり', async ({
    page,
  }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.neverCrawled()) })

    await expect(page.getByTestId('s2-last-job-card')).toContainText('まだクロールしていません')
    await expect(page.getByTestId('s2-lock-card')).toBeVisible()
  })

  test('ロック状態を取得できない(部分失敗): 「ロック状態を取得できません」で解放を出さず(再読み込みだけ)、他のカードは通常どおり', async ({
    page,
  }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.lockUnavailable()) })
    const lockCard = page.getByTestId('s2-lock-card')

    await expect(lockCard).toContainText('ロック状態を取得できません')
    await expect(lockCard.getByRole('button', { name: 'ロックを解放…' })).toHaveCount(0)
    await expect(lockCard.getByRole('button', { name: '再読み込み' })).toBeVisible()
    await expect(page.getByTestId('s2-settings-card')).toContainText('/data/handbook')
    await expect(page.getByTestId('s2-index-card')).toContainText('1,284')
  })

  test('登録文書数を取得できない(部分失敗): インデックスのカードは「取得できません」。ロック状態など他のカードは通常どおり', async ({
    page,
  }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.documentCountUnavailable()) })

    await expect(page.getByTestId('s2-index-card')).toContainText('取得できません')
    await expect(page.getByTestId('s2-lock-card')).toContainText('ロックはありません')
  })

  test('見つかりません(404): 一覧へ戻る導線', async ({ page }) => {
    await openDetail(page, { [DETAIL]: apiErrorResponse(404, 'source_config_not_found') })
    await expect(page.getByTestId('s2-state-notfound')).toContainText(
      'データソースが見つかりません',
    )
    await expect(page.getByRole('link', { name: 'データソース一覧へ戻る' })).toBeVisible()
  })

  test('取得失敗: エラーブロック+再試行', async ({ page }) => {
    await openDetail(page, {
      [DETAIL]: [apiErrorResponse(500, 'internal_error'), jsonResponse(sourceDetails.normal())],
    })
    await expect(page.getByTestId('s2-state-error')).toContainText(
      'データソースの詳細を取得できません',
    )
    await page.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('s2-lock-card')).toBeVisible()
  })

  test('status=null(保存値が読めない): 「削除中」と判定せず、編集・起動・削除は出さない。止まったロックの「ロックを解放…」は出す', async ({
    page,
  }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.statusNullWithOrphanLock()) })

    const lockCard = page.getByTestId('s2-lock-card')
    // ロック状態は別に読めているので、止まったロックの復旧口(解放)は残す
    await expect(lockCard).toContainText('孤児ロック')
    // 操作は出さない。見出しの右は「更新」(手動の再取得。#33)だけ
    await expect(page.locator('.page-actions').getByRole('button')).toHaveText(['更新'])
    await expect(page.getByRole('heading', { level: 1 })).not.toContainText('削除中')
    await lockCard.getByRole('button', { name: 'ロックを解放…' }).click()
    await expect(dialog(page, 'dlg-lock-release')).toBeVisible()
  })

  test('削除中で削除ジョブが失敗: 見出しは「削除中」。アラートに削除ジョブへのリンク。「削除を再実行」だけを出し、押すと再実行のダイアログで EP-05 を 1 回だけ呼ぶ', async ({
    page,
  }) => {
    const api = await openDetail(page, {
      [DETAIL]: jsonResponse(sourceDetails.deletingFailed()),
      [DELETE_JOBS]: jsonResponse(jobAccepted.sourceDelete(), 202),
    })

    await expect(page.getByRole('heading', { level: 1 })).toContainText('削除中')
    await expect(
      page.getByText('このデータソースは削除中です').locator('..').getByRole('link', {
        name: 'job-del-2',
      }),
    ).toHaveAttribute('href', /\/admin\/jobs\/job-del-2$/)
    await expect(page.locator('.page-actions').getByRole('button')).toHaveText([
      '更新',
      '削除を再実行',
    ])
    // ロックがなくても、削除が終わるまでクロールは起動できない(カードがアラートと矛盾しない)
    const lockCard = page.getByTestId('s2-lock-card')
    await expect(lockCard).toContainText('削除が終わるまで、クロールは起動できません。')
    await expect(lockCard).not.toContainText('クロールを起動できます。')

    await page.getByRole('button', { name: '削除を再実行' }).click()
    const dlg = dialog(page, 'dlg-source-delete-rerun')
    await expect(dlg).toBeVisible()
    await dlg.getByRole('button', { name: '削除を再実行' }).click()

    await expect(dlg).toBeHidden()
    expect(api.callCount(DELETE_JOBS)).toBe(1)
    // S2 に出ている削除ジョブの ID(`delete_job.job_id`)を rerun_of で送る
    const sent = api.requests.find((r) => r.method === 'POST')
    expect(sent?.searchParams.get('rerun_of')).toBe('job-del-2')
  })

  test('削除の再実行: 再登録などで状態が変わっていて 409 のとき、開いたまま理由を出す。「再読み込み」で最新の状態になる', async ({
    page,
  }) => {
    const api = await openDetail(page, {
      // 2 回目(再読み込み)は、再登録されたデータソース
      [DETAIL]: [
        jsonResponse(sourceDetails.deletingFailed()),
        jsonResponse(sourceDetails.normal()),
      ],
      [DELETE_JOBS]: apiErrorResponse(409, 'delete_rerun_not_allowed'),
    })
    await page.getByRole('button', { name: '削除を再実行' }).click()
    const dlg = dialog(page, 'dlg-source-delete-rerun')
    await dlg.getByRole('button', { name: '削除を再実行' }).click()

    const alert = dlg.getByRole('alert')
    await expect(alert).toContainText('削除を受け付けられませんでした: 状態が変わっています')
    await expect(alert).toContainText('削除は実行されていません。')
    await expect(dlg.getByRole('button', { name: '削除を再実行' })).toHaveCount(0)

    await alert.getByRole('button', { name: '再読み込み' }).click()

    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
    await dlg.getByRole('button', { name: '閉じる' }).click()
    await expect(dlg).toBeHidden()
    await expect(page.getByRole('heading', { level: 1 })).not.toContainText('削除中')
    await expect(page.getByRole('button', { name: '削除を再実行' })).toHaveCount(0)
    expect(api.callCount(DELETE_JOBS)).toBe(1)
  })
})
