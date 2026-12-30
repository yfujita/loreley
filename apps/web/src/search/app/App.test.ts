// 起動時の登録(認証の設計 11 章)。
import { shallowMount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { discardPageWhenUserSwitches } from '@/shared/api/currentUser'
import { reloadWhenRestoredFromHistory } from '@/shared/lib/pageNavigation'

import App from './App.vue'

vi.mock('@/shared/api/currentUser', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/shared/api/currentUser')>()),
  discardPageWhenUserSwitches: vi.fn(),
}))

describe('Search のルート', () => {
  it('利用者の切り替えと、「戻る」での復元で、画面を捨てる登録をする', () => {
    shallowMount(App, { global: { stubs: ['v-app', 'router-view'] } })

    // Search は guest も使う。
    expect(discardPageWhenUserSwitches).toHaveBeenCalledExactlyOnceWith()
    expect(reloadWhenRestoredFromHistory).toHaveBeenCalledOnce()
  })
})
