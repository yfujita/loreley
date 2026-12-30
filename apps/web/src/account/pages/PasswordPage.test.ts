import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { setupVuetify } from '@/account/app/setupVuetify'
import { leavePage } from '@/shared/lib/pageNavigation'

import {
  authError,
  GUEST_ME,
  jsonResponder,
  ME,
  noContent,
  useAuthFetchStub,
} from '../../../tests/support/shared/authFetchStub'
import PasswordPage from './PasswordPage.vue'

const stub = useAuthFetchStub()

async function settle(): Promise<void> {
  await flushPromises()
  await new Promise((resolve) => window.setTimeout(resolve, 0))
  await flushPromises()
}

async function openPage(options: { required?: boolean; next?: string } = {}) {
  const query = options.next === undefined ? '' : `?next=${options.next}`
  window.history.replaceState(null, '', `/account/password${query}`)
  stub.routes({
    'GET /me': jsonResponder({ ...ME, password_change_required: options.required ?? false }),
  })
  const wrapper = mount(PasswordPage, {
    attachTo: document.body,
    global: { plugins: [setupVuetify()] },
  })
  await settle()
  return wrapper
}

/** account の App と同じく guest を使わない画面にして、開いた直後のタブ(読み込み直したモジュール)で開く。 */
async function openInNewTabWithoutGuest() {
  vi.resetModules()
  const { disallowGuestInTab } = await import('@/shared/api/tabUser')
  const { discardPage } = await import('@/shared/lib/pageNavigation')
  const newVuetify = await import('@/account/app/setupVuetify')
  const { default: NewPasswordPage } = await import('./PasswordPage.vue')
  disallowGuestInTab()
  const page = mount(NewPasswordPage, {
    attachTo: document.body,
    global: { plugins: [newVuetify.setupVuetify()] },
  })
  await settle()
  return { page, discardPage: vi.mocked(discardPage) }
}

const field = (page: VueWrapper, id: string) => page.get<HTMLInputElement>(`#a2-${id}-password`)

async function send(page: VueWrapper, current: string, next: string, confirm = next) {
  await field(page, 'current').setValue(current)
  await field(page, 'new').setValue(next)
  await field(page, 'confirm').setValue(confirm)
  await page.get('form').trigger('submit')
  await settle()
}

const CURRENT = 'current-password'
const NEXT = 'brand-new-password'

