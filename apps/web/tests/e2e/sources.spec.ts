// S1 データソース一覧・S2 データソース詳細と、DLG-1(クロール起動)・DLG-2(削除)・削除の再実行・DLG-5(ロック解放)の E2E
// (API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。
// 管理操作の安全性(確認・拒否・結果不明で再試行を出さない)・ダイアログのフォーカス(閉じ込め・復帰)・操作後の再取得を、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../support/apiErrors'
import { expect, test } from '../support/e2eTest'
import { jobAccepted, releaseLockResponses } from '../support/fixtures/jobs'
import { meta } from '../support/fixtures/meta'
import { sourceDetails, sourceList } from '../support/fixtures/sources'
import { mockApi, type ApiRouteKey, type MockApiTable } from '../support/mockApi'

const CRAWL_JOBS: ApiRouteKey = 'POST /sources/demo-handbook/crawl-jobs'
const DELETE_JOBS: ApiRouteKey = 'POST /sources/demo-handbook/delete-jobs'
const RELEASE_LOCK: ApiRouteKey = 'DELETE /sources/demo-handbook/lock'
const DETAIL: ApiRouteKey = 'GET /sources/demo-handbook'

/** S1 を開く。`overrides` で、一覧・操作の応答を差し替える。 */
async function openSources(
  page: Page,
  overrides: MockApiTable | Record<string, never> = {},
  options: { waitForTable?: boolean } = {},
) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    ...overrides,
  })
  await page.goto('sources')
  if (options.waitForTable !== false)
    await expect(page.getByTestId('s1-sources-table')).toBeVisible()
  return api
}

/** S2 を開く。 */
async function openDetail(page: Page, overrides: MockApiTable | Record<string, never> = {}) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    [DETAIL]: jsonResponse(sourceDetails.normal()),
    ...overrides,
  })
  await page.goto('sources/demo-handbook')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/demo-handbook/)
  return api
}

const crawlButton = (page: Page, id = 'demo-handbook') =>
  page.getByRole('button', { name: `クロール起動(${id})` })
const rowMenuButton = (page: Page, id = 'demo-handbook') =>
  page.getByRole('button', { name: `その他の操作(${id})` })
const dialog = (page: Page, testid: string) => page.getByTestId(testid)
const snackbar = (page: Page) => page.locator('.v-snackbar__wrapper')

/** 起動オプションの確認チェックまで含めて、強制削除モードで起動する手前まで進める。 */
async function chooseForceDelete(page: Page) {
  const dlg = dialog(page, 'dlg-crawl-start')
  await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()
  await dlg
    .getByRole('checkbox', { name: '割合ルールを無視して削除されることを理解しました' })
    .check()
}

