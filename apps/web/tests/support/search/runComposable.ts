// Search の composable・Query を、コンポーネントの `setup` の中(Router と QueryClient あり)で走らせるテスト用の道具。
import { VueQueryPlugin, type QueryClient } from '@tanstack/vue-query'
import { mount } from '@vue/test-utils'
import { afterEach, vi } from 'vitest'
import { defineComponent } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import { createTestQueryClient } from '../shared/queryTesting'

const createdQueryClients: QueryClient[] = []
afterEach(() => {
  for (const client of createdQueryClients.splice(0)) client.clear()
})

type RunOptions = {
  initialPath?: string
  /** 履歴に先に積むパス(「戻る」で push と replace の違いを確かめる) */
  previousPath?: string
  /** 既定は再試行しない QueryClient */
  queryClient?: QueryClient
}

export async function runComposable<T>(setup: () => T, options: RunOptions = {}) {
  const queryClient = options.queryClient ?? createTestQueryClient()
  createdQueryClients.push(queryClient)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ name: 'search', path: '/', component: { render: () => null } }],
  })
  if (options.previousPath !== undefined) await router.push(options.previousPath)
  await router.push(options.initialPath ?? '/')
  // `setup` の中の正規化の `replace` も記録できるように、マウントの前に置く。
  const push = vi.spyOn(router, 'push')
  const replace = vi.spyOn(router, 'replace')

  let result: T | undefined
  const host = defineComponent({
    setup() {
      result = setup()
      return () => null
    },
  })
  const wrapper = mount(host, {
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })

  return { result: result as T, router, queryClient, wrapper, push, replace }
}
