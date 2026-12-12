// 利用者の「再試行」(`refetch()`)の間の、直前の失敗(UI 5.9・6.5)。
// query-core は、データのない失敗を取り直す間、`error` を null、`status` を pending に戻す。そのままでは、画面が
// エラー表示と「再試行しています」のボタン(とそのフォーカス)を保てないので、直前の失敗をここで持つ。
import { hashKey, type QueryKey, type RefetchOptions } from '@tanstack/vue-query'
import { computed, shallowRef, watch, type Ref } from 'vue'

/**
 * 画面は `isLoading` より先に `isRetrying` を判定し、真の間は `retryingError` でエラー表示を続ける。
 * 読み込み済みの結果があるときの再取得と続きの読み込みは、query-core が失敗を保つので対象にしない。
 */
export function useManualRetry<TError, TResult>(
  query: {
    data: Readonly<Ref<unknown>>
    error: Readonly<Ref<TError | null>>
    isFetching: Readonly<Ref<boolean>>
    refetch: (options?: RefetchOptions) => Promise<TResult>
  },
  queryKey: () => QueryKey,
) {
  const errorBeforeRetry = shallowRef<TError | null>(null)

  // key が変わったら捨てる。`sync`: 別の key へ移ってすぐ戻っても、前の失敗が残らないようにする。
  watch(
    () => hashKey(queryKey()),
    () => {
      errorBeforeRetry.value = null
    },
    { flush: 'sync' },
  )

  const retryingError = computed(() => {
    const isFetchingWithoutData = query.isFetching.value && query.data.value === undefined
    return isFetchingWithoutData ? errorBeforeRetry.value : null
  })

  function refetch(options?: RefetchOptions): Promise<TResult> {
    // 取り直しを始めると `error` が消えるので、始める前に控える。送信中にもう一度呼ばれたときは、控えを残す。
    const isFailedWithoutData = query.data.value === undefined && query.error.value !== null
    if (isFailedWithoutData) errorBeforeRetry.value = query.error.value
    return query.refetch(options)
  }

  return {
    refetch,
    isRetrying: computed(() => retryingError.value !== null),
    retryingError,
  }
}