test.describe('S1 データソース一覧', () => {
  test('h1・説明(タイムゾーン)・表(caption・列・行の testid)。識別子の昇順で並ぶ。識別子は S2 へのリンク', async ({
    page,
  }) => {
    await openSources(page, { [DETAIL]: jsonResponse(sourceDetails.normal()) })

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('データソース')
    await expect(
      page.getByText('実行周期の時刻は Asia/Tokyo(Crawler の設定)で解釈されます。'),
    ).toBeVisible()
    const table = page.getByTestId('s1-sources-table')
    await expect(table.locator('caption')).toHaveText('データソース一覧')
    await expect(table.locator('thead th')).toHaveText([
      '識別子',
      '実行周期',
      '登録文書数',
      '最終クロール',
      '操作',
    ])
    await expect(table.locator('th[aria-sort]')).toHaveCount(2)
    await expect(table.locator('th[aria-sort="ascending"]')).toHaveText('識別子')

    const first = page.getByTestId('s1-row-demo-handbook')
    await expect(first).toContainText('0 3 * * *')
    await expect(first).toContainText('1,284')
    await expect(first).toContainText('成功')
    await expect(page.getByTestId('s1-row-demo-wiki')).toContainText('手動のみ')
    await first.getByRole('link', { name: 'demo-handbook' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
  })

  test('登録文書数の並べ替え(見出しのボタン)。aria-sort が切り替わる', async ({ page }) => {
    await openSources(page)

    await page.getByRole('columnheader', { name: /登録文書数/ }).click()
    await expect(page.getByRole('columnheader', { name: /登録文書数/ })).toHaveAttribute(
      'aria-sort',
      'ascending',
    )
    await expect(page.getByTestId('s1-sources-table').locator('tbody tr').first()).toContainText(
      'demo-wiki',
    )
  })

  test('行の状態: 未実行・取得できない・削除中(実行中=操作なし / 失敗=削除を再実行)・status=null(操作なし)', async ({
    page,
  }) => {
    await openSources(page, {
      'GET /sources': jsonResponse({
        items: [
          ...sourceList.neverCrawledAndFailedMixed().items,
          ...sourceList.deleting().items,
          ...sourceList.statusNull().items,
        ],
        unavailable: {},
      }),
    })

    await expect(page.getByTestId('s1-row-source-a')).toContainText('未実行')
    await expect(page.getByTestId('s1-row-source-b')).toContainText('—')
    await expect(page.getByTestId('s1-row-source-b')).toContainText('取得できません')
    const running = page.getByTestId('s1-row-source-deleting-running')
    await expect(running).toContainText('削除中')
    await expect(running).toContainText('削除ジョブの完了を待ってください')
    await expect(running.getByRole('button')).toHaveCount(0)
    const failed = page.getByTestId('s1-row-source-deleting-failed')
    await expect(failed).toContainText('削除ジョブが失敗しました')
    await expect(failed.getByRole('button', { name: /削除を再実行/ })).toBeVisible()
    await expect(failed.getByRole('button', { name: /クロール起動/ })).toHaveCount(0)
    const unreadable = page.getByTestId('s1-row-source-unreadable')
    await expect(unreadable.getByRole('button')).toHaveCount(0)
    await expect(unreadable.getByRole('link', { name: 'source-unreadable' })).toBeVisible()
  })

  test('空: 空状態のブロックと、tonal の「データソースを登録」。見出しの主操作も残る', async ({
    page,
  }) => {
    await openSources(
      page,
      { 'GET /sources': jsonResponse(sourceList.empty()) },
      { waitForTable: false },
    )

    await expect(page.getByTestId('s1-state-empty')).toContainText(
      'データソースがまだ登録されていません',
    )
    await expect(page.getByRole('button', { name: 'データソースを登録' })).toHaveCount(2)
  })

  test('取得失敗(データなし): エラーブロック+再試行。前回データあり: stale のアラートで、操作は無効にしない', async ({
    page,
  }) => {
    const api = await openSources(
      page,
      {
        'GET /sources': [
          apiErrorResponse(503, 'unavailable', { retryable: true }),
          apiErrorResponse(503, 'unavailable', { retryable: true }),
          jsonResponse(sourceList.normal()),
        ],
      },
      { waitForTable: false },
    )
    await expect(page.getByTestId('s1-state-error')).toContainText('データソースを取得できません')

    await page.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('s1-sources-table')).toBeVisible()

    api.respond('GET /sources', apiErrorResponse(500, 'internal_error'))
    await page.getByRole('button', { name: '更新', exact: true }).click()
    await expect(page.getByTestId('s1-state-stale')).toContainText(
      '最新の状態を取得できませんでした',
    )
    await expect(crawlButton(page)).toBeEnabled()
  })
})

test.describe('DLG-1 クロール起動', () => {
  test('受付(202): 両方 false を明示して送り、閉じて、スナックバー(ジョブ ID・ジョブを表示)。一覧を再取得する', async ({
    page,
  }) => {
    const api = await openSources(page, { [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl(), 202) })

    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await expect(dlg).toBeVisible()
    await expect(dlg.getByRole('heading', { name: 'クロールを起動' })).toBeVisible()
    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText(
      'クロールを受け付けました(ジョブ ID: job-20261122T020000Z-cccc0003)',
    )
    expect(
      api.requests.find((r) => r.path === '/sources/demo-handbook/crawl-jobs')?.bodyJson,
    ).toEqual({
      force_delete: false,
      rewrite_mode: false,
    })
    await expect.poll(() => api.callCount('GET /sources')).toBe(2)
    await snackbar(page).getByRole('button', { name: 'ジョブを表示' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\/job-20261122T020000Z-cccc0003$/)
  })

  test('強制削除モード: 確認するまで実行できない(理由を出す)。送る本文は force_delete=true', async ({
    page,
  }) => {
    const api = await openSources(page, {
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl({ force_delete: true }), 202),
    })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()
    const execute = dlg.getByRole('button', { name: '強制削除モードで起動' })
    await expect(execute).toBeDisabled()
    await expect(dlg.getByText('確認にチェックすると起動できます。')).toBeVisible()
    await expect(execute).toHaveAccessibleDescription('確認にチェックすると起動できます。')

    await dlg
      .getByRole('checkbox', { name: '割合ルールを無視して削除されることを理解しました' })
      .check()
    await execute.click()

    await expect(dlg).toBeHidden()
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: true,
      rewrite_mode: false,
    })
  })

  test('409 lock_held: 開いたまま、error のアラート(フォーカスが移る)。指定が反映されていない旨・既存ジョブ・「閉じる」', async ({
    page,
  }) => {
    await openSources(page, { [CRAWL_JOBS]: lockRefusals.heldCrawl() })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await chooseForceDelete(page)

    await dlg.getByRole('button', { name: '強制削除モードで起動' }).click()

    const alert = dlg.getByRole('alert')
    await expect(alert).toContainText('起動できませんでした: 別のジョブが実行中です')
    await expect(alert).toContainText('指定した強制削除モードは反映されていません。')
    await expect(alert).toContainText('job-20261122T010000Z-bbbb0002')
    await expect(alert).toBeFocused()
    await expect(dlg.getByRole('button', { name: '強制削除モードで起動' })).toHaveCount(0)
    await expect(snackbar(page)).toHaveCount(0)

    await alert.getByRole('link', { name: 'ジョブを表示' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\/job-20261122T010000Z-bbbb0002$/)
  })

  test('メンテナンス中: error。次の行動なし。「閉じる」で戻る', async ({ page }) => {
    await openSources(page, { [CRAWL_JOBS]: apiErrorResponse(409, 'maintenance_enabled') })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText('起動できませんでした: メンテナンス中です')
    await expect(dlg.getByRole('alert').getByRole('link')).toHaveCount(0)
    await dlg.getByRole('button', { name: '閉じる' }).click()
    await expect(dlg).toBeHidden()
  })

  test('リース切れのロック(warning): 「ジョブ詳細でロックを解放」へ導く', async ({ page }) => {
    await openSources(page, { [CRAWL_JOBS]: lockRefusals.leaseExpired() })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText('止まったジョブのロックが残っています')
    await expect(dlg.getByRole('alert')).toContainText('成功扱いにはなっていません')
    await expect(dlg.getByRole('link', { name: 'ジョブ詳細でロックを解放' })).toBeVisible()
  })

  for (const [name, response] of [
    ['Nginx の HTML の 502', nginxHtmlResponse(502)],
    ['Nginx の HTML の 504', nginxHtmlResponse(504)],
    ['通信断', networkErrorResponse()],
  ] as const) {
    test(`結果不明(${name}): 再試行を出さず、状態を確認する導線を出す。もう一度は送らない`, async ({
      page,
    }) => {
      const api = await openSources(page, { [CRAWL_JOBS]: response })
      await crawlButton(page).click()
      const dlg = dialog(page, 'dlg-crawl-start')

      await dlg.getByRole('button', { name: 'クロールを起動' }).click()

      await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
      await expect(dlg.getByRole('link', { name: 'ジョブ一覧で確認' })).toBeVisible()
      await expect(dlg.getByRole('button', { name: 'クロールを起動' })).toHaveCount(0)
      await expect(dlg.getByRole('button', { name: '再試行' })).toHaveCount(0)
      expect(api.callCount(CRAWL_JOBS)).toBe(1)
    })
  }
})

