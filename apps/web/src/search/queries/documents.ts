// SEP-01 `GET /documents`(Q1 の検索。SFE 5.5〜5.7)。
import { useQuery } from '@tanstack/vue-query'
import { computed, toValue, type MaybeRefOrGetter } from 'vue'

import { searchDocumentsOptions, type DocumentSearchResponse } from '@/search/api'
import { isSearchTarget, toSearchApiQuery, type SearchConditions } from '@/search/lib/searchParams'
import { useManualRetry } from '@/search/queries/manualRetry'
import { keepPreviousWithinSameSearch } from '@/search/queries/placeholder'

/**
 * 条件は `readConditions` で正規化したものを渡す(key が条件と 1 対 1 になる)。
 * `refetch()` は `enabled` を見ないので、呼ぶ側が `isSearchTarget` で判定する。
 */
export function useSearchDocuments(conditions: MaybeRefOrGetter<SearchConditions>) {
  // `placeholderData` が呼ばれる時点の `query` は、切り替わる前(直前の画面)の値を持つ。
  const isResultShown = (): boolean => query.data.value !== undefined && !query.isError.value

  const requestOptions = computed(() =>
    searchDocumentsOptions({ query: toSearchApiQuery(toValue(conditions)) }),
  )

  const query = useQuery(
    computed(() => ({
      ...requestOptions.value,
      enabled: isSearchTarget(toValue(conditions)),
      placeholderData: keepPreviousWithinSameSearch<DocumentSearchResponse>(
        requestOptions.value.queryKey,
        isResultShown,
      ),
    })),
  )

  /**
   * 範囲外のページの補正に使ってよい件数(SFE 5.6)。今の key の最新の取得が成功して完了したときだけで、
   * 取得中・再取得中・前の結果の仮表示・失敗の間は `null`(前の条件や古いキャッシュの件数で、誤って補正しないため)。
   */
  const settledTotal = computed(() => {
    const isSettled =
      query.isSuccess.value && !query.isFetching.value && !query.isPlaceholderData.value
    return isSettled ? (query.data.value?.total ?? null) : null
  })

  return {
    ...query,
    ...useManualRetry(query, () => requestOptions.value.queryKey),
    settledTotal,
  }
}
