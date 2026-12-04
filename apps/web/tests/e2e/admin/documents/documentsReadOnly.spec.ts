// X1 文書の確認の E2E(API はモック。documents 1〜11 章・E 5.5・5.6)。読み取り専用であることを確かめる。
import { expect, test } from '../../../support/shared/e2eTest'
import { documentRequests, openDocuments, tab } from './documentsHelpers'

test.describe('X1: 読み取り専用(documents 1 章)', () => {
  test('データを変更する操作はない(更新ボタンは再取得だけ)。GET 以外の API を呼ばない', async ({
    page,
  }) => {
    const api = await openDocuments(page)

    await page.getByRole('button', { name: '更新' }).click()
    await expect.poll(() => documentRequests(api).length).toBeGreaterThanOrEqual(2)
    expect(api.requests.every((request) => request.method === 'GET')).toBe(true)
    await expect(page.locator('.page-actions')).toHaveCount(0)
  })

  test('初期表示で二重に取得しない(表の @update:options の初期発火を使わない。FARC-U-2)。タブを切り替えた取得も 1 回', async ({
    page,
  }) => {
    const api = await openDocuments(page)
    await page.waitForTimeout(300)
    expect(documentRequests(api)).toHaveLength(1)

    await tab(page, /^抽出失敗/).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    await page.waitForTimeout(300)
    expect(documentRequests(api)).toHaveLength(2)
  })

  test('更新ボタンは手動のみ。自動更新・フォーカスでの再取得はしない', async ({ page }) => {
    const api = await openDocuments(page)
    const before = documentRequests(api).length

    await page.evaluate(() => window.dispatchEvent(new Event('focus')))
    await page.waitForTimeout(300)
    expect(documentRequests(api).length).toBe(before)
  })
})