test.describe('ダイアログのフォーカスと閉じ方(実ブラウザ。FMOD-U-5・DS 4.8)', () => {
  test('要確認・標準: 初期フォーカスは見出し。Tab はダイアログの中で巡回する。Esc で閉じ、開いたボタンへ戻る', async ({
    page,
  }) => {
    await openSources(page)
    await crawlButton(page).focus()
    await page.keyboard.press('Enter')
    const dlg = dialog(page, 'dlg-crawl-start')

    await expect(dlg.getByRole('heading', { name: 'クロールを起動' })).toBeFocused()
    // フォーカスはダイアログの外へ出ない(ボタンが十分な数あるので、20 回 Tab しても背面に出ない)
    for (let i = 0; i < 20; i++) {
      await page.keyboard.press('Tab')
      expect(await dlg.evaluate((element) => element.contains(document.activeElement))).toBe(true)
    }
    await page.keyboard.press('Escape')

    await expect(dlg).toBeHidden()
    await expect(crawlButton(page)).toBeFocused()
  })

  test('要確認・警告つき: 初期フォーカスは最初の入力。Esc・背面クリックでは閉じない。キャンセルで閉じて、開いたボタンへ戻る', async ({
    page,
  }) => {
    await openSources(page)
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()

    await dlg.getByRole('checkbox', { name: /強制削除モード/ }).focus()
    await page.keyboard.press('Escape')
    await expect(dlg).toBeVisible()
    await page.mouse.click(5, 5)
    await expect(dlg).toBeVisible()

    await dlg.getByRole('button', { name: 'キャンセル' }).click()
    await expect(dlg).toBeHidden()
    await expect(crawlButton(page)).toBeFocused()
  })

  test('画面より背の高いダイアログ(両方のオプション+拒否のアラート)は本文だけがスクロールし、操作ボタンは常に見える', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 560 })
    await openSources(page, { [CRAWL_JOBS]: lockRefusals.heldCrawl() })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()
    await dlg.getByRole('checkbox', { name: /再書き込みモード/ }).check()
    await dlg
      .getByRole('checkbox', { name: '割合ルールを無視して削除されることを理解しました' })
      .check()
    await dlg.getByRole('checkbox', { name: '上記を確認しました' }).check()
    await expect(dlg.getByRole('button', { name: 'キャンセル' })).toBeInViewport()

    await dlg.getByRole('button', { name: '強制削除・再書き込みモードで起動' }).click()

    await expect(dlg.getByRole('alert')).toBeVisible()
    await expect(dlg.getByRole('button', { name: '閉じる' })).toBeInViewport()
    await expect(dlg.getByRole('heading', { name: 'クロールを起動' })).toBeInViewport()
  })

  test('「⋮」のメニューはキーボードで操作できる(Enter で開く・↓ で項目・Esc で「⋮」へ戻る)。aria-haspopup=menu。空の role=alert を出さない', async ({
    page,
  }) => {
    await openSources(page)
    const menuButton = rowMenuButton(page)
    await expect(menuButton).toHaveAttribute('aria-haspopup', 'menu')

    const menuItem = (name: string) => page.locator('.v-list-item', { hasText: name })
    /**
     * 矢印キーで「削除…」へ移る。開く遷移の途中のキーは取りこぼされることがあるので、フォーカスが動くまで繰り返す
     * (項目は「編集」「削除…」の 2 つ。開いた直後の位置に依存しない)。
     */
    const moveToDelete = async () => {
      const focused = page.locator('.v-list-item:focus')
      for (let attempt = 0; attempt < 8; attempt++) {
        await page.keyboard.press('ArrowDown')
        await page.waitForTimeout(100)
        if ((await focused.count()) > 0 && ((await focused.textContent()) ?? '').includes('削除…'))
          return
      }
      throw new Error('矢印キーで「削除…」に移れませんでした')
    }
    await menuButton.focus()
    await page.keyboard.press('Enter')
    await expect(menuItem('削除…')).toBeVisible()
    await moveToDelete()
    await page.keyboard.press('Escape')
    await expect(menuButton).toBeFocused()

    // キーボードだけで削除を開く
    await page.keyboard.press('Enter')
    await expect(menuItem('削除…')).toBeVisible()
    await moveToDelete()
    await page.keyboard.press('Enter')
    const dlg = dialog(page, 'dlg-source-delete')
    await expect(dlg.getByRole('textbox')).toBeFocused()
    // Vuetify の入力欄の詳細領域(空の role=alert)は出さない(`hide-details`)。失敗のアラートだけが role=alert
    await expect(dlg.getByRole('alert')).toHaveCount(0)
  })

  test('「⋮」のメニューから開いた DLG-2: 初期フォーカスは入力欄。キャンセルで「⋮」のボタンへ戻る', async ({
    page,
  }) => {
    await openSources(page)
    await rowMenuButton(page).click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')

    await expect(dlg.getByRole('textbox')).toBeFocused()
    await page.keyboard.press('Escape')
    await expect(dlg).toBeVisible() // persistent
    await dlg.getByRole('button', { name: 'キャンセル' }).click()

    await expect(dlg).toBeHidden()
    await expect(rowMenuButton(page)).toBeFocused()
  })
})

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
    expect(api.callCount(DETAIL)).toBe(2)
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
  })
})

