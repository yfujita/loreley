// TanStack Vue Query の組み立て(SFE 4.1)。既定値は `createSearchQueryClient`(SFE 5.4)。
import { VueQueryPlugin } from '@tanstack/vue-query'
import type { App } from 'vue'

import { createSearchQueryClient } from '@/search/queries/queryClient'

export function setupQuery(app: App) {
  const queryClient = createSearchQueryClient()
  app.use(VueQueryPlugin, { queryClient })
  return queryClient
}
