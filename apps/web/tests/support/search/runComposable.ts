// Search の composable・Query を、コンポーネントの `setup` の中(Router と QueryClient あり)で走らせるテスト用の道具。
import { VueQueryPlugin } from '@tanstack/vue-query'
import { mount } from '@vue/test-utils'
import { vi } from 'vitest'
import { defineComponent } from 'vue'

import { createSearchTestContext, type SearchTestContextOptions } from './mount'

export async function runComposable<T>(setup: () => T, options: SearchTestContextOptions = {}) {
  const { router, queryClient } = await createSearchTestContext(options)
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