test.describe('S2 データソース詳細', () => {
  test('4 つのカード(設定値・ロック状態・直近のジョブ・インデックス)と、見出しの操作(編集・クロール起動・⋮)', async ({
    page,
  }) => {
    await openDetail(page)

    await expect(page.getByRole('heading', { level: 2 })).toHaveText([
      '設定値',
      'ロック状態',
      '直近のジョブ',
      'インデックス',
    ])
    const settings = page.getByTestId('s2-settings-card')
    await expect(settings).toContainText('ローカルディレクトリ / ファイル共有')
    await expect(settings).toContainText('/data/handbook')
    await expect(settings).toContainText('Asia/Tokyo(Crawler の設定)で解釈')
    await expect(settings).toContainText('30 日')
    await expect(settings).toContainText('20 %')
    await expect(page.getByTestId('s2-index-card')).toContainText('1,284 件')
    await expect(page.getByTestId('s2-last-job-card')).toContainText(
      '強制削除モード: なし / 再書き込みモード: なし',
    )
    const actions = page.locator('.page-actions')
    await expect(actions.getByRole('button')).toHaveText(['編集', 'クロール起動', ''])
    await expect(
      page.getByRole('link', { name: 'このデータソースのジョブをすべて表示' }),
    ).toHaveAttribute('href', /\/admin\/jobs\?source=demo-handbook$/)
  })

  test('タイムゾーンを取得できないとき: 「適用されるタイムゾーンを取得できません」(入力・操作は止めない)', async ({
    page,
  }) => {
    await openDetail(page, { 'GET /meta': jsonResponse(meta.noTimezone()) })

    await expect(page.getByTestId('s2-settings-card')).toContainText(
      '適用されるタイムゾーンを取得できません',
    )
    await expect(page.getByRole('button', { name: 'クロール起動' })).toBeEnabled()
  })

  test('取得設定: 既定と違う値は「はい」+「既定と異なります」。パターンは件数と一覧', async ({
    page,
  }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.withPatterns()) })

    const settings = page.getByTestId('s2-settings-card')
    await expect(settings).toContainText('2 件')
    await expect(settings).toContainText('**/node_modules/**')
    await expect(settings.getByText('既定(いいえ)と異なります。')).toHaveCount(2)
  })

  test('直近のジョブがない(未実行): 起動を促す文', async ({ page }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.neverCrawled()) })

    await expect(page.getByTestId('s2-last-job-card')).toContainText('まだクロールしていません')
  })

  test('S2 のクロール起動は S1 と同じダイアログ。受付後に S2 を再取得する', async ({ page }) => {
    const api = await openDetail(page, { [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl(), 202) })

    await page.getByRole('button', { name: 'クロール起動' }).click()
    await dialog(page, 'dlg-crawl-start').getByRole('button', { name: 'クロールを起動' }).click()

    await expect(snackbar(page)).toContainText('クロールを受け付けました')
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
  })

  test('見つかりません(404): 一覧へ戻る導線。取得失敗: エラーブロック+再試行。status=null: 操作を出さない', async ({
    page,
  }) => {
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

  test('status=null(保存値が読めない): 「削除中」と判定せず、操作を出さない', async ({ page }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.statusNull()) })

    await expect(page.getByTestId('s2-lock-card')).toBeVisible()
    await expect(page.locator('.page-actions')).toHaveCount(0)
    await expect(page.getByRole('heading', { level: 1 })).not.toContainText('削除中')
  })

  test('削除中で削除ジョブが失敗: 見出しは「削除中」。「削除を再実行」だけを出し、アラートに削除ジョブへのリンク', async ({
    page,
  }) => {
    await openDetail(page, {
      [DETAIL]: jsonResponse({
        ...sourceDetails.deleting(),
        delete_job: sourceList.deleting().items[1]?.delete_job ?? null,
      }),
    })

    await expect(page.getByRole('heading', { level: 1 })).toContainText('削除中')
    await expect(page.getByText('このデータソースは削除中です')).toBeVisible()
    await expect(page.locator('.page-actions').getByRole('button')).toHaveText(['削除を再実行'])
    await expect(page.getByTestId('s2-settings-card')).toBeVisible()
  })
})

