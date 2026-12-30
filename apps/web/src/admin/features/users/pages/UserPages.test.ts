// U1 一覧・U2 登録・U3 編集と仮パスワードの設定(認証の画面仕様 5 章)。
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it } from 'vitest'
import { RouterView } from 'vue-router'

import { routes } from '@/admin/router/routes'
import { PASSWORD_LENGTH_MESSAGE, PASSWORD_USERNAME_MESSAGE } from '@/shared/lib/passwordRules'
import { useSnackbar } from '@/shared/ui/useSnackbar'

import {
  apiErrorResponse,
  fieldErrorsResponse,
  jsonResponse,
  networkErrorResponse,
} from '../../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { sourceList } from '../../../../../tests/support/admin/fixtures/sources'
import {
  guestOf,
  userList,
  userListOf,
  userOf,
} from '../../../../../tests/support/admin/fixtures/users'
import { mountInLayout } from '../../../../../tests/support/admin/mount'

const stub = useFetchStub()
const snackbar = useSnackbar()
beforeEach(() => snackbar.close())

const SOURCES = { 'GET /sources': jsonResponse(sourceList.normal()) }
const GET_TANAKA = 'GET /users/tanaka'
const PUT_TANAKA = 'PUT /users/tanaka'

async function open(path: string, table: Parameters<typeof stub.routes>[0]) {
  stub.routes(table)
  const mounted = await mountInLayout(RouterView, { routes, initialPath: path })
  await flushPromises()
  return mounted
}

type Mounted = Awaited<ReturnType<typeof open>>

const byTestId = (mounted: Mounted, testid: string) =>
  mounted.wrapper.get(`[data-testid="${testid}"]`)
const writes = () => stub.requests.filter((request) => request.method !== 'GET')

async function submit(mounted: Mounted): Promise<void> {
  await byTestId(mounted, 'user-form-submit').trigger('submit')
  await flushPromises()
}

async function check(mounted: Mounted, sourceId: string, checked: boolean): Promise<void> {
  await byTestId(mounted, `user-form-source-${sourceId}`).get('input').setValue(checked)
}

describe('U1 ユーザー一覧', () => {
  it('行にロール・状態・閲覧範囲を出し、ユーザー名から編集へ移れる', async () => {
    const mounted = await open('/users', { 'GET /users': jsonResponse(userList.normal()) })

    expect(byTestId(mounted, 'u1-row-admin').text()).toContain('管理者')
    expect(byTestId(mounted, 'u1-row-admin').text()).toContain('すべて')
    expect(byTestId(mounted, 'u1-row-sato').text()).toContain('初回変更待ち')
    expect(byTestId(mounted, 'u1-row-sato').text()).toContain('なし')
    // 無効は、初回変更待ちより優先する
    expect(byTestId(mounted, 'u1-row-suzuki').text()).toContain('無効')
    expect(byTestId(mounted, 'u1-row-suzuki').text()).not.toContain('初回変更待ち')
    expect(byTestId(mounted, 'u1-row-tanaka').text()).toContain('1 件')
    expect(byTestId(mounted, 'u1-row-tanaka').get('a').attributes('href')).toBe('/users/tanaka')
  })

  it.each([
    [403, 'forbidden', 'この操作を行う権限がありません', '管理者のロールが必要です。'],
    [503, 'setup_incomplete', '初期設定が完了していません', '起動の直後は'],
  ])('%i %s は、理由の文言を出す', async (status, code, title, message) => {
    const mounted = await open('/users', { 'GET /users': apiErrorResponse(status, code) })

    expect(byTestId(mounted, 'u1-state-error').text()).toContain(title)
    expect(byTestId(mounted, 'u1-state-error').text()).toContain(message)
  })
})

