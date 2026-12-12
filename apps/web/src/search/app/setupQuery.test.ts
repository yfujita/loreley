import { useQueryClient, type QueryClient } from '@tanstack/vue-query'
import { describe, expect, it } from 'vitest'
import { createApp, h } from 'vue'

import { shouldRetrySearchRead } from '@/search/queries/queryClient'

import { setupQuery } from './setupQuery'

describe('setupQuery(SFE 4.1)', () => {
  it('Search の QueryClient(再試行の判定は SFE 5.4)を作り、アプリに登録する', () => {
    const app = createApp({ render: () => h('div') })

    const queryClient = setupQuery(app)

    expect(queryClient.getDefaultOptions().queries?.retry).toBe(shouldRetrySearchRead)
    const injected: QueryClient = app.runWithContext(() => useQueryClient())
    expect(injected).toBe(queryClient)
    queryClient.clear()
  })
})