test.describe('S2 ロック状態と DLG-5 ロック解放', () => {
  async function openWithLock(
    page: Page,
    state: Parameters<typeof sourceDetails.withLock>[0],
    overrides: MockApiTable = {},
  ) {
    return openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.withLock(state)), ...overrides })
  }

  test('孤児ロック: warning の案内+「ロックを解放…」。確認チェックまで解放できない。released=true で閉じ、スナックバーと再取得', async ({
    page,
  }) => {
    const api = await openWithLock(page, 'orphan', {
      [DETAIL]: [
        jsonResponse(sourceDetails.withLock('orphan')),
        jsonResponse(sourceDetails.withLock('none')),
      ],
      [RELEASE_LOCK]: jsonResponse({ ...releaseLockResponses.released(), failed_job_id: null }),
    })
    const card = page.getByTestId('s2-lock-card')
    await expect(card).toContainText('動いているジョブのないロックが残っています(孤児ロック)')

    await card.getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await expect(dlg.getByRole('heading', { name: 'ロックを解放しますか' })).toBeVisible()
    // 要確認・警告つき: 初期フォーカスは最初の入力(確認チェック)
    await expect(
      dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }),
    ).toBeFocused()
    const execute = dlg.getByRole('button', { name: 'ロックを解放' })
    await expect(execute).toBeDisabled()
    await expect(execute).toHaveAccessibleDescription('確認にチェックすると解放できます。')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()
    await execute.click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText('ロックを解放しました')
    await expect(card).toContainText('ロックはありません')
    expect(api.callCount(DETAIL)).toBe(2)
  })

  test('リース切れ: ジョブ ID・リース期限と、「失敗(ロック解放済み)」になる旨を出す', async ({
    page,
  }) => {
    await openWithLock(page, 'lease_expired')
    const card = page.getByTestId('s2-lock-card')
    await expect(card).toContainText('止まったジョブのロックが残っています')

    await card.getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await expect(dlg).toContainText('ジョブは「失敗(ロック解放済み)」になります')
    await expect(dlg).toContainText('リース期限(2026-11-22 10:03)を過ぎて止まっています')
  })

  test('released=false: 成功の文言にしない。閉じずに info のアラート。スナックバーなし。状態を再取得する', async ({
    page,
  }) => {
    const api = await openWithLock(page, 'orphan', {
      [RELEASE_LOCK]: jsonResponse(releaseLockResponses.notReleased()),
    })
    await page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

    await dlg.getByRole('button', { name: 'ロックを解放' }).click()

    await expect(dlg.getByRole('alert')).toContainText('解放するロックがありませんでした')
    await expect(dlg).toBeVisible()
    await expect(snackbar(page)).toHaveCount(0)
    await expect(dlg.getByRole('button', { name: 'ロックを解放' })).toHaveCount(0)
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
    await dlg.getByRole('button', { name: '閉じる' }).click()
    await expect(dlg).toBeHidden()
  })

  test('409 lock_in_use(リース期限内の実行中): 開いたまま理由と次の行動。解放はされない', async ({
    page,
  }) => {
    await openWithLock(page, 'lease_expired', {
      [RELEASE_LOCK]: lockRefusals.releaseInUseRunning(),
    })
    await page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

    await dlg.getByRole('button', { name: 'ロックを解放' }).click()

    await expect(dlg.getByRole('alert')).toContainText('解放できませんでした: ジョブが実行中です')
    await expect(dlg.getByRole('alert')).toBeFocused()
    await expect(snackbar(page)).toHaveCount(0)
  })

  test('結果不明(通信断): 解放の再送を出さない', async ({ page }) => {
    const api = await openWithLock(page, 'orphan', { [RELEASE_LOCK]: networkErrorResponse() })
    await page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

    await dlg.getByRole('button', { name: 'ロックを解放' }).click()

    await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
    await expect(dlg.getByRole('button', { name: 'ロックを解放' })).toHaveCount(0)
    expect(api.callCount(RELEASE_LOCK)).toBe(1)
  })

  test('ロック状態 6 種+確認できない: 解放の入口は止まったロックだけ。実行中は「ジョブを表示」。取得直後は「再読み込み」', async ({
    page,
  }) => {
    const card = page.getByTestId('s2-lock-card')
    await openWithLock(page, 'held_crawl')
    await expect(card).toContainText('ジョブが実行中です')
    await expect(card).toContainText(
      '実行中のジョブのロックは解放できません。止めるには、ジョブ詳細で「取消」を使います。',
    )
    await expect(card.getByRole('link', { name: 'ジョブを表示' })).toBeVisible()
    await expect(card.getByRole('button', { name: 'ロックを解放…' })).toHaveCount(0)

    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await openWithLock(page, 'held_delete')
    await expect(card).toContainText('削除ジョブがロックを保持しています')
    await expect(card.getByRole('button')).toHaveCount(0)

    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await openWithLock(page, 'just_acquired')
    await expect(card).toContainText('ロックを取得した直後です')
    await expect(card.getByRole('button', { name: '再読み込み' })).toBeVisible()
    await expect(card.getByRole('button', { name: 'ロックを解放…' })).toHaveCount(0)
  })
})

