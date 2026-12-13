// Vitest 用: Search の部品・ページを、本番に近い土台(Vuetify・Router・QueryClient)で包んでマウントする。
import { VueQueryPlugin, type QueryClient } from '@tanstack/vue-query'
import { mount } from '@vue/test-utils'
import { afterEach } from 'vitest'
import type { Component } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import { setupVuetify } from '@/search/app/setupVuetify'

import { createTestQueryClient } from '../shared/queryTesting'

const createdQueryClients: QueryClient[] = []
afterEach(() => {
  for (const client of createdQueryClients.splice(0)) client.clear()
})

export type SearchTestContextOptions = {
  initialPath?: string
  /** 履歴に先に積むパス(「戻る」で push と replace の違いを確かめる) */
  previousPath?: string
  /** 既定は再試行しない QueryClient */
  queryClient?: QueryClient
}

/** メモリ履歴の Router(Search の 1 ページだけ)と、テストごとの QueryClient。 */
export async function createSearchTestContext(options: SearchTestContextOptions = {}) {
  const queryClient = options.queryClient ?? createTestQueryClient()
  createdQueryClients.push(queryClient)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ name: 'search', path: '/', component: { render: () => null } }],
  })
  if (options.previousPath !== undefined) await router.push(options.previousPath)
  await router.push(options.initialPath ?? '/')
  return { router, queryClient }
}

/**
 * VMenu などは body に描くので `attachTo: document.body`。`transition` の既定のスタブは外す
 * (スタブだと `after-enter`・`after-leave` が起きず、メニューのフォーカスの移動を確かめられない)。
 */
export async function mountSearch<TComponent extends Component>(
  component: TComponent,
  options: SearchTestContextOptions & {
    props?: Record<string, unknown>
    slots?: Record<string, string>
  } = {},
) {
  const { router, queryClient } = await createSearchTestContext(options)
  const wrapper = mount(component as Component, {
    props: options.props,
    slots: options.slots,
    attachTo: document.body,
    global: {
      plugins: [setupVuetify(), router, [VueQueryPlugin, { queryClient }]],
      stubs: { transition: false },
    },
  })
  return { wrapper, router, queryClient }
}
