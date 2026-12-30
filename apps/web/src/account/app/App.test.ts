// 起動時の登録(認証の設計 11 章)。
import { shallowMount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { discardPageWhenUserSwitches } from '@/shared/api/currentUser'
import { reloadWhenRestoredFromHistory } from '@/shared/lib/pageNavigation'

import App from './App.vue'

vi.mock('@/shared/api/currentUser', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/shared/api/currentUser')>()),
  discardPageWhenUserSwitches: vi.fn(),
}))

describe('account のルート', () => {
  beforeEach(() => {
    vi.mocked(discardPageWhenUserSwitches).mockClear()
    vi.mocked(reloadWhenRestoredFromHistory).mockClear()
  })

  function openAt(path: string): void {
    window.history.replaceState(null, '', path)
    shallowMount(App, { global: { stubs: ['v-app'] } })
  }

  it.each(['/account/password', '/account/tokens'])(
    '%s は、guest を使わない画面として、利用者の切り替えで画面を捨てる登録をする',
    (path) => {
      openAt(path)

      expect(discardPageWhenUserSwitches).toHaveBeenCalledExactlyOnceWith({ allowsGuest: false })
      expect(reloadWhenRestoredFromHistory).toHaveBeenCalledOnce()
    },
  )

  it('ログイン画面は、利用者の切り替えで画面を捨てない', () => {
    openAt('/account/login')

    expect(discardPageWhenUserSwitches).not.toHaveBeenCalled()
    expect(reloadWhenRestoredFromHistory).toHaveBeenCalledOnce()
  })
})