test.describe('stale・レスポンシブ(実ブラウザ)', () => {
  test('S2 の stale(操作後の再取得の失敗): 警告のアラートと次の要素の間隔は 16px(Detail テンプレート。フェーズ 4 の申し送り)。操作は無効にしない', async ({
    page,
  }) => {
    await openDetail(page, {
      [DETAIL]: [jsonResponse(sourceDetails.normal()), apiErrorResponse(500, 'internal_error')],
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl(), 202),
    })
    await page.getByRole('button', { name: 'クロール起動' }).click()
    await dialog(page, 'dlg-crawl-start').getByRole('button', { name: 'クロールを起動' }).click()

    const stale = page.getByTestId('s2-state-stale')
    await expect(stale).toContainText('最新の状態を取得できませんでした')
    await expect(stale).toContainText('ロック状態などが実際と異なる可能性があります。')
    const gap = await stale.evaluate((element) => {
      const next = element.nextElementSibling
      if (next === null) throw new Error('アラートの次の要素がありません')
      return next.getBoundingClientRect().top - element.getBoundingClientRect().bottom
    })
    expect(gap).toBe(16)
    await expect(page.getByRole('button', { name: 'クロール起動' })).toBeEnabled()
  })

  for (const width of [375, 768, 840, 1024, 1280]) {
    test(`幅 ${width}px: S1・S2・ダイアログ(両方のオプション+拒否のアラート)でページ全体の横スクロールがなく、ダイアログは画面幅に収まる`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 800 })
      await mockApi(page, {
        'GET /meta': jsonResponse(meta.noDashboards()),
        'GET /sources': jsonResponse({
          items: [...sourceList.normal().items, ...sourceList.deleting().items],
          unavailable: {},
        }),
        [DETAIL]: jsonResponse(sourceDetails.withPatterns()),
        [CRAWL_JOBS]: lockRefusals.heldCrawl(),
      })
      const overflow = () =>
        page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        )

      await page.goto('sources')
      await expect(page.getByTestId('s1-sources-table')).toBeVisible()
      expect(await overflow(), 'S1').toBeLessThanOrEqual(0)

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
      expect(await overflow(), 'S1 のダイアログ').toBeLessThanOrEqual(0)
      const box = await dlg.locator('.confirm-dialog').boundingBox()
      expect(
        (box?.x ?? -1) >= 0 && (box?.x ?? 0) + (box?.width ?? 0) <= width,
        'ダイアログの幅',
      ).toBe(true)
      await dlg.getByRole('button', { name: '閉じる' }).click()

      await page.goto('sources/demo-handbook')
      await expect(page.getByTestId('s2-lock-card')).toBeVisible()
      expect(await overflow(), 'S2').toBeLessThanOrEqual(0)
    })
  }
})
