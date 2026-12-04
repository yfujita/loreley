// S1 データソース一覧の E2E(API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。
import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { sourceDetails, sourceList, sourceListOf } from '../../../support/admin/fixtures/sources'
import { DETAIL, crawlButton, openSources } from './sourcesHelpers'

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
