// O1 のリクエスト送信タブの E2E(API はモック。opensearch v0.2・E 5.5・6.8・7.8)。
// 実ブラウザでの、送信 → 結果の表示(200 JSON・_cat のテキスト・OpenSearch の 404・400・503)・タブの URL・
// 本文の領域のキーボード操作を確認する。クラスタ状態タブは opensearch.spec.ts が確認する。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  fieldErrorsResponse,
  hangResponse,
  jsonResponse,
  networkErrorResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { dashboard } from '../../../support/admin/fixtures/dashboard'
import { meta } from '../../../support/admin/fixtures/meta'
import { opensearch, opensearchRequest } from '../../../support/admin/fixtures/opensearch'
import { mockApi, type MockApi } from '../../../support/admin/mockApi'

const SEND = 'POST /opensearch/request'

async function openRequestTab(
  page: Page,
  responder: Parameters<MockApi['respond']>[1] = jsonResponse(opensearchRequest.health()),
  path = 'opensearch?tab=request',
): Promise<MockApi> {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /opensearch/cluster': jsonResponse(opensearch.many()),
    'GET /dashboard': jsonResponse(dashboard.allNormal()),
    [SEND]: responder,
  })
  await page.goto(path)
  return api
}

const methodSelect = (page: Page) => page.getByRole('combobox', { name: 'メソッド' })
const pathInput = (page: Page) => page.getByRole('textbox', { name: 'パス' })
const bodyInput = (page: Page) => page.getByRole('textbox', { name: 'リクエスト本文' })
const runButton = (page: Page) => page.getByRole('button', { name: /^実行/ })
const result = (page: Page) => page.getByTestId('o1-request-result')
const output = (page: Page) => page.getByTestId('o1-request-output')
const status = (page: Page) => page.getByTestId('o1-request-status')

