import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { setupVuetify } from '@/account/app/setupVuetify'
import { discardPage, leavePage } from '@/shared/lib/pageNavigation'

import {
  authError,
  GUEST_ME,
  jsonResponder,
  ME,
  networkFailure,
  noContent,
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
const GUEST_AVAILABLE = authError(401, 'unauthenticated', { details: { guest_available: true } })
const USE_WITHOUT_LOGIN = '[data-testid="a1-use-without-login"]'
const requestLines = () => stub.requests.map(({ method, path }) => `${method} ${path}`)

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

describe('ログインせずに使う', () => {
  it.each([
    ['未ログインで使える(200 の guest)', jsonResponder(GUEST_ME)],
    ['使えなくなった Cookie がある(401)', GUEST_AVAILABLE],
  ])('%sなら、自動で移らず、フォームとボタンを出す', async (_title, me) => {
    stub.routes({ 'GET /me': me })

    const page = await openPage('/chat/')

    expect(leavePage).not.toHaveBeenCalled()
    expect(page.find('form').exists()).toBe(true)
    expect(page.get(USE_WITHOUT_LOGIN).text()).toBe('ログインせずに使う')
    expect(page.get(USE_WITHOUT_LOGIN).attributes('type')).toBe('button')
    expect(document.activeElement).toBe(username(page).element)
  })

  it.each([
    ['guest が無効', authError(401, 'unauthenticated', { details: { guest_available: false } })],
    ['401 以外の失敗', authError(503, 'unavailable')],
  ])('%sなら、ボタンを出さない', async (_title, me) => {
    stub.routes({ 'GET /me': me })

    const page = await openPage()

    expect(page.find('form').exists()).toBe(true)
    expect(page.find(USE_WITHOUT_LOGIN).exists()).toBe(false)
  })

  async function press(me: ReturnType<typeof jsonResponder>, next?: string) {
    stub.routes({ 'GET /me': jsonResponder(GUEST_ME), 'POST /logout': noContent })
    const page = await openPage(next)
    stub.routes({ 'GET /me': me })
    stub.requests.length = 0
    vi.mocked(discardPage).mockClear()

    await page.get(USE_WITHOUT_LOGIN).trigger('click')
    await settle()
    return page
  }

  it.each([
    ['/chat/', '/chat/'],
    ['/search/?q=a&source=b', '/search/?q=a&source=b'],
    ['/admin/', '/search/'],
    ['/account/tokens', '/search/'],
  ])('未ログインのままなら、ログアウトせずに next=%s は %s へ移る', async (next, url) => {
    const page = await press(jsonResponder(GUEST_ME), next)

    expect(requestLines()).toEqual(['GET /me'])
    expect(leavePage).toHaveBeenCalledExactlyOnceWith(url)
    expect(page.get(USE_WITHOUT_LOGIN).text()).toBe('移動中…')
    expect(page.get(USE_WITHOUT_LOGIN).attributes('disabled')).toBeDefined()
    expect(page.get('button[type="submit"]').attributes('disabled')).toBeDefined()
  })

  it.each([
    [ME, '/admin/'],
    [{ ...ME, password_change_required: true }, '/account/password?next=/admin/'],
  ])(
    '押すまでに別のタブでログインしていたら、ログアウトせずに next へ移る(%#)',
    async (me, url) => {
      await press(jsonResponder(me), '/admin/')

      expect(requestLines()).toEqual(['GET /me'])
      expect(leavePage).toHaveBeenCalledExactlyOnceWith(url)
      // タブの利用者と照合して画面を捨てると、next が失われる。
      expect(discardPage).not.toHaveBeenCalled()
    },
  )

  it('401 なら、ログアウトで Cookie を消して全タブに知らせてから移る', async () => {
    const post = vi.spyOn(BroadcastChannel.prototype, 'postMessage')

    await press(GUEST_AVAILABLE, '/chat/')

    expect(requestLines()).toEqual(['GET /me', 'POST /logout'])
    expect(post).toHaveBeenCalledExactlyOnceWith({ type: 'logout' })
    expect(leavePage).toHaveBeenCalledExactlyOnceWith('/chat/')
    post.mockRestore()
  })

  it.each<[string, ReturnType<typeof jsonResponder>, ReturnType<typeof jsonResponder>]>([
    ['me の失敗', authError(503, 'unavailable'), noContent],
    ['ログアウトの失敗', GUEST_AVAILABLE, networkFailure],
  ])('%sは、画面に残ってアラートを出し、押し直せる', async (_title, me, logout) => {
    stub.routes({ 'GET /me': jsonResponder(GUEST_ME) })
    const page = await openPage('/chat/')
    stub.routes({ 'GET /me': me, 'POST /logout': logout })

    await page.get(USE_WITHOUT_LOGIN).trigger('click')
    await settle()

    expect(leavePage).not.toHaveBeenCalled()
    expect(page.get('[role="alert"]').text()).toContain('サーバーに接続できません')
    expect(page.get(USE_WITHOUT_LOGIN).text()).toBe('ログインせずに使う')
    expect(page.get('button[type="submit"]').attributes('disabled')).toBeUndefined()
    expect(document.activeElement).toBe(page.get(USE_WITHOUT_LOGIN).element)

    stub.routes({ 'GET /me': jsonResponder(GUEST_ME) })
    await page.get(USE_WITHOUT_LOGIN).trigger('click')
    await settle()
    expect(leavePage).toHaveBeenCalledExactlyOnceWith('/chat/')
  })

  it('ログインに失敗してもボタンを残し、「ログイン中…」の間は両方を無効にする', async () => {
    let respond: (response: Response) => void = () => {}
    stub.routes({
      'GET /me': jsonResponder(GUEST_ME),
      'POST /login': () => new Promise<Response>((resolve) => (respond = resolve)),
    })
    const page = await openPage()

    await send(page, 'tanaka', 'wrong')
    expect(page.get('button[type="submit"]').attributes('disabled')).toBeDefined()
    expect(page.get(USE_WITHOUT_LOGIN).attributes('disabled')).toBeDefined()

    respond(await authError(401, 'invalid_credentials')())
    await settle()
    expect(page.get(USE_WITHOUT_LOGIN).attributes('disabled')).toBeUndefined()
  })
})
