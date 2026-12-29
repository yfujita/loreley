import { mockAuthApi } from '../../support/account/mockApi'
import { expect, test } from '../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../support/shared/layout'
import { expectReloadWhenRestored } from '../../support/shared/pageRestore'

const TOKEN = {
  token_id: 't1',
  name: 'Claude Code',
  created_at: '2026-12-29T00:00:00Z',
  expires_at: '2027-03-29T00:00:00Z',
}
const ISSUED = { ...TOKEN, token: `lrly_${'a'.repeat(43)}` }

test.use({ permissions: ['clipboard-read', 'clipboard-write'] })

test('発行してコピーし、閉じると「発行」に戻ってトークンは消える', async ({ page }) => {
  const api = await mockAuthApi(page, {
    'GET /tokens': { body: { items: [] } },
    'POST /tokens': { status: 201, body: ISSUED },
  })
  await page.goto('tokens')
  await expect(page.getByText('API トークンはまだありません')).toBeVisible()

  api.set('GET /tokens', { body: { items: [TOKEN] } })
  await page.getByLabel('名前').fill('Claude Code')
  await page.getByRole('button', { name: '発行', exact: true }).click()

  const dialog = page.getByRole('dialog', { name: 'API トークンを発行しました' })
  await expect(dialog.getByLabel('トークン', { exact: true })).toHaveValue(ISSUED.token)
  await dialog.getByRole('button', { name: 'トークンをコピー' }).click()
  await expect(dialog.getByRole('button', { name: 'トークンをコピー' })).toHaveText(
    'コピーしました',
  )
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(ISSUED.token)
  // 警告つきのダイアログは、Esc では閉じない。
  await page.keyboard.press('Escape')
  await expect(dialog).toBeVisible()

  await dialog.getByRole('button', { name: '閉じる' }).click()
  await expect(dialog).toBeHidden()
  await expect(page.getByRole('button', { name: '発行', exact: true })).toBeFocused()
  await expect(page.getByRole('listitem').filter({ hasText: 'Claude Code' })).toBeVisible()
})

test('削除すると一覧から消え、見出しへ移る', async ({ page }) => {
  const api = await mockAuthApi(page, {
    'GET /tokens': { body: { items: [TOKEN] } },
    'DELETE /tokens/t1': { status: 204 },
  })
  await page.goto('tokens')

  await page.getByRole('button', { name: '削除(Claude Code)' }).click()
  api.set('GET /tokens', { body: { items: [] } })
  await page
    .getByRole('dialog', { name: 'API トークン「Claude Code」を削除' })
    .getByRole('button', { name: '削除' })
    .click()

  await expect(page.getByText('API トークンはまだありません')).toBeVisible()
  await expect(page.getByRole('heading', { name: '発行済みのトークン' })).toBeFocused()
})

for (const width of [1280, 600, 320]) {
  test(`幅 ${width}px: 長い名前でも横スクロールがない`, async ({ page }) => {
    await page.setViewportSize({ width, height: 640 })
    await mockAuthApi(page, {
      'GET /tokens': { body: { items: [{ ...TOKEN, name: 'n'.repeat(100) }] } },
    })
    await page.goto('tokens')

    await expect(page.getByRole('listitem')).toBeVisible()
    await expectNoHorizontalOverflow(page)
  })
}

test('「戻る」で画面がメモリごと復元されたら、読み直す', async ({ page }) => {
  await mockAuthApi(page, { 'GET /tokens': { body: { items: [] } } })
  await page.goto('tokens')
  await expect(page.getByText('API トークンはまだありません')).toBeVisible()

  await expectReloadWhenRestored(page)
})
