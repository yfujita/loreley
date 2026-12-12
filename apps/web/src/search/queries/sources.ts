// SEP-03 `GET /sources`(Q1 の絞り込みの選択肢。SFE 5.7)。SEP-01 とは独立に取得し、独立に失敗する。
import { useQuery } from '@tanstack/vue-query'

import { listSearchSourcesOptions } from '@/search/api'

export function useSearchSources() {
  return useQuery(listSearchSourcesOptions())
}
