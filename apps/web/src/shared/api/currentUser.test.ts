// 利用者の切り替えの検知(認証の設計 11 章)。このタブの利用者はモジュールの状態なので、テストごとに読み込み直す。
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  authError,
  GUEST_ME,
  jsonResponder,
  ME,
  noContent,
  useAuthFetchStub,
} from '../../../tests/support/shared/authFetchStub'

const stub = useAuthFetchStub()

/** 別のタブの代わり。受け取る側は `receive`、送った内容は `posted` で確かめる。 */
class FakeChannel extends EventTarget {
  static opened: FakeChannel[] = []
  readonly posted: unknown[] = []

  constructor() {
    super()
    FakeChannel.opened.push(this)
  }

  postMessage(data: unknown): void {
    this.posted.push(data)
  }

  receive(data: unknown): void {
    this.dispatchEvent(new MessageEvent('message', { data }))
  }
}

const TANAKA = jsonResponder(ME)
const SATO = jsonResponder({ ...ME, username: 'sato' })

async function loadModules() {
  vi.resetModules()
  const currentUser = await import('./currentUser')
  const tabUser = await import('./tabUser')
  const { discardPage } = await import('@/shared/lib/pageNavigation')
  return { ...currentUser, ...tabUser, discardPage: vi.mocked(discardPage) }
}

/** `document` への登録はテストの後も残るので、外せるように記録する。 */
const addListener = vi.spyOn(document, 'addEventListener')

beforeEach(() => {
  FakeChannel.opened = []
  vi.stubGlobal('BroadcastChannel', FakeChannel)
  addListener.mockClear()
})

afterEach(() => {
  for (const [type, listener] of addListener.mock.calls) {
    document.removeEventListener(type, listener)
  }
})

describe('別のタブからの通知', () => {
  async function watchAsTanaka() {
    stub.routes({ 'GET /me': TANAKA })
    const modules = await loadModules()
    await modules.fetchCurrentUser()
    modules.discardPageWhenUserSwitches()
    return { ...modules, channel: FakeChannel.opened[0]! }
  }

  it('同じ利用者のログインでは、画面を残す', async () => {
    const { channel, discardPage } = await watchAsTanaka()

    channel.receive({ type: 'login', username: 'tanaka' })

    expect(discardPage).not.toHaveBeenCalled()
  })

  it.each([
    ['別の利用者のログイン', { type: 'login', username: 'sato' }],
    ['ログアウト', { type: 'logout' }],
  ])('%sで、画面を捨てる', async (_title, message) => {
    const { channel, discardPage } = await watchAsTanaka()

    channel.receive(message)

    expect(discardPage).toHaveBeenCalledOnce()
  })

  it('このタブの利用者が未確定なら、ログインの通知で画面を捨てる', async () => {
    const { discardPageWhenUserSwitches, discardPage } = await loadModules()
    discardPageWhenUserSwitches()

    FakeChannel.opened[0]!.receive({ type: 'login', username: 'tanaka' })

    expect(discardPage).toHaveBeenCalledOnce()
  })
})

describe('`me` で読めた利用者の照合', () => {
  async function rememberTanaka() {
    stub.routes({ 'GET /me': TANAKA })
    const modules = await loadModules()
    await modules.fetchCurrentUser()
    stub.routes({ 'GET /me': SATO })
    return modules
  }

  it('利用者を読み直して違えば、画面を捨てる', async () => {
    const { fetchCurrentUser, discardPage } = await rememberTanaka()

    await fetchCurrentUser()

    expect(discardPage).toHaveBeenCalledOnce()
  })

  it('起動時に読めなければ、確認で読めた利用者を覚え、画面を残す', async () => {
    stub.routes({ 'GET /me': authError(503, 'unavailable') })
    const { fetchCurrentUser, confirmTabUser, discardPage } = await loadModules()
    await expect(fetchCurrentUser()).rejects.toMatchObject({ status: 503 })

    stub.routes({ 'GET /me': TANAKA })
    await expect(confirmTabUser()).resolves.toBe(true)
    await expect(confirmTabUser()).resolves.toBe(true)
    expect(discardPage).not.toHaveBeenCalled()

    stub.routes({ 'GET /me': SATO })
    await expect(confirmTabUser()).resolves.toBe(false)
    expect(discardPage).toHaveBeenCalledOnce()
  })
})

