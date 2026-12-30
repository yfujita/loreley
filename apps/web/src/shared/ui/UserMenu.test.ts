// 利用者メニュー(認証の画面仕様 4 章。未ログインと、利用者が分からないときは v0.2)。キーボードの操作と Esc は E2E で確かめる。
import { DOMWrapper, flushPromises, type VueWrapper } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { leavePage } from '@/shared/lib/pageNavigation'

import {
  authError,
  GUEST_ME,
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
const itemLabels = () =>
  content()
    .findAll('[role="menuitem"]')
    .map((item) => item.text())
/** メニューの `aria-describedby` が指す文。 */
const description = () => {
  const id = content().get('[role="menu"]').attributes('aria-describedby')
  return id === undefined ? null : document.getElementById(id)!.textContent
}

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

  it.each(['admin', 'account'])(
    '%s は me を読めなければ、名前なしのボタンで、管理画面を出さない',
    async (app) => {
      stub.routes({ 'GET /me': authError(503, 'unavailable') })

      const wrapper = await openMenu({ app })

      expect(wrapper.get('button').attributes('aria-label')).toBe('アカウントメニュー')
      expect(itemLabels().slice(-3)).toEqual(['API トークン', 'パスワードを変更', 'ログアウト'])
      expect(itemLabels()).not.toContain('管理画面')
      expect(description()).toBeNull()
    },
  )

  it.each(['search', 'chat'])(
    '%s は me を読めなければ、状態・再試行・ログアウトだけを出す',
    async (app) => {
      stub.routes({ 'GET /me': authError(503, 'unavailable') })

      const wrapper = await openMenu({ app })

      expect(wrapper.get('button').attributes('aria-label')).toBe('アカウントメニュー')
      expect(description()).toBe('ログイン状態を確認できません')
      expect(content().get('[role="status"]').text()).toBe('ログイン状態を確認できません')
      expect(itemLabels()).toEqual(['再試行', 'ログアウト'])
    },
  )

  it('search は me の読み込み中も、状態とログアウトだけを出し、届いたら中身を差し替える', async () => {
    let respond: (response: Response) => void = () => {}
    stub.routes({ 'GET /me': () => new Promise<Response>((resolve) => (respond = resolve)) })
    await openMenu({ app: 'search' })
    expect(description()).toBe('ログイン状態を確認しています')
    expect(itemLabels()).toEqual(['ログアウト'])

    respond(await jsonResponder(ME)())
    await flushPromises()

    expect(itemLabels()).toEqual(['API トークン', 'パスワードを変更', 'ログアウト'])
    expect(description()).toBeNull()
  })

  it('「再試行」は me を読み直し、メニューを閉じない', async () => {
    stub.routes({ 'GET /me': authError(503, 'unavailable') })
    await openMenu({ app: 'search' })

    stub.routes({ 'GET /me': jsonResponder(ME) })
    await content().get('[data-testid="user-menu-retry"]').trigger('click')
    await flushPromises()

    expect(itemLabels()).toEqual(['API トークン', 'パスワードを変更', 'ログアウト'])
    expect(content().text()).toContain('tanaka')
    expect(stub.requests).toHaveLength(2)
  })

  it('読み直している間は、項目を残して「再試行中…」にし、状態でも知らせる', async () => {
    stub.routes({ 'GET /me': authError(503, 'unavailable') })
    await openMenu({ app: 'search' })
    const retry = content().get('[data-testid="user-menu-retry"]')

    stub.routes({ 'GET /me': () => new Promise<Response>(() => {}) })
    await retry.trigger('click')
    await retry.trigger('click')
    await flushPromises()

    expect(itemLabels()).toEqual(['再試行中…', 'ログアウト'])
    expect(retry.attributes('aria-disabled')).toBe('true')
    expect(content().get('[role="status"]').text()).toBe('ログイン状態を確認しています')
    // 重ねて押しても、送るのは 1 回。
    expect(stub.requests).toHaveLength(2)
  })

  it('読み直しにも失敗したら、「再試行」に戻して押し直せる', async () => {
    stub.routes({ 'GET /me': authError(503, 'unavailable') })
    await openMenu({ app: 'search' })
    const retry = content().get('[data-testid="user-menu-retry"]')

    await retry.trigger('click')
    await flushPromises()

    expect(itemLabels()).toEqual(['再試行', 'ログアウト'])
    expect(retry.attributes('aria-disabled')).toBeUndefined()
    expect(content().get('[role="status"]').text()).toBe('ログイン状態を確認できません')

    await retry.trigger('click')
    await flushPromises()

    expect(stub.requests).toHaveLength(3)
  })

  it('フォーカスのあった「再試行」が消えたら、最初の項目に移す', async () => {
    stub.routes({ 'GET /me': authError(503, 'unavailable') })
    await openMenu({ app: 'search' })
    const retry = content().get<HTMLElement>('[data-testid="user-menu-retry"]')
    // 開き終わりに最初の項目へ移るフォーカスを先に済ませる。
    await vi.waitFor(() => expect(document.activeElement).toBe(retry.element))

    stub.routes({ 'GET /me': jsonResponder(ME) })
    await retry.trigger('click')
    await flushPromises()

    expect(document.activeElement).toBe(content().get('[role="menuitem"]').element)
  })

  describe('未ログイン(guest)', () => {
    beforeEach(() => stub.routes({ 'GET /me': jsonResponder(GUEST_ME) }))

    it.each(['search', 'chat'])('%s は「未ログイン」と「ログイン」だけを出す', async (app) => {
      const wrapper = await openMenu({ app })

      expect(wrapper.get('button').attributes('aria-label')).toBe('アカウントメニュー(未ログイン)')
      expect(wrapper.get('button').text()).toBe('未ログイン')
      expect(links()).toEqual([['ログイン', '/account/login?next=/search/?q=a', undefined]])
      expect(itemLabels()).toEqual(['ログイン'])
      expect(description()).toContain('公開されている範囲の文書を検索できます。')
      expect(description()).not.toContain('guest')
      expect(description()).not.toContain('会話は消えます')
    })

    it('会話中も同じタブで開き、会話が消えることを書く', async () => {
      await openMenu({ app: 'chat', opensInNewTab: true })

      expect(links().map(([label, , target]) => [label, target])).toEqual([['ログイン', undefined]])
      expect(description()).toContain('ログイン画面に移ると、この会話は消えます。')
    })
  })

  it('ログアウトに成功したら、検索画面へ移る', async () => {
    stub.routes({ 'GET /me': jsonResponder(ME), 'POST /logout': noContent })
    await openMenu({ app: 'search' })

    await logoutItem().trigger('click')
    await flushPromises()

    expect(leavePage).toHaveBeenCalledExactlyOnceWith('/search/')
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
