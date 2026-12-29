// 利用者メニュー(認証の画面仕様 4 章)。キーボードの操作と Esc は E2E で確かめる。
import { DOMWrapper, flushPromises, type VueWrapper } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { leavePage } from '@/shared/lib/pageNavigation'

import {
  authError,
  jsonResponder,
  ME,
  noContent,
  useAuthFetchStub,
} from '../../../tests/support/shared/authFetchStub'
import { mountWithVuetify } from '../../../tests/support/shared/mountWithVuetify'
import UserMenu from './UserMenu.vue'

const stub = useAuthFetchStub()
const ADMIN = { ...ME, role: 'admin' }

async function openMenu(props: Record<string, unknown>): Promise<VueWrapper> {
  const wrapper = mountWithVuetify(UserMenu, props)
  await flushPromises()
  await wrapper.get('button').trigger('click')
  await flushPromises()
  return wrapper
}

const content = () => new DOMWrapper(document.body).get('[data-testid="user-menu-content"]')
const links = () =>
  content()
    .findAll('a')
    .map((link) => [link.text(), link.attributes('href'), link.attributes('target')])
const logoutItem = () =>
  content()
    .findAll('[role="menuitem"]')
    .find((item) => item.text().startsWith('ログアウト'))!

describe('UserMenu', () => {
  beforeEach(() => {
    window.history.replaceState(null, '', '/search/?q=a')
  })

  it('利用者名をボタンの名前にする', async () => {
    stub.routes({ 'GET /me': jsonResponder(ME) })

    const wrapper = await openMenu({ app: 'search' })

    expect(wrapper.get('button').attributes('aria-label')).toBe('アカウントメニュー(tanaka)')
    expect(content().text()).toContain('tanaka')
  })

  it.each<[string, unknown, string[]]>([
    ['search', ADMIN, ['管理画面', 'API トークン', 'パスワードを変更']],
    ['search', ME, ['API トークン', 'パスワードを変更']],
    ['admin', ADMIN, ['検索画面', 'API トークン', 'パスワードを変更']],
    ['account', ADMIN, ['管理画面', 'API トークン', 'パスワードを変更']],
  ])('%s の項目(role で管理画面を出し分ける)', async (app, me, labels) => {
    stub.routes({ 'GET /me': jsonResponder(me) })

    await openMenu({ app })

    expect(links().map(([label]) => label)).toEqual(labels)
  })

  it('パスワードの変更には、今の URL を next にする', async () => {
    stub.routes({ 'GET /me': jsonResponder(ME) })

    await openMenu({ app: 'search' })

    expect(links().at(-1)).toEqual([
      'パスワードを変更',
      '/account/password?next=/search/?q=a',
      undefined,
    ])
  })

  it('パスワード変更の画面では、next を入れ子にしない', async () => {
    window.history.replaceState(null, '', '/account/password?next=/chat/')
    stub.routes({ 'GET /me': jsonResponder(ME) })

    await openMenu({ app: 'account' })

    expect(links().at(-1)?.[1]).toBe('/account/password?next=/chat/')
  })

  it('別のタブで開く指定では、全部のリンクに付けて読み上げる', async () => {
    stub.routes({ 'GET /me': jsonResponder(ADMIN) })

    await openMenu({ app: 'chat', opensInNewTab: true })

    for (const [label, , target] of links()) {
      expect(label).toContain('(別タブで開く)')
      expect(target).toBe('_blank')
    }
  })

  it('me を読めなければ、名前なしのボタンで、管理画面を出さない', async () => {
    stub.routes({ 'GET /me': authError(503, 'unavailable') })

    const wrapper = await openMenu({ app: 'search' })

    expect(wrapper.get('button').attributes('aria-label')).toBe('アカウントメニュー')
    expect(links().map(([label]) => label)).toEqual(['API トークン', 'パスワードを変更'])
    expect(logoutItem().exists()).toBe(true)
  })

  it('ログアウトに成功したら、ログイン画面へ移る', async () => {
    stub.routes({ 'GET /me': jsonResponder(ME), 'POST /logout': noContent })
    await openMenu({ app: 'search' })

    await logoutItem().trigger('click')
    await flushPromises()

    expect(leavePage).toHaveBeenCalledExactlyOnceWith('/account/login')
    expect(logoutItem().text()).toBe('ログアウト中…')
  })

  it('ログアウトに失敗したら、画面に残って示し、押し直せる', async () => {
    stub.routes({ 'GET /me': jsonResponder(ME), 'POST /logout': authError(503, 'unavailable') })
    await openMenu({ app: 'search' })
    // 開き終わりに最初の項目へ移るフォーカスを先に済ませる(後から起きると、下の確認が時間で変わる)。
    await vi.waitFor(() =>
      expect(document.activeElement).toBe(content().get('[role="menuitem"]').element),
    )

    await logoutItem().trigger('click')
    await flushPromises()

    expect(content().get('[role="alert"]').text()).toContain('ログアウトできませんでした。')
    expect(logoutItem().text()).toBe('ログアウト')
    expect(document.activeElement).toBe(logoutItem().element)
    expect(leavePage).not.toHaveBeenCalled()
  })
})