describe('ログアウトの通知', () => {
  it('成功したら知らせる', async () => {
    stub.routes({ 'POST /logout': noContent })
    const { logout } = await loadModules()

    await logout()

    expect(FakeChannel.opened[0]!.posted).toEqual([{ type: 'logout' }])
  })

  it('失敗したら知らせない', async () => {
    stub.routes({ 'POST /logout': authError(503, 'unavailable') })
    const { logout } = await loadModules()

    await expect(logout()).rejects.toMatchObject({ status: 503 })

    expect(FakeChannel.opened).toEqual([])
  })
})

describe('表示し直したときの確認', () => {
  async function showAgainAfter(me: ReturnType<typeof jsonResponder>) {
    stub.routes({ 'GET /me': TANAKA })
    const modules = await loadModules()
    await modules.fetchCurrentUser()
    modules.discardPageWhenUserSwitches()

    stub.routes({ 'GET /me': me })
    document.dispatchEvent(new Event('visibilitychange'))
    await flushPromises()
    return modules
  }

  it('利用者が替わっていたら、画面を捨てる', async () => {
    const { discardPage } = await showAgainAfter(SATO)

    expect(discardPage).toHaveBeenCalledOnce()
  })

  it.each([
    ['同じ利用者', TANAKA],
    ['読めない', authError(503, 'unavailable')],
  ])('%sなら、画面を残す', async (_title, me) => {
    const { discardPage } = await showAgainAfter(me)

    expect(stub.requests).toHaveLength(2)
    expect(discardPage).not.toHaveBeenCalled()
  })

  it('隠れるときは確かめない', async () => {
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden')

    await showAgainAfter(SATO)

    expect(stub.requests).toHaveLength(1)
    visibility.mockRestore()
  })
})

describe('guest と利用者の切り替え', () => {
  async function watchAs(me: unknown) {
    stub.routes({ 'GET /me': jsonResponder(me) })
    const modules = await loadModules()
    await modules.fetchCurrentUser()
    modules.discardPageWhenUserSwitches()
    return { ...modules, channel: FakeChannel.opened[0]! }
  }

  it.each([
    ['ログイン', { type: 'login', username: 'tanaka' }],
    ['ログアウト', { type: 'logout' }],
  ])('guest のタブは、別のタブの%sで画面を捨てる', async (_title, message) => {
    const { channel, discardPage } = await watchAs(GUEST_ME)

    channel.receive(message)

    expect(discardPage).toHaveBeenCalledOnce()
  })

  it('同じ名前の一般ユーザーのログインでも、guest のタブの画面は捨てる', async () => {
    const { channel, discardPage } = await watchAs(GUEST_ME)

    channel.receive({ type: 'login', username: 'guest' })

    expect(discardPage).toHaveBeenCalledOnce()
  })

  it.each([
    ['ログイン済みから guest', ME, GUEST_ME],
    ['guest からログイン済み', GUEST_ME, ME],
    ['guest から同じ名前の一般ユーザー', GUEST_ME, { ...ME, username: 'guest' }],
  ])('%sに替わっていたら、画面を捨てる', async (_title, before, after) => {
    const { confirmTabUser, discardPage } = await watchAs(before)
    stub.routes({ 'GET /me': jsonResponder(after) })

    await expect(confirmTabUser()).resolves.toBe(false)

    expect(discardPage).toHaveBeenCalledOnce()
  })

  it('guest のままなら、画面を残す', async () => {
    const { confirmTabUser, discardPage } = await watchAs(GUEST_ME)

    await expect(confirmTabUser()).resolves.toBe(true)

    expect(discardPage).not.toHaveBeenCalled()
  })

  it('照合せずに読むと、違う利用者でも画面を捨てない(ログイン画面)', async () => {
    const { requestCurrentUser, discardPage } = await watchAs(GUEST_ME)
    stub.routes({ 'GET /me': TANAKA })

    await expect(requestCurrentUser()).resolves.toMatchObject({ username: 'tanaka' })

    expect(discardPage).not.toHaveBeenCalled()
  })
})