describe('U2 ユーザー登録', () => {
  const openCreate = (extra: Parameters<typeof stub.routes>[0] = {}) =>
    open('/users/new', { ...SOURCES, ...extra })

  async function fillBasic(mounted: Mounted, username: string, password: string) {
    await mounted.wrapper.get('#user-form-username').setValue(username)
    await mounted.wrapper.get('#user-form-password').setValue(password)
  }

  it('入力に誤りがあれば送らず、項目の下と要約に出す', async () => {
    const mounted = await openCreate()
    await fillBasic(mounted, 'new', 'short')

    await submit(mounted)

    expect(writes()).toEqual([])
    expect(mounted.wrapper.text()).toContain('「new」はユーザー名に使えません')
    expect(mounted.wrapper.text()).toContain(PASSWORD_LENGTH_MESSAGE)
  })

  it('選んだデータソースを含めて登録し、一覧へ移る', async () => {
    const mounted = await openCreate({
      'POST /users': jsonResponse(userOf(), 201),
      'GET /users': jsonResponse(userList.normal()),
    })
    await fillBasic(mounted, 'tanaka', 'temporary-pass-1')
    await check(mounted, 'demo-handbook', true)

    await submit(mounted)

    expect(writes()[0]?.bodyJson).toEqual({
      username: 'tanaka',
      password: 'temporary-pass-1',
      role: 'user',
      source_access: { mode: 'selected', source_ids: ['demo-handbook'] },
    })
    expect(mounted.router.currentRoute.value.path).toBe('/users')
    expect(snackbar.message.value?.text).toBe('ユーザー「tanaka」を登録しました')
  })

  it.each([
    ['username_taken', apiErrorResponse(409, 'username_taken'), 'このユーザー名は使われています'],
    [
      'password の違反',
      fieldErrorsResponse([{ field: 'password', reason: 'unsupported' }]),
      PASSWORD_USERNAME_MESSAGE,
    ],
  ])('%s は、項目の下に出して入力を残す', async (_name, response, message) => {
    const mounted = await openCreate({ 'POST /users': response })
    await fillBasic(mounted, 'tanaka', 'temporary-pass-1')

    await submit(mounted)

    expect(mounted.wrapper.text()).toContain(message)
    expect((mounted.wrapper.get('#user-form-username').element as HTMLInputElement).value).toBe(
      'tanaka',
    )
  })

  it('結果が分からないときは、再送のボタンを出さず一覧へ導く', async () => {
    const mounted = await openCreate({ 'POST /users': networkErrorResponse() })
    await fillBasic(mounted, 'tanaka', 'temporary-pass-1')

    await submit(mounted)

    const alert = byTestId(mounted, 'u2-alert')
    expect(alert.text()).toContain('操作が実行されたか確認できません')
    expect(alert.text()).toContain('ユーザー一覧で確認')
    expect(alert.text()).not.toContain('もう一度')
  })

  it('データソースの一覧を取得できなくても、空の選択で登録できる', async () => {
    const mounted = await open('/users/new', {
      'GET /sources': apiErrorResponse(503, 'unavailable'),
      'POST /users': jsonResponse(userOf(), 201),
      'GET /users': jsonResponse(userList.normal()),
    })
    await fillBasic(mounted, 'tanaka', 'temporary-pass-1')
    expect(byTestId(mounted, 'user-form-sources-error').text()).toContain('選択は変更できません')

    await submit(mounted)

    expect(writes()[0]?.bodyJson).toMatchObject({
      source_access: { mode: 'selected', source_ids: [] },
    })
  })
})

