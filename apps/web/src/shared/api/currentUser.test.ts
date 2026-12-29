// 利用者の切り替えの検知(認証の設計 11 章)。このタブの利用者はモジュールの状態なので、テストごとに読み込み直す。
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  authError,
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
  const { discardPage } = await import('@/shared/lib/pageNavigation')
  return { ...currentUser, discardPage: vi.mocked(discardPage) }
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