describe('Search API の応答の目印(X-Loreley-Guest)', () => {
  const marked = (mark: string | null, status = 200) =>
    new Response(null, { status, headers: mark === null ? {} : { 'X-Loreley-Guest': mark } })

  async function ownedBy(me: unknown) {
    stub.routes({ 'GET /me': jsonResponder(me) })
    const modules = await loadModules()
    await modules.fetchCurrentUser()
    return modules
  }

  /** 画面を捨てる応答は、呼び出し側に渡らない(決着しない)。 */
  async function isHeldBack(result: Response | Promise<never>): Promise<boolean> {
    const held = Symbol('held')
    const first = await Promise.race([
      Promise.resolve(result),
      new Promise((resolve) => window.setTimeout(() => resolve(held), 0)),
    ])
    return first === held
  }

  it.each([
    ['ログイン済みのタブに guest の結果', ME, '1', 200],
    ['ログイン済みのタブに guest の 404', ME, '1', 404],
    ['guest のタブに利用者の結果', GUEST_ME, '0', 200],
  ])('%sが届いたら、応答を渡さず画面を捨てる', async (_title, me, mark, status) => {
    const { holdBackOtherUsersResponse, discardPage } = await ownedBy(me)

    await expect(isHeldBack(holdBackOtherUsersResponse(marked(mark, status)))).resolves.toBe(true)

    expect(discardPage).toHaveBeenCalledOnce()
  })

  it.each([
    ['ログイン済みの目印', ME, '0'],
    ['guest の目印', GUEST_ME, '1'],
    ['目印がない(ログイン済みのタブ)', ME, null],
    ['目印がない(guest のタブ)', GUEST_ME, null],
    ['読めない値', ME, '1, 1'],
  ])('%sなら、応答をそのまま渡す', async (_title, me, mark) => {
    const { holdBackOtherUsersResponse, discardPage } = await ownedBy(me)
    const response = marked(mark)

    expect(holdBackOtherUsersResponse(response)).toBe(response)
    expect(discardPage).not.toHaveBeenCalled()
  })

  // 読み込み直したモジュールが、読み直した直後のタブにあたる。
  it.each(['0', '1'])(
    '利用者が未確定のタブは、最初の目印(%s)が同じ応答では画面を捨てない',
    async (mark) => {
      const { holdBackOtherUsersResponse, discardPage } = await loadModules()

      for (const response of [marked(mark), marked(mark, 404), marked(null), marked(mark)]) {
        expect(holdBackOtherUsersResponse(response)).toBe(response)
      }
      expect(discardPage).not.toHaveBeenCalled()
    },
  )

  it.each([
    ['1', '0'],
    ['0', '1'],
  ])(
    '利用者が未確定のタブで、目印が %s から %s に変わったら、画面を捨てる',
    async (first, then) => {
      const { holdBackOtherUsersResponse, discardPage } = await loadModules()
      const response = marked(first)
      expect(holdBackOtherUsersResponse(response)).toBe(response)

      await expect(isHeldBack(holdBackOtherUsersResponse(marked(then)))).resolves.toBe(true)

      expect(discardPage).toHaveBeenCalledExactlyOnceWith()
    },
  )

  it('目印のない応答は覚えない', async () => {
    const { holdBackOtherUsersResponse, discardPage } = await loadModules()
    holdBackOtherUsersResponse(marked(null))
    const response = marked('1')

    expect(holdBackOtherUsersResponse(response)).toBe(response)
    expect(discardPage).not.toHaveBeenCalled()
  })

  it.each([
    ['1', ME],
    ['0', GUEST_ME],
  ])(
    '利用者が未確定のタブで目印(%s)の後に、違う側の `me` が読めたら、画面を捨てる',
    async (mark, me) => {
      stub.routes({ 'GET /me': jsonResponder(me) })
      const { holdBackOtherUsersResponse, confirmTabUser, discardPage } = await loadModules()
      holdBackOtherUsersResponse(marked(mark))

      await expect(confirmTabUser()).resolves.toBe(false)

      expect(discardPage).toHaveBeenCalledExactlyOnceWith()
    },
  )

  it.each([
    ['1', GUEST_ME],
    ['0', ME],
  ])('目印(%s)と同じ側の `me` が読めたら、画面を残して覚える', async (mark, me) => {
    stub.routes({ 'GET /me': jsonResponder(me) })
    const { holdBackOtherUsersResponse, confirmTabUser, discardPage } = await loadModules()
    holdBackOtherUsersResponse(marked(mark))

    await expect(confirmTabUser()).resolves.toBe(true)
    expect(discardPage).not.toHaveBeenCalled()

    stub.routes({ 'GET /me': SATO })
    await expect(confirmTabUser()).resolves.toBe(false)
  })
})

