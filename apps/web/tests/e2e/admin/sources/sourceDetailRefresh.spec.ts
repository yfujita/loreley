// S2 の「最終更新+更新」の E2E(API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。
import type { Page } from '@playwright/test'

import { apiErrorResponse, hangResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { jobAccepted } from '../../../support/admin/fixtures/jobs'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceDetails } from '../../../support/admin/fixtures/sources'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import { mockApi, type ApiRouteKey } from '../../../support/admin/mockApi'
import { CRAWL_JOBS, DETAIL, dialog, openDetail, snackbar } from './sourcesHelpers'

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