test.describe('タブと URL', () => {
  test('?tab=request で開くとリクエスト送信タブ。クラスタ状態は取得しない。切り替えると取得して ?tab を外す', async ({
    page,
  }) => {
    const api = await openRequestTab(page)

    await expect(page.getByRole('tab', { name: 'リクエスト送信' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    await expect(page.getByRole('heading', { level: 2, name: 'リクエスト' })).toBeVisible()
    expect(api.callCount('GET /opensearch/cluster')).toBe(0)
    await expect(page.getByRole('button', { name: '更新', exact: true })).toHaveCount(0)

    await page.getByRole('tab', { name: 'クラスタ状態' }).click()

    await expect(page.getByTestId('o1-cluster')).toBeVisible()
    await expect(page).toHaveURL(/\/opensearch$/)
    expect(api.callCount('GET /opensearch/cluster')).toBe(1)

    await page.goBack()
    await expect(page).toHaveURL(/tab=request/)
    await expect(runButton(page)).toBeVisible()
  })

  test('矢印キーでタブを移動すると同時に切り替わる。未知の tab はクラスタ状態に正規化される', async ({
    page,
  }) => {
    await openRequestTab(page, undefined, 'opensearch?tab=unknown')

    await expect(page).toHaveURL(/\/opensearch$/)
    await page.getByRole('tab', { name: 'クラスタ状態' }).focus()
    await page.keyboard.press('ArrowRight')

    await expect(page.getByRole('tab', { name: 'リクエスト送信' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    await expect(page).toHaveURL(/tab=request/)
  })
})

test.describe('送信と結果', () => {
  test('200 JSON: 整形した本文・ステータス・送信したリクエスト。送信値は 3 項目', async ({
    page,
  }) => {
    const api = await openRequestTab(page)

    await pathInput(page).fill('/_cluster/health')
    await runButton(page).click()

    await expect(status(page)).toHaveText('200 成功')
    await expect(output(page)).toContainText('"cluster_name": "demo-cluster"')
    await expect(result(page)).toContainText('GET /_cluster/health')
    expect(api.requests.filter((request) => request.method === 'POST')[0]!.bodyJson).toEqual({
      method: 'GET',
      path: '/_cluster/health',
      body: null,
    })
    // 本文の領域はキーボードで届き、フォーカスの輪が見える
    await runButton(page).focus()
    await page.keyboard.press('Tab')
    await expect(output(page)).toBeFocused()
    const outline = await output(page).evaluate((element) => getComputedStyle(element).outlineStyle)
    expect(outline).not.toBe('none')
  })

  test('_cat のテキストは整形せずそのまま。HEAD は本文なし(本文欄は無効)', async ({ page }) => {
    const api = await openRequestTab(page, jsonResponse(opensearchRequest.catIndices()))

    await pathInput(page).fill('/_cat/indices?v')
    await runButton(page).click()
    await expect(output(page).locator('pre')).toContainText('health status index')

    api.respond(SEND, jsonResponse(opensearchRequest.head()))
    // キーボードで選ぶ(入力要素は Vuetify の `.v-field__input` に覆われ、マウスでは押せない)
    await methodSelect(page).focus()
    await page.keyboard.press('ArrowDown')
    // 選択肢は GET・HEAD の 2 つだけ
    await expect(page.getByRole('option')).toHaveText(['GET', 'HEAD'])
    await page.keyboard.press('ArrowDown')
    await page.keyboard.press('Enter')
    await expect(methodSelect(page)).toHaveValue('HEAD')
    await expect(bodyInput(page)).toBeDisabled()
    await runButton(page).click()

    await expect(output(page)).toHaveText('HEAD の応答には本文がありません。')
  })

  test('OpenSearch の 404 は失敗ではなく通常の結果(補足の文つき)', async ({ page }) => {
    await openRequestTab(page, jsonResponse(opensearchRequest.notFound()))

    await pathInput(page).fill('/missing/_search')
    await runButton(page).click()

    await expect(status(page)).toHaveText('404 クライアントエラー')
    await expect(result(page)).toContainText('OpenSearch が返した応答です')
    await expect(output(page)).toContainText('index_not_found_exception')
    await expect(page.getByTestId('o1-request-state-error')).toHaveCount(0)
  })

  test('実行中は二重に送れない(ボタンは aria-disabled の「実行中…」)', async ({ page }) => {
    const api = await openRequestTab(page, hangResponse())

    await pathInput(page).fill('/_cluster/health')
    await runButton(page).click()

    await expect(runButton(page)).toHaveAttribute('aria-disabled', 'true')
    await expect(runButton(page)).toHaveText('実行中…')
    await runButton(page).click({ force: true })
    expect(api.callCount(SEND)).toBe(1)
  })
})

test.describe('エラー', () => {
  test('入力の確認: パスが空なら送らず、エラー要約にフォーカスする。要約のリンクで欄へ移る', async ({
    page,
  }) => {
    const api = await openRequestTab(page)

    await runButton(page).click()

    const summary = page.getByTestId('o1-request-errors')
    await expect(summary).toBeFocused()
    await expect(summary).toContainText('パス: パスを入力してください')
    expect(api.callCount(SEND)).toBe(0)
    await summary.getByRole('link').first().click()
    await expect(pathInput(page)).toBeFocused()
  })

  test('サーバーの 400 は入力欄のエラー。details のない 400 は要約だけ', async ({ page }) => {
    const api = await openRequestTab(
      page,
      fieldErrorsResponse([{ field: 'path', reason: 'format' }]),
    )

    await pathInput(page).fill('/ok')
    await runButton(page).click()
    await expect(page.locator('.form-field__error')).toHaveText(
      'パスは「/」から始めて入力してください(例: /_cluster/health)',
    )
    await expect(page.getByTestId('o1-request-errors')).toBeFocused()

    api.respond(SEND, apiErrorResponse(400, 'invalid_request'))
    await pathInput(page).fill('/ok2')
    await runButton(page).click()
    await expect(page.getByTestId('o1-request-errors')).toContainText('1 MiB 以内か確認')
    await expect(page.locator('.form-field__error')).toHaveCount(0)
  })

  test('503・通信断: 結果カードのエラーブロック。再試行ボタンなし、入力は残る', async ({
    page,
  }) => {
    const api = await openRequestTab(
      page,
      apiErrorResponse(503, 'unavailable', { retryable: true }),
    )

    await pathInput(page).fill('/_cluster/health')
    await runButton(page).click()
    const block = page.getByTestId('o1-request-state-error')
    await expect(block).toContainText('リクエストを送信できません')
    await expect(block.getByRole('button', { name: '再試行' })).toHaveCount(0)
    await expect(block.getByRole('link', { name: 'ダッシュボードを開く' })).toBeVisible()
    await expect(pathInput(page)).toHaveValue('/_cluster/health')

    // `respond` は呼び出し回数を数え直すので、通信断の送信は 1 回目になる
    api.respond(SEND, networkErrorResponse())
    await runButton(page).click()
    await expect.poll(() => api.callCount(SEND)).toBe(1)
    await expect(block).toBeVisible()
    await expect(page.getByText('結果不明')).toHaveCount(0)
  })
})

test.describe('保持', () => {
  test('タブを往復しても、入力と結果が残る', async ({ page }) => {
    await openRequestTab(page)
    await pathInput(page).fill('/_cluster/health')
    await runButton(page).click()
    await expect(status(page)).toBeVisible()

    await page.getByRole('tab', { name: 'クラスタ状態' }).click()
    await expect(page.getByTestId('o1-cluster')).toBeVisible()
    await page.getByRole('tab', { name: 'リクエスト送信' }).click()

    await expect(pathInput(page)).toHaveValue('/_cluster/health')
    await expect(status(page)).toHaveText('200 成功')
  })
})

test.describe('幅 375px(600px 未満)', () => {
  test('フォーム・補足文・結果の余白は 12px(UI 仕様 4 章)。ページ全体は横にスクロールしない', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openRequestTab(page)
    await pathInput(page).fill('/_cluster/health')
    await runButton(page).click()
    await expect(status(page)).toBeVisible()

    const paddings = await page.evaluate(() => {
      const read = (selector: string) => {
        const style = getComputedStyle(document.querySelector(selector)!)
        return { padding: style.padding, gap: style.rowGap }
      }
      return {
        form: read('.o1-request__form'),
        row: read('.o1-request__row'),
        intro: read('.o1-request__intro'),
        resultBody: read('.o1-request__result-body'),
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
      }
    })
    expect(paddings.form).toEqual({ padding: '12px', gap: '12px' })
    expect(paddings.row.gap).toBe('12px')
    expect(paddings.intro.padding).toBe('12px 12px 0px')
    expect(paddings.resultBody.padding).toBe('12px')
    expect(paddings.scrollWidth).toBeLessThanOrEqual(paddings.clientWidth)
  })
})
