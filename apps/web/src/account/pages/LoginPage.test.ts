import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { setupVuetify } from '@/account/app/setupVuetify'
import { leavePage } from '@/shared/lib/pageNavigation'

import {
  authError,
  jsonResponder,
  ME,
  useAuthFetchStub,
} from '../../../tests/support/shared/authFetchStub'
import LoginPage from './LoginPage.vue'

const stub = useAuthFetchStub()

async function settle(): Promise<void> {
  await flushPromises()
  await new Promise((resolve) => window.setTimeout(resolve, 0))
  await flushPromises()
}

async function openPage(next?: string): Promise<VueWrapper> {
  const query = next === undefined ? '' : `?next=${next}`
  window.history.replaceState(null, '', `/account/login${query}`)
  const wrapper = mount(LoginPage, {
    attachTo: document.body,
    global: { plugins: [setupVuetify()] },
  })
  await settle()
  return wrapper
}

const username = (page: VueWrapper) => page.get<HTMLInputElement>('#a1-username')
const password = (page: VueWrapper) => page.get<HTMLInputElement>('#a1-password')

async function send(page: VueWrapper, name: string, secret: string): Promise<void> {
  await username(page).setValue(name)
  await password(page).setValue(secret)
  await page.get('form').trigger('submit')
  await settle()
}

const loggedOut = { 'GET /me': authError(401, 'unauthenticated') }

describe('LoginPage', () => {
  it('未ログインなら、アラートなしのフォームでユーザー名にフォーカスする', async () => {
    stub.routes(loggedOut)

    const page = await openPage()

    expect(page.find('[role="alert"]').exists()).toBe(false)
    expect(document.activeElement).toBe(username(page).element)
    expect(leavePage).not.toHaveBeenCalled()
  })

  it('ログイン済みなら、フォームを出さずに next へ移る', async () => {
    stub.routes({ 'GET /me': jsonResponder(ME) })

    const page = await openPage('/chat/')

    expect(leavePage).toHaveBeenCalledExactlyOnceWith('/chat/')
    expect(page.find('form').exists()).toBe(false)
  })

  it.each([
    ['/admin/', '/account/password?next=/admin/'],
    ['/account/password?next=/admin/', '/account/password?next=/admin/'],
    ['/account/password', '/account/password'],
  ])('要変更なら、next=%s は %s へ移る', async (next, url) => {
    stub.routes({ 'GET /me': jsonResponder({ ...ME, password_change_required: true }) })

    await openPage(next)

    expect(leavePage).toHaveBeenCalledExactlyOnceWith(url)
  })

  it('me が 401 以外で失敗したら、アラートつきのフォームを出す', async () => {
    stub.routes({ 'GET /me': authError(503, 'setup_incomplete') })

    const page = await openPage()

    expect(page.get('[role="alert"]').text()).toContain('初期設定が完了していません')
    expect(page.find('form').exists()).toBe(true)
  })

  it('空の欄は送らず、最初のエラーの欄へ移る', async () => {
    stub.routes(loggedOut)
    const page = await openPage()

    await send(page, '', '')

    expect(page.text()).toContain('ユーザー名を入力してください')
    expect(page.text()).toContain('パスワードを入力してください')
    expect(document.activeElement).toBe(username(page).element)
    expect(stub.requests).toHaveLength(1)
  })

  it('成功したら、解決した next へ移り「ログイン中…」のままにする', async () => {
    stub.routes({ ...loggedOut, 'POST /login': jsonResponder(ME) })
    const page = await openPage('/search/../api/')

    await send(page, 'tanaka', ' pass word ')

    expect(leavePage).toHaveBeenCalledExactlyOnceWith('/search/')
    expect(stub.requests[1]?.body).toEqual({ username: 'tanaka', password: ' pass word ' })
    expect(page.get('button[type="submit"]').text()).toBe('ログイン中…')
    expect(page.get('button[type="submit"]').attributes('disabled')).toBeDefined()
  })

  it.each([
    [authError(401, 'invalid_credentials'), 'ユーザー名またはパスワードが違います'],
    [authError(400, 'invalid_request'), 'ユーザー名またはパスワードが違います'],
    [
      authError(429, 'too_many_attempts', { headers: { 'retry-after': '60' } }),
      '60 秒待ってから、もう一度お試しください。',
    ],
    [authError(503, 'unavailable'), 'サーバーに接続できません'],
  ])('失敗は、パスワードだけを空にしてフォーカスする(%#)', async (responder, text) => {
    stub.routes({ ...loggedOut, 'POST /login': responder })
    const page = await openPage()

    await send(page, 'tanaka', 'wrong')

    expect(page.get('[role="alert"]').text()).toContain(text)
    expect(username(page).element.value).toBe('tanaka')
    expect(password(page).element.value).toBe('')
    expect(document.activeElement).toBe(password(page).element)
    expect(page.get('button[type="submit"]').attributes('disabled')).toBeUndefined()
  })
})
