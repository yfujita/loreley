// ユーザー管理(認証の画面仕様 5 章): ナビから一覧へ移り、登録・閲覧範囲の変更・仮パスワードの設定をする。
import type { Page } from '@playwright/test'

import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceList } from '../../../support/admin/fixtures/sources'
import { guestOf, userList, userOf } from '../../../support/admin/fixtures/users'
import { mockApi, type MockApiTable } from '../../../support/admin/mockApi'
import { expect, test } from '../../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'

const snackbar = (page: Page, text: string) => page.getByText(text)

function setUp(page: Page, table: MockApiTable = {}) {
  return mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    'GET /users': jsonResponse(userList.normal()),
    'GET /users/tanaka': jsonResponse(userOf()),
    ...table,
  })
}

test('ナビの「ユーザー」から一覧を開き、ユーザーを登録する', async ({ page }) => {
  const api = await setUp(page, { 'POST /users': jsonResponse(userOf(), 201) })
  await page.goto('users')
  await expect(page.getByRole('link', { name: 'ユーザー', exact: true })).toHaveAttribute(
    'aria-current',
    'page',
  )
  await expect(page.getByTestId('u1-row-admin')).toContainText('(自分)')

  await page.getByRole('button', { name: 'ユーザーを登録' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('ユーザーを登録')
  await page.getByRole('textbox', { name: 'ユーザー名' }).fill('tanaka')
  await page.getByRole('textbox', { name: '仮パスワード' }).fill('temporary-pass-1')
  await page.getByRole('radio', { name: /^管理者/ }).check()
  await page.getByRole('checkbox', { name: 'demo-handbook' }).check()
  await page.getByRole('button', { name: '登録', exact: true }).click()

  await expect(snackbar(page, 'ユーザー「tanaka」を登録しました')).toBeVisible()
  await expect(page.getByTestId('u1-users-table')).toBeVisible()
  expect(api.requests.find((request) => request.method === 'POST')?.bodyJson).toEqual({
    username: 'tanaka',
    password: 'temporary-pass-1',
    role: 'admin',
    source_access: { mode: 'selected', source_ids: ['demo-handbook'] },
  })
})

test('入力に誤りがあれば、エラー要約にフォーカスする', async ({ page }) => {
  await setUp(page)
  await page.goto('users/new')

  await page.getByRole('button', { name: '登録', exact: true }).click()

  const summary = page.getByRole('alert').filter({ hasText: 'ユーザー名を入力してください' })
  await expect(summary).toBeFocused()
  await expect(summary.getByRole('link')).toHaveCount(2)
})

test('閲覧範囲を「すべて」にして保存し、他の管理者と競合したら読み直す', async ({ page }) => {
  const api = await setUp(page, {
    'GET /users/tanaka': [
      jsonResponse(userOf()),
      jsonResponse(userOf({ role: 'admin', version: 'v2' })),
    ],
    'PUT /users/tanaka': [
      apiErrorResponse(409, 'version_conflict'),
      jsonResponse(userOf({ version: 'v3' })),
    ],
  })
  await page.goto('users/tanaka')

  await page.getByRole('radio', { name: /^すべてのデータソース/ }).check()
  await page.getByRole('button', { name: '保存', exact: true }).click()
  await expect(page.getByTestId('u3-alert')).toContainText('ほかの管理者が')
  await expect(page.getByTestId('u3-alert').locator('..')).toBeFocused()
  await expect(page.getByTestId('user-form-submit')).toBeDisabled()

  await page.getByRole('button', { name: '最新の内容を読み込む' }).click()
  await expect(page.getByRole('radio', { name: /^管理者/ })).toBeChecked()
  await expect(page.getByRole('heading', { level: 1 })).toBeFocused()
  await page.getByRole('button', { name: '保存', exact: true }).click()

  await expect(snackbar(page, 'ユーザー「tanaka」を保存しました')).toBeVisible()
  expect(api.requests.filter((request) => request.method === 'PUT').at(-1)?.bodyJson).toMatchObject(
    {
      role: 'admin',
      version: 'v2',
    },
  )
})

test('仮パスワードを設定する。閉じると、開いたボタンにフォーカスが戻る', async ({ page }) => {
  const api = await setUp(page, {
    'PUT /users/tanaka/password': jsonResponse(userOf({ version: 'v2' })),
  })
  await page.goto('users/tanaka')
  const opener = page.getByRole('button', { name: '仮パスワードを設定' })

  await opener.click()
  const dialog = page.getByTestId('dlg-user-password')
  const input = dialog.getByRole('textbox', { name: '仮パスワード' })
  await expect(input).toBeFocused()
  await expect(dialog.getByRole('button', { name: '設定', exact: true })).toBeDisabled()
  await input.fill('temporary-pass-2')
  await input.press('Enter')

  await expect(snackbar(page, '仮パスワードを設定しました')).toBeVisible()
  await expect(dialog).toBeHidden()
  await expect(opener).toBeFocused()
  expect(api.callCount('PUT /users/tanaka/password')).toBe(1)
})

test('自分の編集では、ロール・有効・仮パスワードの設定を変えられない', async ({ page }) => {
  await setUp(page, {
    'GET /users/admin': jsonResponse(
      userOf({ username: 'admin', role: 'admin', source_access: { mode: 'all', source_ids: [] } }),
    ),
  })
  await page.goto('users/admin')

  await expect(page.getByRole('radio', { name: /^一般/ })).toBeDisabled()
  await expect(page.getByRole('switch', { name: 'このユーザーを有効にする' })).toBeDisabled()
  await expect(page.getByRole('button', { name: '仮パスワードを設定' })).toBeDisabled()
})

for (const width of [1280, 839, 320]) {
  test(`幅 ${width}px: 64 文字のユーザー名でも、横スクロールしない`, async ({ page }) => {
    const longName = 'a'.repeat(64)
    await setUp(page, {
      'GET /users': jsonResponse({ items: [userOf({ username: longName })] }),
      [`GET /users/${longName}`]: jsonResponse(userOf({ username: longName })),
    })
    await page.setViewportSize({ width, height: 720 })

    await page.goto('users')
    await expect(page.getByTestId(`u1-row-${longName}`)).toBeVisible()
    await expectNoHorizontalOverflow(page)

    await page.getByRole('link', { name: longName }).click()
    await expect(page.getByTestId('u3-form')).toBeVisible()
    await expectNoHorizontalOverflow(page)
  })
}

test('有効化待ちの guest を一覧から開き、有効にして保存する', async ({ page }) => {
  const waiting = guestOf({ enabled: false, needs_public_approval: true })
  const api = await setUp(page, {
    'GET /users': jsonResponse({ items: [waiting, userOf()] }),
    'GET /users/guest': jsonResponse(waiting),
    'PUT /users/guest': jsonResponse(guestOf()),
  })
  await page.goto('users')
  await expect(page.getByTestId('u1-row-guest')).toContainText('有効化待ち')
  await expect(page.getByTestId('u1-row-guest')).toContainText('(未ログインの利用者)')

  await page.getByRole('link', { name: 'guest', exact: true }).click()
  await expect(page.getByTestId('u3-guest-approval')).toContainText('改めて有効にするまで')
  await expect(page.getByRole('button', { name: '仮パスワードを設定' })).toHaveCount(0)
  await expect(page.getByRole('radio', { name: /^一般/ })).toHaveCount(0)
  const enabled = page.getByRole('switch', { name: 'ログインなしの利用を有効にする' })
  await expect(enabled).not.toBeChecked()

  await enabled.check()
  await expect(page.getByText('オンの間は、この画面を開ける人なら誰でも')).toBeVisible()
  await page.getByRole('button', { name: '保存', exact: true }).click()

  await expect(snackbar(page, 'ユーザー「guest」を保存しました')).toBeVisible()
  expect(api.requests.find((request) => request.method === 'PUT')?.bodyJson).toMatchObject({
    role: 'user',
    enabled: true,
  })
})

test('データソースの一覧を読めない間は、guest を有効にして保存できない', async ({ page }) => {
  await setUp(page, {
    'GET /sources': apiErrorResponse(503, 'unavailable'),
    'GET /users/guest': jsonResponse(guestOf({ enabled: false })),
  })
  await page.goto('users/guest')
  const save = page.getByRole('button', { name: '保存', exact: true })

  await page.getByRole('switch', { name: 'ログインなしの利用を有効にする' }).check()

  await expect(save).toBeDisabled()
  await expect(save).toHaveAccessibleDescription(
    '閲覧の範囲を確かめられるまで、有効にして保存できません。',
  )
  await page.getByRole('switch', { name: 'ログインなしの利用を有効にする' }).uncheck()
  await expect(save).toBeEnabled()
})

for (const width of [1280, 320]) {
  test(`幅 ${width}px: guest の案内があっても、横スクロールしない`, async ({ page }) => {
    const waiting = guestOf({ enabled: false, needs_public_approval: true })
    await setUp(page, {
      'GET /users': jsonResponse({ items: [waiting] }),
      'GET /users/guest': jsonResponse(waiting),
    })
    await page.setViewportSize({ width, height: 720 })

    await page.goto('users')
    await expect(page.getByTestId('u1-row-guest')).toBeVisible()
    await expectNoHorizontalOverflow(page)

    await page.getByRole('link', { name: 'guest', exact: true }).click()
    await page.getByRole('switch', { name: 'ログインなしの利用を有効にする' }).check()
    await expectNoHorizontalOverflow(page)
  })
}