describe('U3 ユーザー編集', () => {
  const openEdit = (user = userOf(), extra: Parameters<typeof stub.routes>[0] = {}) =>
    open(`/users/${user.username}`, {
      ...SOURCES,
      [`GET /users/${user.username}`]: jsonResponse(user),
      ...extra,
    })

  it('ロール・有効・閲覧範囲と version を送る。登録されていない ID は外す', async () => {
    const user = userOf({
      source_access: { mode: 'selected', source_ids: ['demo-handbook', 'gone'] },
    })
    const mounted = await openEdit(user, {
      [PUT_TANAKA]: jsonResponse(userOf({ version: 'v2' })),
      'GET /users': jsonResponse(userList.normal()),
    })
    expect(byTestId(mounted, 'user-form-unlisted-sources').text()).toContain('gone')

    await submit(mounted)

    expect(writes()[0]?.bodyJson).toEqual({
      role: 'user',
      enabled: true,
      source_access: { mode: 'selected', source_ids: ['demo-handbook'] },
      version: 'v1',
    })
    expect(snackbar.message.value?.text).toBe('ユーザー「tanaka」を保存しました')
  })

  it('ほかの管理者の変更(version_conflict)は、読み直すまで保存できない', async () => {
    const mounted = await openEdit(userOf(), {
      [PUT_TANAKA]: apiErrorResponse(409, 'version_conflict'),
    })

    await submit(mounted)

    expect(byTestId(mounted, 'u3-alert').text()).toContain(
      'ほかの管理者が、このユーザーを変更しました',
    )
    expect(byTestId(mounted, 'user-form-submit').attributes('disabled')).toBeDefined()

    stub.routes({ ...SOURCES, [GET_TANAKA]: jsonResponse(userOf({ version: 'v9' })) })
    await byTestId(mounted, 'u3-alert').get('button').trigger('click')
    await flushPromises()

    expect(mounted.wrapper.find('[data-testid="u3-alert"]').exists()).toBe(false)
    expect(byTestId(mounted, 'user-form-submit').attributes('disabled')).toBeUndefined()
  })

  it('自分の編集では、ロール・有効・仮パスワードの設定を止める', async () => {
    // Vitest の `me` は tanaka
    const mounted = await openEdit(userOf({ role: 'admin' }))

    expect(byTestId(mounted, 'user-form-role').text()).toContain(
      '自分のロールと有効・無効は変更できません。',
    )
    const inputs = byTestId(mounted, 'user-form-role').findAll('input')
    expect(inputs.every((input) => input.attributes('disabled') !== undefined)).toBe(true)
    const enabledSwitch = byTestId(mounted, 'user-form-enabled').get('input')
    const describedIds = enabledSwitch.attributes('aria-describedby')!.split(' ')
    expect(describedIds.map((id) => document.getElementById(id)?.textContent?.trim())).toContain(
      '自分のロールと有効・無効は変更できません。',
    )
    expect(mounted.wrapper.text()).toContain('自分のものはアカウントメニューから変更できます')
  })

  it('存在しないユーザーは、一覧へ戻る導線を出す', async () => {
    const mounted = await open('/users/nobody', {
      ...SOURCES,
      'GET /users/nobody': apiErrorResponse(404, 'user_not_found'),
    })

    expect(byTestId(mounted, 'u3-state-notfound').text()).toContain('ユーザーが見つかりません')
  })

  describe('仮パスワードの設定', () => {
    const PUT_PASSWORD = 'PUT /users/suzuki/password'
    const suzuki = () => userOf({ username: 'suzuki' })

    async function setPassword(mounted: Mounted, password: string): Promise<void> {
      const trigger = mounted.wrapper
        .findAll('button')
        .find((button) => button.text() === '仮パスワードを設定')
      await trigger?.trigger('click')
      await flushPromises()
      const input = document.querySelector<HTMLInputElement>('#dlg-user-password-input')
      if (input === null) throw new Error('ダイアログの入力欄がありません')
      input.value = password
      input.dispatchEvent(new Event('input'))
      await flushPromises()
      input.form?.dispatchEvent(new Event('submit', { cancelable: true }))
      await flushPromises()
    }

    it('設定後の保存は、新しい version を送る', async () => {
      const mounted = await openEdit(suzuki(), {
        [PUT_PASSWORD]: jsonResponse(userOf({ username: 'suzuki', version: 'v2' })),
        'PUT /users/suzuki': jsonResponse(userOf({ username: 'suzuki', version: 'v3' })),
        'GET /users': jsonResponse(userList.normal()),
      })

      await setPassword(mounted, 'temporary-pass-2')
      expect(writes()[0]?.bodyJson).toEqual({ password: 'temporary-pass-2' })
      expect(snackbar.message.value?.text).toBe('仮パスワードを設定しました')

      await submit(mounted)
      expect(writes()[1]?.bodyJson).toMatchObject({ version: 'v2' })
    })

    it('応答の内容が読み込んだときと違えば、読み直しを促す', async () => {
      const mounted = await openEdit(suzuki(), {
        [PUT_PASSWORD]: jsonResponse(userOf({ username: 'suzuki', role: 'admin', version: 'v2' })),
      })

      await setPassword(mounted, 'temporary-pass-2')

      expect(byTestId(mounted, 'u3-alert').text()).toContain('ほかの管理者が')
      expect(byTestId(mounted, 'user-form-submit').attributes('disabled')).toBeDefined()
    })

    it('検査に通らない値は送らない', async () => {
      const mounted = await openEdit(suzuki())

      await setPassword(mounted, 'short')

      expect(writes()).toEqual([])
      expect(document.body.textContent).toContain(PASSWORD_LENGTH_MESSAGE)
    })
  })
})