describe('PasswordPage', () => {
  it('要変更なら、理由とログアウトを出し、上部バーを出さない', async () => {
    const page = await openPage({ required: true })

    expect(page.text()).toContain('新しいパスワードを設定してください')
    expect(page.text()).toContain('ログアウト')
    expect(page.text()).not.toContain('キャンセル')
    expect(page.find('header').exists()).toBe(false)
    expect(document.activeElement).toBe(page.get('h1').element)
    expect(document.title).toBe('パスワードを変更 - Loreley')
  })

  it('通常は、上部バーとキャンセル(next へ)を出し、ユーザー名の隠し欄を持つ', async () => {
    const page = await openPage({ next: '/chat/' })

    expect(page.find('header').exists()).toBe(true)
    const cancel = page.findAll('a').find((link) => link.text() === 'キャンセル')
    expect(cancel?.attributes('href')).toBe('/chat/')
    expect(page.get('input[autocomplete="username"]').element).toHaveProperty('value', 'tanaka')
  })

  it('me の失敗は、フォームの代わりに再試行を出す', async () => {
    window.history.replaceState(null, '', '/account/password')
    stub.routes({ 'GET /me': authError(503, 'unavailable') })
    const page = mount(PasswordPage, {
      attachTo: document.body,
      global: { plugins: [setupVuetify()] },
    })
    await settle()
    expect(page.find('form').exists()).toBe(false)

    stub.routes({ 'GET /me': jsonResponder(ME) })
    await page
      .findAll('button')
      .find((button) => button.text() === '再試行')!
      .trigger('click')
    await settle()

    expect(page.find('form').exists()).toBe(true)
  })

  it.each([
    ['', '', '', ['現在のパスワードを入力してください', '新しいパスワードを入力してください']],
    [CURRENT, 'short', 'short', ['12〜128 文字で入力してください']],
    [CURRENT, CURRENT, CURRENT, ['現在と違うパスワードを入力してください']],
    [CURRENT, NEXT, `${NEXT}x`, ['新しいパスワードと一致しません']],
  ])('検証の違反は送らない(%#)', async (current, next, confirm, messages) => {
    const page = await openPage()

    await send(page, current, next, confirm)

    for (const message of messages) expect(page.text()).toContain(message)
    expect(document.activeElement?.classList).toContain('error-summary')
    expect(stub.requests).toHaveLength(2) // me(画面とメニュー)だけ
  })

  it('成功したら next へ移る', async () => {
    const page = await openPage({ required: true, next: '/admin/' })
    stub.routes({ 'PUT /password': jsonResponder(ME) })

    await send(page, CURRENT, NEXT)

    expect(leavePage).toHaveBeenCalledExactlyOnceWith('/admin/')
    expect(stub.requests.at(-1)?.body).toEqual({
      current_password: CURRENT,
      new_password: NEXT,
    })
  })

  it.each([
    [authError(400, 'current_password_incorrect'), '現在のパスワードが違います'],
    [
      authError(400, 'invalid_request', {
        details: { errors: [{ field: 'new_password', reason: 'unsupported' }] },
      }),
      '現在と違うパスワードを入力してください',
    ],
    [
      authError(429, 'too_many_attempts', { headers: { 'retry-after': '30' } }),
      '30 秒待ってから、もう一度お試しください。',
    ],
    [authError(403, 'origin_not_allowed'), 'この URL からは操作できません'],
  ])('サーバーの拒否を示し、パスワード欄を空にする(%#)', async (responder, text) => {
    const page = await openPage()
    stub.routes({ 'PUT /password': responder })

    await send(page, CURRENT, NEXT)

    expect(page.text()).toContain(text)
    expect(page.text()).not.toContain('変更は完了している可能性があります')
    for (const id of ['current', 'new', 'confirm']) expect(field(page, id).element.value).toBe('')
    expect(leavePage).not.toHaveBeenCalled()
  })

  it.each([
    ['429', authError(429, 'too_many_attempts')],
    ['503', authError(503, 'unavailable')],
  ])('%s の後は、失敗のアラートへフォーカスを移す', async (_name, responder) => {
    const page = await openPage()
    stub.routes({ 'PUT /password': responder })

    await send(page, CURRENT, NEXT)

    const alert = page.get('[data-testid="a2-failure"]').element
    expect(document.activeElement).toBe(alert.parentElement)
  })

  it('503 は、変更が済んでいる可能性とログイン画面への導線を出す', async () => {
    const page = await openPage()
    stub.routes({ 'PUT /password': authError(503, 'unavailable') })

    await send(page, CURRENT, NEXT)

    const alert = page.get('[data-testid="a2-failure"]')
    expect(alert.text()).toContain('変更は完了している可能性があります')
    expect(alert.get('a').attributes('href')).toBe('/account/login')
  })

  it('要変更のログアウトに失敗したら、失敗のアラートへフォーカスを移す', async () => {
    const page = await openPage({ required: true })
    stub.routes({ 'POST /logout': authError(503, 'unavailable') })

    await page
      .findAll('button')
      .find((button) => button.text() === 'ログアウト')!
      .trigger('click')
    await settle()

    expect(document.activeElement?.textContent).toContain('ログアウトできませんでした。')
    expect(document.activeElement?.getAttribute('tabindex')).toBe('-1')
  })

  it('未ログインなら、フォームを出さずに読み込み中のままログイン画面へ移る', async () => {
    window.history.replaceState(null, '', '/account/password?next=/chat/')
    stub.routes({ 'GET /me': jsonResponder(GUEST_ME) })

    const { page, discardPage } = await openInNewTabWithoutGuest()

    expect(discardPage).toHaveBeenCalledExactlyOnceWith(
      '/account/login?next=/account/password?next=/chat/',
    )
    expect(page.find('form').exists()).toBe(false)
    expect(page.find('[aria-busy="true"]').exists()).toBe(true)
  })

  it('要変更のログアウトは、検索画面へ移る', async () => {
    const page = await openPage({ required: true })
    stub.routes({ 'POST /logout': noContent })

    await page
      .findAll('button')
      .find((button) => button.text() === 'ログアウト')!
      .trigger('click')
    await settle()

    expect(leavePage).toHaveBeenCalledExactlyOnceWith('/search/')
  })
})
