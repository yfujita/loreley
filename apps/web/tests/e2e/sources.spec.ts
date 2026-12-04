// S1 データソース一覧・S2 データソース詳細と、DLG-1(クロール起動)・DLG-2(削除)・削除の再実行・DLG-5(ロック解放)の E2E
// (API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。
// 管理操作の安全性(確認・拒否・結果不明で再試行を出さない)・ダイアログのフォーカス(閉じ込め・復帰)・操作後の再取得を、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  hangResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../support/apiErrors'
import { expect, test } from '../support/e2eTest'
import { existingJob, jobAccepted, jobDetail, releaseLockResponses } from '../support/fixtures/jobs'
import { meta } from '../support/fixtures/meta'
import { sourceDetail, sourceDetails, sourceList, sourceListOf } from '../support/fixtures/sources'
import { expectNoHorizontalOverflow } from '../support/layout'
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
    // 最終クロールの完了日時(AF-8)。フィクスチャの終了日時 2026-11-22T01:05:00Z を、ブラウザのローカル時刻(JST)で
    await expect(first).toContainText('2026-11-22 10:05')
    await expect(page.getByTestId('s1-row-demo-wiki')).toContainText('手動のみ')
    await first.getByRole('link', { name: 'demo-handbook' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
  })

  test('375px のカード: 識別子のリンクのタップ領域は高さ 44px 以上', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openSources(page)

    const link = page
      .getByTestId('s1-row-demo-handbook')
      .getByRole('link', { name: 'demo-handbook' })
    const box = await link.boundingBox()
    expect(box?.height).toBeGreaterThanOrEqual(44)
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
      'GET /sources': jsonResponse(
        sourceListOf([
          ...sourceList.neverCrawledAndFailedMixed().items,
          ...sourceList.deleting().items,
          ...sourceList.statusNull().items,
        ]),
      ),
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

  test('直近のクロールがリース切れ(stalled=true): 「失敗(リース切れ)」+「ロック未解放」。stalled を取得できない行は、リース切れと断定しない', async ({
    page,
  }) => {
    await openSources(page, {
      'GET /sources': jsonResponse(
        sourceListOf([
          ...sourceList.lastCrawlStalled().items,
          ...sourceList
            .lastCrawlStalledUnavailable()
            .items.map((item) => ({ ...item, source_id: 'source-stalled-unknown' })),
        ]),
      ),
    })

    const stalled = page.getByTestId('s1-row-demo-handbook')
    await expect(stalled).toContainText('失敗(リース切れ)')
    await expect(stalled).toContainText('ロック未解放')
    const unknown = page.getByTestId('s1-row-source-stalled-unknown')
    await expect(unknown).not.toContainText('リース切れ')
    await expect(unknown).not.toContainText('ロック未解放')
  })

  test('登録文書数の取得失敗: 全行が失敗(一括の読み取りの失敗)なら全行が「—」+取得できません。1 行だけの失敗は、他の行に影響しない', async ({
    page,
  }) => {
    const api = await openSources(page, {
      'GET /sources': jsonResponse(sourceList.allRowsUnavailable()),
    })
    for (const id of ['source-a', 'source-b']) {
      await expect(page.getByTestId(`s1-row-${id}`)).toContainText('取得できません')
    }

    api.respond('GET /sources', jsonResponse(sourceList.oneRowUnavailable()))
    await page.getByRole('button', { name: '更新', exact: true }).click()

    await expect(page.getByTestId('s1-row-source-b')).toContainText('取得できません')
    await expect(page.getByTestId('s1-row-source-a')).not.toContainText('取得できません')
    await expect(page.getByTestId('s1-row-source-a')).toContainText('1,284')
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
    const api = await openSources(page, {
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl(), 202),
      // 「ジョブを表示」で移る先(J2)
      [`GET /jobs/${jobAccepted.crawl().job_id}`]: jsonResponse(
        jobDetail({ job_id: jobAccepted.crawl().job_id, status: 'queued', registration: null }),
      ),
    })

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
    // 二重送信しない
    expect(api.callCount(CRAWL_JOBS)).toBe(1)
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

  test('再書き込みモード(AF-3): 確認するまで実行できない(理由を出す)。送る本文は rewrite_mode=true だけ(強制削除は false のまま)', async ({
    page,
  }) => {
    const api = await openSources(page, {
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl({ rewrite_mode: true }), 202),
    })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('checkbox', { name: /再書き込みモード/ }).check()
    const execute = dlg.getByRole('button', { name: '再書き込みモードで起動' })
    await expect(execute).toBeDisabled()
    await expect(execute).toHaveAccessibleDescription('確認にチェックすると起動できます。')

    await dlg.getByRole('checkbox', { name: '上記を確認しました' }).check()
    await execute.click()

    await expect(dlg).toBeHidden()
    expect(api.requests.find((r) => r.path.endsWith('/crawl-jobs'))?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: true,
    })
  })

  test('409 lock_held: 開いたまま、error のアラート(フォーカスが移る)。指定が反映されていない旨・既存ジョブ・「閉じる」', async ({
    page,
  }) => {
    await openSources(page, {
      [CRAWL_JOBS]: lockRefusals.heldCrawl(),
      // 「ジョブを表示」で移る先(J2)
      [`GET /jobs/${existingJob().job_id}`]: jsonResponse(
        jobDetail({ job_id: existingJob().job_id, status: 'running' }),
      ),
    })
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

  test('375px の 409 lock_held: 既存ジョブの値が読める幅で表示される(1 文字ずつ縦に並ばない)', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openSources(page, { [CRAWL_JOBS]: lockRefusals.heldCrawl() })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    const jobId = dlg.getByRole('alert').getByText('job-20261122T010000Z-bbbb0002')
    await expect(jobId).toBeVisible()
    const box = await jobId.boundingBox()
    expect(box?.width).toBeGreaterThanOrEqual(150)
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

  // `lock_state` と `existing_job` の組み合わせごとの拒否(AF-6。fixtures の lockRefusals)。理由を断定せず、次の行動へ導く
  for (const [name, response, title, linkName, extra] of [
    [
      'held_crawl・実行待ち',
      lockRefusals.heldCrawlQueued(),
      '別のジョブが実行中です',
      'ジョブを表示',
      '期限なし(実行待ち)',
    ],
    [
      'lease_expired・リース期限が読めない(番兵)',
      lockRefusals.leaseExpiredSentinel(),
      '止まったジョブのロックが残っています',
      'ジョブ詳細でロックを解放',
      '期限切れ',
    ],
    [
      'just_acquired(取得直後)',
      lockRefusals.justAcquired(),
      'ロックを取得した直後です',
      'データソースの詳細を確認',
      null,
    ],
    [
      'unknown(状態を読めない)',
      lockRefusals.unknown(),
      'ロックの状態を確認できません',
      'ロック状態を確認',
      null,
    ],
    [
      'orphan(孤児ロック)',
      lockRefusals.orphan(),
      '動いているジョブのないロックが残っています',
      'ロック状態を確認',
      null,
    ],
    [
      'existing_job の status が未知の値',
      lockRefusals.existingJobUnknownStatus(),
      '別のジョブが実行中です',
      'ロック状態を確認',
      '状態を確認できません',
    ],
  ] as const) {
    test(`409 lock_held(${name}): 開いたまま、理由に合う次の行動(${linkName})だけを出す。送るのは 1 回`, async ({
      page,
    }) => {
      const api = await openSources(page, { [CRAWL_JOBS]: response })
      await crawlButton(page).click()
      const dlg = dialog(page, 'dlg-crawl-start')

      await dlg.getByRole('button', { name: 'クロールを起動' }).click()

      const alert = dlg.getByRole('alert')
      await expect(alert).toContainText(`起動できませんでした: ${title}`)
      if (extra !== null) await expect(alert).toContainText(extra)
      await expect(alert.getByRole('link')).toHaveText([linkName])
      await expect(dlg).toBeVisible()
      expect(api.callCount(CRAWL_JOBS)).toBe(1)
    })
  }

  test('削除中(409 source_deleting。AF-6 の 3 つ目の拒否理由): error。次の行動なし。「閉じる」で戻る', async ({
    page,
  }) => {
    const api = await openSources(page, { [CRAWL_JOBS]: apiErrorResponse(409, 'source_deleting') })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')

    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText('このデータソースは削除中です')
    await expect(dlg.getByRole('alert').getByRole('link')).toHaveCount(0)
    expect(api.callCount(CRAWL_JOBS)).toBe(1)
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
     * 矢印キーで「削除…」へ移る。開く遷移の途中のキーは取りこぼされることがあるので、フォーカスが「削除…」に
     * 着くまで、条件を満たすたびに ↓ を押し直す(項目は「編集」「削除…」の 2 つ。開いた直後の位置に依存しない)。
     */
    const moveToDelete = async () => {
      const focusedText = () => page.locator('.v-list-item:focus').allTextContents()
      await expect
        .poll(async () => {
          const texts = await focusedText()
          if (texts.some((text) => text.includes('削除…'))) return 'delete'
          await page.keyboard.press('ArrowDown')
          return 'moving'
        })
        .toBe('delete')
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

/** 応答を `delayMs` 遅らせる(取得中の表示・二重の押下の確認用。時計はテストのプロセス側の本物)。 */
function slowResponse(body: unknown, delayMs: number) {
  return async () => {
    await new Promise((resolve) => setTimeout(resolve, delayMs))
    return jsonResponse(body)
  }
}

test.describe('S2 の「最終更新+更新」(#33。sources 1.2・1.9・1.10)', () => {
  const refreshButton = (page: Page) =>
    page.locator('.page-actions').getByRole('button', { name: '更新', exact: true })
  const updatedAt = (page: Page) => page.getByTestId('s2-updated-at')
  /** 見出し内の視覚的に隠した `role="status"`(「更新」を押した結果の通知) */
  const refreshStatus = (page: Page) => page.locator('.source-refresh [role="status"]')
  const progress = (page: Page) => page.getByRole('progressbar', { name: '更新中' })
  const REFRESHED = 'データソース詳細を更新しました'

  test('通常: 日時(秒まで・<time>)と「更新」が操作ボタン群の先頭。DOM の順 = Tab の順(日時はフォーカスを受けない)', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:44:30Z') })
    await openDetail(page)

    await expect(updatedAt(page)).toHaveText(/^2026-11-27 10:44:\d{2}$/)
    expect(await updatedAt(page).evaluate((element) => element.tagName)).toBe('TIME')
    await expect(updatedAt(page)).toHaveAttribute('datetime', /^2026-11-27T01:44:\d{2}\.\d{3}Z$/)
    await expect(page.locator('.source-refresh__stamp')).toContainText(/^最終更新 2026-11-27/)
    await expect(page.locator('.source-refresh__stamp')).not.toContainText('成功')
    // 日時は aria-live にしない(自動の変化を読み上げさせない)
    await expect(page.locator('.source-refresh [aria-live]')).toHaveCount(0)
    await expect(page.locator('.page-actions').getByRole('button')).toHaveText([
      '更新',
      '編集',
      'クロール起動',
      '',
    ])
    await expect(refreshButton(page).locator('.v-icon')).toHaveAttribute('aria-hidden', 'true')
    await expect(refreshStatus(page)).toHaveText('')

    await refreshButton(page).focus()
    await page.keyboard.press('Tab')
    await expect(page.getByRole('button', { name: '編集', exact: true })).toBeFocused()
    await page.keyboard.press('Tab')
    await expect(page.getByRole('button', { name: 'クロール起動', exact: true })).toBeFocused()
    await page.keyboard.press('Tab')
    await expect(page.getByRole('button', { name: 'demo-handbook のその他の操作' })).toBeFocused()
    await refreshButton(page).focus()
    await page.keyboard.press('Shift+Tab')
    await expect(
      page.getByRole('navigation', { name: 'パンくず' }).getByRole('link').last(),
    ).toBeFocused()
  })

  test('「更新」: EP-02 を 1 回だけ再取得する。取得中は進行バーだけ(無効・スピナー・文言変更なし)・フォーカスはボタンに残り、押し直しても増えない。成功で日時が新しくなり、通知する', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:44:30Z') })
    const api = await openDetail(page, {
      [DETAIL]: [jsonResponse(sourceDetails.normal()), slowResponse(sourceDetails.normal(), 1500)],
    })
    const button = refreshButton(page)
    const before = await updatedAt(page).innerText()
    expect(api.callCount(DETAIL)).toBe(1)

    await button.click()

    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
    await expect(progress(page)).toBeVisible()
    await expect(button).toBeEnabled()
    await expect(button).toHaveText('更新')
    await expect(button.locator('.v-progress-circular')).toHaveCount(0)
    await expect(button).toBeFocused()
    await expect(refreshStatus(page)).toHaveText('')
    // 取得中の押し直しは、取得を増やさない
    await button.click()
    await button.click()
    await expect(button).toBeFocused()

    await expect(refreshStatus(page)).toHaveText(REFRESHED)
    await expect(progress(page)).toHaveCount(0)
    expect(api.callCount(DETAIL)).toBe(2)
    const after = await updatedAt(page).innerText()
    expect(after > before).toBe(true)
    await expect(button).toBeFocused()
    // 通知は見出しの中の隠した領域で、画面には出ない(スナックバーも出さない)
    await expect(snackbar(page)).toHaveCount(0)
  })

  test('操作の後の再取得でも日時は新しくなるが、「更新」の通知は出さない(自動の再取得は読み上げない)', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:44:30Z') })
    const api = await openDetail(page, {
      [CRAWL_JOBS]: jsonResponse(jobAccepted.crawl(), 202),
    })
    const before = await updatedAt(page).innerText()
    await page.clock.fastForward(60_000)

    await page.getByRole('button', { name: 'クロール起動' }).click()
    await dialog(page, 'dlg-crawl-start').getByRole('button', { name: 'クロールを起動' }).click()
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)

    await expect.poll(async () => (await updatedAt(page).innerText()) > before).toBe(true)
    await expect(refreshStatus(page)).toHaveText('')
  })

  test('再取得に失敗(前回データあり): warning のアラート+前回のデータ。日時は「最終更新(成功)」で変わらず、「更新」は押せる。成功で復帰し、日時が新しくなる', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:44:30Z') })
    const api = await openDetail(page, {
      [DETAIL]: [
        jsonResponse(sourceDetails.normal()),
        apiErrorResponse(500, 'internal_error'),
        jsonResponse(sourceDetails.normal()),
      ],
    })
    const before = await updatedAt(page).innerText()
    await page.clock.fastForward(60_000)

    await refreshButton(page).click()

    const stale = page.getByTestId('s2-state-stale')
    await expect(stale).toContainText('最新の状態を取得できませんでした')
    await expect(page.getByTestId('s2-lock-card')).toBeVisible()
    await expect(page.locator('.source-refresh__stamp')).toContainText(/^最終更新\(成功\)/)
    await expect(updatedAt(page)).toHaveText(before)
    await expect(refreshButton(page)).toBeEnabled()
    // 失敗は通知しない(アラートが読み上げる)
    await expect(refreshStatus(page)).toHaveText('')

    await refreshButton(page).click()

    await expect(stale).toHaveCount(0)
    await expect(page.locator('.source-refresh__stamp')).toContainText(/^最終更新 2026-11-27/)
    await expect(page.locator('.source-refresh__stamp')).not.toContainText('成功')
    await expect.poll(async () => (await updatedAt(page).innerText()) > before).toBe(true)
    await expect(refreshStatus(page)).toHaveText(REFRESHED)
    expect(api.callCount(DETAIL)).toBe(3)
  })

  test('初回の読み込み中: 日時なし・「更新」あり(押しても二重に取得しない)。編集・クロール起動は出さない', async ({
    page,
  }) => {
    const api = await openDetail(page, { [DETAIL]: hangResponse() })

    await expect(page.getByTestId('s2-state-loading')).toBeVisible()
    await expect(updatedAt(page)).toHaveCount(0)
    await expect(page.locator('.page-actions').getByRole('button')).toHaveText(['更新'])

    await refreshButton(page).click()
    await expect(refreshButton(page)).toBeFocused()
    expect(api.callCount(DETAIL)).toBe(1)
  })

  test('エラー(データなし): 日時なし・「更新」あり。カード内の「再試行」と同じ再取得。成功すると日時が出て、通知する', async ({
    page,
  }) => {
    const api = await openDetail(page, {
      [DETAIL]: [apiErrorResponse(500, 'internal_error'), jsonResponse(sourceDetails.normal())],
    })

    await expect(page.getByTestId('s2-state-error')).toBeVisible()
    await expect(updatedAt(page)).toHaveCount(0)
    await expect(page.locator('.page-actions').getByRole('button')).toHaveText(['更新'])

    await refreshButton(page).click()

    await expect(page.getByTestId('s2-lock-card')).toBeVisible()
    await expect(updatedAt(page)).toBeVisible()
    await expect(refreshStatus(page)).toHaveText(REFRESHED)
    expect(api.callCount(DETAIL)).toBe(2)
  })

  test('エラー(データなし)の「再試行」は、通知しない(「更新」を押した結果だけを通知する)', async ({
    page,
  }) => {
    await openDetail(page, {
      [DETAIL]: [apiErrorResponse(500, 'internal_error'), jsonResponse(sourceDetails.normal())],
    })

    await page.getByRole('button', { name: '再試行' }).click()

    await expect(page.getByTestId('s2-lock-card')).toBeVisible()
    await expect(refreshStatus(page)).toHaveText('')
  })

  test('見つからない(404): 日時も「更新」も出さない(一覧へ戻る導線だけ)', async ({ page }) => {
    await openDetail(page, { [DETAIL]: apiErrorResponse(404, 'source_config_not_found') })

    await expect(page.getByTestId('s2-state-notfound')).toBeVisible()
    await expect(updatedAt(page)).toHaveCount(0)
    await expect(page.locator('.page-actions')).toHaveCount(0)
    await expect(page.getByRole('button', { name: '更新', exact: true })).toHaveCount(0)
  })

  test('削除中のデータソースが「更新」で消えた(404): 「見つかりません」に移り、日時・更新を消す', async ({
    page,
  }) => {
    await openDetail(page, {
      [DETAIL]: [
        jsonResponse(sourceDetails.deletingFailed()),
        apiErrorResponse(404, 'source_config_not_found'),
      ],
    })
    // 削除中: 日時・更新とも出す
    await expect(updatedAt(page)).toBeVisible()
    await expect(page.locator('.page-actions').getByRole('button')).toHaveText([
      '更新',
      '削除を再実行',
    ])

    await refreshButton(page).click()

    await expect(page.getByTestId('s2-state-notfound')).toBeVisible()
    await expect(updatedAt(page)).toHaveCount(0)
    await expect(page.locator('.page-actions')).toHaveCount(0)
    await expect(refreshStatus(page)).toHaveCount(0)
  })

  test('自動更新・フォーカスの復帰・再接続では再取得しない(開いたとき・操作の後・「更新」だけ)', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:44:30Z') })
    const api = await openDetail(page)
    await expect(updatedAt(page)).toBeVisible()

    await page.clock.fastForward(600_000)
    await page.evaluate(() => {
      // TanStack Query の focusManager は `window` の `visibilitychange` を聞く(`document` で bubbles なしだと届かない)
      Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'hidden' })
      window.dispatchEvent(new Event('visibilitychange'))
      Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' })
      window.dispatchEvent(new Event('visibilitychange'))
      window.dispatchEvent(new Event('focus'))
      window.dispatchEvent(new Event('offline'))
      window.dispatchEvent(new Event('online'))
    })
    await page.clock.fastForward(600_000)
    // 要求が出ていれば、ここまでに届いている(実際の通信を 1 往復させてから数える)
    await page.request.get(page.url())

    expect(api.callCount(DETAIL)).toBe(1)
  })

  for (const width of [375, 768, 1280]) {
    test(`幅 ${width}px: 日時は折り返さず「更新」と同じ行。横スクロールがない。600px 未満は「更新」も高さ 44px`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 800 })
      await openDetail(page)

      const stamp = await page.locator('.source-refresh__stamp').boundingBox()
      const button = await refreshButton(page).boundingBox()
      const heading = await page.getByRole('heading', { level: 1 }).boundingBox()
      if (stamp === null || button === null || heading === null) throw new Error('要素が見えません')
      // 1 行(12px の行高 1.5 = 18px 前後。2 行なら 36px)
      expect(stamp.height).toBeLessThan(24)
      // 日時と「更新」は、同じ行の中央でそろう
      expect(Math.abs(stamp.y + stamp.height / 2 - (button.y + button.height / 2))).toBeLessThan(2)
      // 「編集」と同じ高さ(既定 36px。600px 未満は 44px)
      expect(button.height).toBeGreaterThanOrEqual(width < 600 ? 44 : 36)
      // 日時は「更新」の左
      expect(stamp.x + stamp.width).toBeLessThanOrEqual(button.x)
      if (width === 1280) {
        // 1280px では見出し(識別子)と同じ行
        expect(button.y).toBeLessThan(heading.y + heading.height)
      }
      if (width < 600) {
        // 狭いときは、「最終更新+更新」が 1 行目、「編集」「クロール起動」「⋮」が 2 行目
        const edit = await page.getByRole('button', { name: '編集', exact: true }).boundingBox()
        if (edit === null) throw new Error('「編集」が見えません')
        expect(edit.y).toBeGreaterThanOrEqual(button.y + button.height)
      }
      await expectNoHorizontalOverflow(page, `S2(${width}px)`)
    })

    test(`幅 ${width}px: 操作ボタン群(更新・編集・クロール起動・⋮)は同じ高さ(36px。600px 未満は 44px)で、同じ行の上端がそろう`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 800 })
      await openDetail(page)

      const buttons = page.locator('.page-actions .v-btn')
      await expect(buttons).toHaveCount(4)
      const boxes = await buttons.evaluateAll((elements) =>
        elements.map((element) => {
          const { x, y, width, height } = element.getBoundingClientRect()
          return { x, y, width, height }
        }),
      )
      const expectedHeight = width < 600 ? 44 : 36
      for (const box of boxes) expect(box.height).toBe(expectedHeight)
      // ⋮ は正方形(36×36。600px 未満は 44×44)
      expect(boxes[3]?.width).toBe(expectedHeight)
      // 同じ行に並んだボタンは、上端がそろう(アイコンだけのボタンが大きいと、他のボタンが縦にずれる)
      const sameRowTops = boxes.filter((box) => Math.abs(box.y - (boxes[1]?.y ?? 0)) < 20)
      expect(sameRowTops.length).toBeGreaterThanOrEqual(3)
      for (const box of sameRowTops) expect(box.y).toBe(boxes[1]?.y)
    })
  }

  for (const width of [375, 1280]) {
    test(`幅 ${width}px・長い識別子: 操作ボタン群ごと折り返し、横スクロールがない`, async ({
      page,
    }) => {
      const longId = 'demo-very-long-source-identifier-for-the-wrapping-check-0123456789'
      await page.setViewportSize({ width, height: 800 })
      await mockApi(page, {
        'GET /meta': jsonResponse(meta.noDashboards()),
        [`GET /sources/${longId}` as ApiRouteKey]: jsonResponse({
          ...sourceDetails.normal(),
          source_id: longId,
        }),
      })
      await page.goto(`sources/${longId}`)
      await expect(page.getByTestId('s2-lock-card')).toBeVisible()

      const stamp = await page.locator('.source-refresh__stamp').boundingBox()
      const button = await refreshButton(page).boundingBox()
      if (stamp === null || button === null) throw new Error('要素が見えません')
      expect(stamp.height).toBeLessThan(24)
      expect(stamp.x + stamp.width).toBeLessThanOrEqual(button.x)
      await expectNoHorizontalOverflow(page, `S2(長い識別子・${width}px)`)
    })
  }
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
      [RELEASE_LOCK]: jsonResponse(releaseLockResponses.releasedOrphan()),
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
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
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

  test('リース切れで、ジョブの期限が読めない(lease_expires_at=null): 「期限を確認できません(期限切れ)」。日時を書かず、解放はできる', async ({
    page,
  }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.leaseExpiredWithoutExpiry()) })
    const card = page.getByTestId('s2-lock-card')

    await expect(card).toContainText('止まったジョブのロックが残っています')
    await expect(card).toContainText('リース期限: 期限を確認できません(期限切れ)')
    await expect(card.getByRole('button', { name: 'ロックを解放…' })).toBeEnabled()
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

  for (const [name, response, title, link] of [
    [
      'held_delete(リース期限内の削除ジョブ)',
      lockRefusals.releaseInUseDelete(),
      '削除ジョブが実行中です',
      'ジョブを表示',
    ],
    [
      'just_acquired(取得直後)',
      lockRefusals.releaseInUseJustAcquired(),
      'ロックを取得した直後です',
      null,
    ],
    [
      'unknown(状態を読めない)',
      lockRefusals.releaseInUseUnknown(),
      'ロックの状態を確認できません',
      null,
    ],
  ] as const) {
    test(`409 lock_in_use(${name}): 開いたまま、理由を断定しすぎず、解放はされない`, async ({
      page,
    }) => {
      const api = await openWithLock(page, 'lease_expired', { [RELEASE_LOCK]: response })
      await page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }).click()
      const dlg = dialog(page, 'dlg-lock-release')
      await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

      await dlg.getByRole('button', { name: 'ロックを解放' }).click()

      await expect(dlg.getByRole('alert')).toContainText(`解放できませんでした: ${title}`)
      await expect(dlg.getByRole('alert').getByRole('link')).toHaveText(link === null ? [] : [link])
      await expect(dlg).toBeVisible()
      await expect(snackbar(page)).toHaveCount(0)
      expect(api.callCount(RELEASE_LOCK)).toBe(1)
    })
  }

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

  test('操作後の再取得が 404 になると「見つかりません」を出し、前回のデータに基づく操作・状態タグ・ロック解放を残さない', async ({
    page,
  }) => {
    await openDetail(page, {
      [DETAIL]: [
        jsonResponse(sourceDetails.withLock('orphan')),
        apiErrorResponse(404, 'source_config_not_found'),
      ],
      [CRAWL_JOBS]: lockRefusals.orphan(),
    })
    await expect(page.getByTestId('s2-lock-card')).toContainText('孤児ロック')
    await expect(page.getByRole('heading', { level: 1 })).toContainText('成功')

    await page.getByRole('button', { name: 'クロール起動' }).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('button', { name: 'クロールを起動' }).click()
    await expect(dlg.getByRole('alert')).toBeVisible()
    await dlg.getByRole('button', { name: '閉じる' }).click()

    await expect(page.getByTestId('s2-state-notfound')).toBeVisible()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('demo-handbook')
    await expect(page.locator('.page-actions')).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'ロックを解放…' })).toHaveCount(0)
    await expect(page.getByTestId('s2-lock-card')).toHaveCount(0)
  })

  test('実行中のジョブが保持(held_crawl): 解放の入口はなく、取消の案内と「ジョブを表示」を出す', async ({
    page,
  }) => {
    await openWithLock(page, 'held_crawl')

    const card = page.getByTestId('s2-lock-card')
    await expect(card).toContainText('実行中のジョブのロックは解放できません')
    await expect(card.getByRole('link', { name: 'ジョブを表示' })).toBeVisible()
    await expect(card.getByRole('button', { name: 'ロックを解放…' })).toHaveCount(0)
  })

  test('DLG-1 が孤児ロックで拒否されると、S2 のロック状態を再取得して更新する(実態への追従)。「ロック状態を確認」を押すとダイアログが閉じる', async ({
    page,
  }) => {
    const api = await openDetail(page, {
      [DETAIL]: [
        jsonResponse(sourceDetails.normal()),
        jsonResponse(sourceDetails.withLock('orphan')),
      ],
      [CRAWL_JOBS]: lockRefusals.orphan(),
    })
    const lockCard = page.getByTestId('s2-lock-card')
    await expect(lockCard).toContainText('ロックはありません')

    await page.getByRole('button', { name: 'クロール起動' }).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText('動いているジョブのないロックが残っています')
    await expect(lockCard).toContainText('孤児ロック')
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
    await dlg.getByRole('link', { name: 'ロック状態を確認' }).click()
    await expect(dlg).toBeHidden()
  })
})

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
