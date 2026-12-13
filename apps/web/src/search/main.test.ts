// Search の入口の起動順序(SFE 4.1)。API クライアントの設定より前に取得が始まらないことを固定する。
import { expect, it, vi } from 'vitest'

const calls = vi.hoisted((): string[] => [])

vi.mock('vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('vue')>()),
  createApp: () => {
    calls.push('createApp')
    return {
      use: (plugin: string) => calls.push(`use ${plugin}`),
      mount: (selector: string) => calls.push(`mount ${selector}`),
    }
  },
}))
vi.mock('@/search/api', () => ({
  configureSearchApiClient: () => calls.push('configureSearchApiClient'),
}))
vi.mock('@/search/app/App.vue', () => ({ default: {} }))
vi.mock('@/search/app/setupVuetify', () => ({ setupVuetify: () => 'vuetify' }))
vi.mock('@/search/app/router', () => ({ createSearchRouter: () => 'router' }))
vi.mock('@/search/app/setupQuery', () => ({ setupQuery: () => calls.push('setupQuery') }))

it('configureSearchApiClient を最初に呼び、Vuetify・Router・Vue Query を登録してからマウントする', async () => {
  await import('./main')

  expect(calls).toEqual([
    'configureSearchApiClient',
    'createApp',
    'use vuetify',
    'use router',
    'setupQuery',
    'mount #app',
  ])
})