describe('組み込みの guest', () => {
  const APPROVAL = '[data-testid="u3-guest-approval"]'
  const NAME_TAKEN = '[data-testid="u3-guest-name-taken"]'
  const openGuest = (user = guestOf(), extra: Parameters<typeof stub.routes>[0] = {}) =>
    open('/users/guest', { ...SOURCES, 'GET /users/guest': jsonResponse(user), ...extra })
  const enabledSwitch = (mounted: Mounted) =>
    byTestId(mounted, 'user-form-enabled').get<HTMLInputElement>('input')

  it('一覧は、ゲストと分かる表示にする', async () => {
    const mounted = await open('/users', {
      'GET /users': jsonResponse(
        userListOf([guestOf({ source_access: { mode: 'selected', source_ids: [] } }), userOf()]),
      ),
    })

    const row = byTestId(mounted, 'u1-row-guest').text()
    expect(row).toContain('(未ログインの利用者)')
    expect(row).toContain('ゲスト')
    expect(row).toContain('有効')
    expect(row).toContain('なし')
    expect(byTestId(mounted, 'u1-row-tanaka').text()).not.toContain('未ログインの利用者')
    expect(mounted.wrapper.text()).toContain('2 人')
  })

  it.each([
    [{ enabled: false, needs_public_approval: true }, '有効化待ち'],
    [{ enabled: false, needs_public_approval: false }, '無効'],
  ])('状態は %j なら「%s」', async (override, label) => {
    const mounted = await open('/users', {
      'GET /users': jsonResponse(userListOf([guestOf(override)])),
    })

    expect(byTestId(mounted, 'u1-row-guest').text()).toContain(label)
  })

  it('編集は、有効と閲覧範囲だけを変えられ、仮パスワードの操作を出さない', async () => {
    const mounted = await openGuest()

    expect(mounted.wrapper.find('[data-testid="user-form-role"]').exists()).toBe(false)
    expect(mounted.wrapper.text()).not.toContain('仮パスワードを設定')
    expect(mounted.wrapper.text()).toContain('ロールは変更できず、パスワードもありません。')
    expect(mounted.wrapper.text()).toContain('ログインなしの利用を有効にする')
    expect(mounted.wrapper.text()).toContain('ログインしていない人が、検索とチャットで見つけられる')
    expect(mounted.wrapper.text()).toContain('オンの間は、この画面を開ける人なら誰でも')
    expect(mounted.wrapper.text()).not.toContain('(既定)')
    expect(mounted.wrapper.find(APPROVAL).exists()).toBe(false)
    expect(mounted.wrapper.find(NAME_TAKEN).exists()).toBe(false)
  })

  it('有効化待ちは案内を出し、スイッチをオンにして保存すると有効を送る', async () => {
    const waiting = guestOf({ enabled: false, needs_public_approval: true })
    const mounted = await openGuest(waiting, {
      'PUT /users/guest': jsonResponse(guestOf()),
      'GET /users': jsonResponse(userList.normal()),
    })
    const approval = mounted.wrapper.get(APPROVAL)
    expect(approval.text()).toContain('ログインなしの利用は、今は無効です')
    expect(approval.attributes('role')).toBeUndefined()
    expect(enabledSwitch(mounted).element.checked).toBe(false)
    expect(mounted.wrapper.text()).not.toContain('オンの間は')

    await enabledSwitch(mounted).setValue(true)
    await submit(mounted)

    expect(writes()[0]?.bodyJson).toEqual({
      role: 'user',
      enabled: true,
      source_access: { mode: 'all', source_ids: [] },
      version: 'v1',
    })
  })

  it('データソースの一覧を読めない間は有効にして保存できず、オフに戻せば保存できる', async () => {
    const disabled = guestOf({ enabled: false })
    const mounted = await openGuest(disabled, {
      'GET /sources': apiErrorResponse(503, 'unavailable'),
      'PUT /users/guest': jsonResponse(disabled),
      'GET /users': jsonResponse(userList.normal()),
    })
    const button = () => byTestId(mounted, 'user-form-submit')

    await enabledSwitch(mounted).setValue(true)

    expect(button().attributes('disabled')).toBeDefined()
    expect(mounted.wrapper.get(`[id="${button().attributes('aria-describedby')}"]`).text()).toBe(
      '閲覧の範囲を確かめられるまで、有効にして保存できません。',
    )
    await submit(mounted)
    expect(writes()).toEqual([])

    await enabledSwitch(mounted).setValue(false)

    expect(button().attributes('disabled')).toBeUndefined()
    await submit(mounted)
    expect(writes()[0]?.bodyJson).toMatchObject({ enabled: false })
  })

  it('もともと有効なら、一覧を読めなくても保存できる', async () => {
    const mounted = await openGuest(guestOf(), {
      'GET /sources': apiErrorResponse(503, 'unavailable'),
    })

    expect(byTestId(mounted, 'user-form-submit').attributes('disabled')).toBeUndefined()
  })

  it('同じ名前の一般ユーザーは、普通に編集でき、組み込みでないことを案内する', async () => {
    const mounted = await openGuest(userOf({ username: 'guest' }))

    expect(mounted.wrapper.get(NAME_TAKEN).text()).toContain('組み込みのゲストではありません')
    expect(mounted.wrapper.find('[data-testid="user-form-role"]').exists()).toBe(true)
    expect(mounted.wrapper.text()).toContain('仮パスワードを設定')
  })

  it('登録で API が予約名として断ったら、入力した名前の文言を出す', async () => {
    const mounted = await open('/users/new', {
      ...SOURCES,
      'POST /users': fieldErrorsResponse([{ field: 'username', reason: 'unsupported' }]),
    })
    await mounted.wrapper.get('#user-form-username').setValue('reserved')
    await mounted.wrapper.get('#user-form-password').setValue('temporary-pass-1')

    await submit(mounted)

    expect(mounted.wrapper.text()).toContain('「reserved」はユーザー名に使えません')
  })
})