describe('guest が使わない画面(Admin View と `/account/`)', () => {
  async function openWithoutGuest() {
    window.history.replaceState(null, '', '/account/password?next=/search/')
    const modules = await loadModules()
    modules.discardPageWhenUserSwitches({ allowsGuest: false })
    return modules
  }

  // 前の利用者が分かっているタブは、クエリを引き継がない。
  it.each([
    ['最初の `me` が失敗したタブ', authError(503, 'unavailable'), '?next=/search/'],
    ['利用者が分かっているタブ', TANAKA, ''],
  ])('%sで `me` が guest なら、画面を捨ててログイン画面へ移る', async (_title, before, query) => {
    stub.routes({ 'GET /me': before })
    const { fetchCurrentUser, confirmTabUser, discardPage } = await openWithoutGuest()
    await fetchCurrentUser().catch(() => {})

    stub.routes({ 'GET /me': jsonResponder(GUEST_ME) })
    await expect(confirmTabUser()).resolves.toBe(false)

    expect(discardPage).toHaveBeenCalledExactlyOnceWith(
      `/account/login?next=/account/password${query}`,
    )
  })

  // 同じパスの読み直しは、guest のままなら繰り返す。`me` が何度届いても、ログイン画面へ 1 回だけ移る。
  it('開いた直後から guest でも、移動は 1 回で、`me` は決着しない', async () => {
    stub.routes({ 'GET /me': jsonResponder(GUEST_ME) })
    const { fetchCurrentUser, confirmTabUser, discardPage } = await openWithoutGuest()
    const settled = vi.fn()

    void fetchCurrentUser().then(settled, settled)
    void fetchCurrentUser().then(settled, settled)
    await expect(confirmTabUser()).resolves.toBe(false)
    await flushPromises()

    expect(settled).not.toHaveBeenCalled()
    expect(discardPage).toHaveBeenCalledExactlyOnceWith(
      '/account/login?next=/account/password?next=/search/',
    )
  })

  it('利用者が読めて guest でなければ、画面を残す', async () => {
    stub.routes({ 'GET /me': TANAKA })
    const { fetchCurrentUser, discardPage } = await openWithoutGuest()

    await expect(fetchCurrentUser()).resolves.toMatchObject({ username: 'tanaka' })

    expect(discardPage).not.toHaveBeenCalled()
  })
})

describe('guest も使う画面(Search・Chat)', () => {
  it('最初の `me` が失敗した後の guest は、画面を残す', async () => {
    stub.routes({ 'GET /me': authError(503, 'unavailable') })
    const { fetchCurrentUser, confirmTabUser, discardPageWhenUserSwitches, discardPage } =
      await loadModules()
    discardPageWhenUserSwitches()
    await fetchCurrentUser().catch(() => {})

    stub.routes({ 'GET /me': jsonResponder(GUEST_ME) })
    await expect(confirmTabUser()).resolves.toBe(true)

    expect(discardPage).not.toHaveBeenCalled()
  })
})
